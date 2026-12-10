import os
import queue
import random
import sys
import threading
import time
import winreg
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path

import customtkinter as ctk
from tkinter import messagebox

from src import dialogs, gestao, power, theme, updater
from src.config import load_config, save_config
from src.detector import item_files, item_label, list_items, list_media
from src.history import RESULT_LABELS, PublicationLog
import traceback
from src.logger import LOG_FILE, register, register_error
from src.paths import ASSETS_DIR, BASE_DIR
from src.rotation import DAY_FULL, DAY_SHORT, MAX_VIDEOS, RotationState, all_fixed_paths, weekly_files
from src.scheduler import SchedulerState
from src.theme import C, ICONS, TONES, font, icon_font
from src.tray import TrayIcon
from src.utils import move_to_published, resolve_path
from src.whatsapp import WhatsApp

APP_NAME = "WhatsStatusBot"
APP_VERSION = "1.15.1"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
THEMES = {"Escuro": "dark", "Claro": "light", "Auto": "system"}
WEEKDAY_NAMES = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
DEFAULT_PUBLISH_DAYS = [0, 1, 2, 3, 4, 5]  # segunda a sábado
ENERGY_MODES = {"Sempre ligado": "always_on", "Suspender e acordar": "sleep_wake"}

ctk.set_default_color_theme("blue")


# ======================= Funções auxiliares (sem interface) =======================
def parse_hhmm(value):
    """'13:00' -> (13, 0). Lança ValueError se for inválido."""
    parsed = datetime.strptime(str(value).strip(), "%H:%M")
    return parsed.hour, parsed.minute


def available_media(random_folder, fixed_files):
    """Ficheiros aleatórios disponíveis, excluindo os vídeos fixos (rotação e sábado)."""
    files = list_items(random_folder)  # ficheiros soltos + subpastas (grupos que saem juntos)
    if isinstance(fixed_files, (str, Path)):
        fixed_files = [fixed_files]
    excluded = set()
    for value in fixed_files or []:
        if str(value or "").strip():
            try: excluded.add(Path(str(value).strip()).resolve())
            except Exception: pass
    if excluded:
        files = [p for p in files if p.resolve() not in excluded]
    return files


def _date_of(date_text):
    return datetime.strptime(str(date_text)[:10], "%Y-%m-%d")


def relative_to_base(value):
    """Caminhos dentro da pasta do programa ficam relativos (a pasta pode ser movida)."""
    if not value: return value
    try:
        path = Path(value)
        if path.is_absolute():
            return path.resolve().relative_to(BASE_DIR.resolve()).as_posix()
    except Exception:
        pass
    return value


def existing_or_default(value, default):
    """Se um caminho absoluto guardado já não existe (pasta movida), usa o padrão."""
    value = str(value or "").strip() or default
    try:
        path = Path(value)
        if path.is_absolute() and not path.exists():
            return default
    except Exception:
        return default
    return value


# ======================= Componentes visuais (estilo da Central) =======================
def card(parent, **kw):
    return ctk.CTkFrame(parent, fg_color=C["surface"], border_color=C["line"], border_width=1, corner_radius=14, **kw)


def button(parent, text, command, kind="default", icon=None, width=None, **kw):
    styles = {
        "primary": dict(fg_color=C["ink"], hover_color=C["ink_strong"], text_color=C["on_ink"], border_width=0),
        "default": dict(fg_color=C["field"], hover_color=C["surface3"], text_color=C["text"], border_width=1, border_color=C["line_strong"]),
        "ghost": dict(fg_color="transparent", hover_color=C["surface3"], text_color=C["muted"], border_width=0),
        "danger": dict(fg_color=C["bad_soft"], hover_color=C["surface3"], text_color=C["bad"], border_width=0),
    }
    b = ctk.CTkButton(parent, text=text, command=command, height=38, corner_radius=10,
                      font=font(13.5, semi=True), **styles[kind], **({"width": width} if width else {}), **kw)
    return b


def badge(parent, text, tone="muted"):
    fg, bg = TONES[tone]
    return ctk.CTkLabel(parent, text=f"  {text}  ", height=22, corner_radius=11, fg_color=C[bg],
                        text_color=C[fg], font=font(11.5, "bold"))


def set_badge(widget, text, tone):
    fg, bg = TONES[tone]
    widget.configure(text=f"  {text}  ", fg_color=C[bg], text_color=C[fg])


def entry(parent, **kw):
    return ctk.CTkEntry(parent, height=40, corner_radius=10, fg_color=C["field"], border_color=C["line_strong"],
                        border_width=1, text_color=C["text"], font=font(13), **kw)


def switch(parent, text, variable, command=None):
    return ctk.CTkSwitch(parent, text=text, variable=variable, command=command, progress_color=C["ink"],
                         button_color=("#ffffff", "#f3efe6"), button_hover_color=("#ffffff", "#ffffff"),
                         fg_color=C["line_strong"], text_color=C["text"], font=font(13))


def segmented(parent, values, variable, command=None, width=None):
    return ctk.CTkSegmentedButton(
        parent, values=values, variable=variable, command=command, height=34, corner_radius=10,
        fg_color=C["surface3"], selected_color=("#ffffff", "#2a2a2a"), selected_hover_color=("#ffffff", "#2a2a2a"),
        unselected_color=C["surface3"], unselected_hover_color=C["surface2"], text_color=C["text"],
        font=font(13, semi=True), **({"width": width} if width else {}),
    )


def label(parent, text, size=13, color="text", weight="normal", semi=False, **kw):
    return ctk.CTkLabel(parent, text=text, font=font(size, weight, semi), text_color=C[color], **kw)


def card_header(parent, title, subtitle=None):
    head = ctk.CTkFrame(parent, fg_color="transparent")
    head.pack(fill="x", padx=18, pady=(16, 8))
    label(head, title, 15, weight="bold").pack(anchor="w")
    if subtitle:
        label(head, subtitle, 12.5, "muted", wraplength=760, justify="left").pack(anchor="w", pady=(2, 0))
    return head


class Toast:
    """Mensagem de confirmação no canto inferior direito, como na Central e na Gestão."""

    ICON = {"ok": ("✓", "ok"), "info": ("i", "info"), "warn": ("!", "warn"), "bad": ("✕", "bad")}

    def __init__(self, root):
        self.root, self.frame, self.job = root, None, None

    def show(self, text, tone="ok", duration=3500):
        try:
            if self.root.state() == "withdrawn":
                return
        except Exception:
            pass
        self.hide()
        icon, colour = self.ICON.get(tone, self.ICON["ok"])
        self.frame = ctk.CTkFrame(self.root, fg_color=("#1b1915", "#1a1a1a"), corner_radius=12,
                                  border_width=1, border_color=("#1b1915", "#363636"))
        ctk.CTkLabel(self.frame, text=icon, font=font(15, "bold"), text_color=C[colour], width=18).pack(side="left", padx=(16, 8), pady=12)
        ctk.CTkLabel(self.frame, text=text, font=font(14, semi=True), text_color=("#ffffff", "#f3efe6"),
                     wraplength=420, justify="left").pack(side="left", padx=(0, 18), pady=12)
        self.frame.place(relx=1.0, rely=1.0, x=-24, y=-24, anchor="se")
        self.frame.lift()
        self.job = self.root.after(duration, self.hide)

    def hide(self):
        if self.job:
            try: self.root.after_cancel(self.job)
            except Exception: pass
            self.job = None
        if self.frame is not None:
            try: self.frame.destroy()
            except Exception: pass
            self.frame = None


class NavItem(ctk.CTkFrame):
    """Item do menu lateral, como na Central (ícone + texto, barra vermelha quando activo)."""

    def __init__(self, master, text, icon, command):
        super().__init__(master, fg_color="transparent", corner_radius=10, height=38)
        self.command, self.active = command, False
        self.bar = ctk.CTkFrame(self, width=3, height=20, corner_radius=2, fg_color=C["side_bar"])
        self.icon = None
        if theme.FONT["icons"]:
            self.icon = ctk.CTkLabel(self, text=ICONS[icon], font=icon_font(15), text_color=C["side_muted"], width=22)
            self.icon.pack(side="left", padx=(12, 8), pady=8)
        self.text = ctk.CTkLabel(self, text=text, font=font(13.5, semi=False), text_color=C["side_muted"], anchor="w")
        self.text.pack(side="left", fill="x", expand=True, padx=(0 if self.icon else 12, 8), pady=8)
        for w in (self, self.text) + ((self.icon,) if self.icon else ()):
            w.bind("<Button-1>", lambda _e: self.command())
            w.bind("<Enter>", lambda _e: self._hover(True))
            w.bind("<Leave>", lambda _e: self.after(20, self._check_leave))

    def _hover(self, on):
        if not self.active:
            self.configure(fg_color=C["side_hover"] if on else "transparent")
            colour = C["side_text"] if on else C["side_muted"]
            self.text.configure(text_color=colour)
            if self.icon: self.icon.configure(text_color=colour)

    def _check_leave(self):
        try:
            x, y = self.winfo_pointerxy()
            inside = self.winfo_rootx() <= x < self.winfo_rootx() + self.winfo_width() and \
                self.winfo_rooty() <= y < self.winfo_rooty() + self.winfo_height()
        except Exception:
            inside = False
        if not inside: self._hover(False)

    def set_active(self, active):
        self.active = active
        self.configure(fg_color=C["side_active_bg"] if active else "transparent")
        colour = C["side_active_text"] if active else C["side_muted"]
        self.text.configure(text_color=colour, font=font(13.5, semi=active))
        if self.icon: self.icon.configure(text_color=colour)
        if active: self.bar.place(x=0, rely=0.5, anchor="w")
        else: self.bar.place_forget()


# ======================= Janela principal =======================
class App(ctk.CTk):
    def __init__(self, startup_note=None):
        self.cfg = load_config()  # NOTA: não usar "self.config" (é um método do Tkinter)
        ctk.set_appearance_mode(self.cfg.get("theme", "dark"))
        theme.apply_palette(self.cfg.get("accent", "red"), self.cfg.get("sidebar", "auto"))
        theme.load_private_fonts()
        super().__init__(fg_color=C["bg"])
        theme.resolve_fonts(self)

        self.title(f"Well Done · WhatsStatusBot v{APP_VERSION}")
        try: self.iconbitmap(str(ASSETS_DIR / "icon.ico"))
        except Exception: pass
        screen_w, screen_h = self.winfo_screenwidth(), self.winfo_screenheight()
        width, height = min(1320, screen_w - 40), min(860, screen_h - 110)
        self.geometry(f"{width}x{height}+{max(0, (screen_w - width) // 2)}+10")
        self.minsize(min(1000, width), min(600, height))

        self.sched_cfg = dict(self.cfg)
        self.scheduler_state = SchedulerState(BASE_DIR)
        self.rotation = RotationState(BASE_DIR)
        self.pubs = PublicationLog(BASE_DIR)
        self.last_error = {}           # (data, horário) -> última mensagem de erro
        self.wa_open = None            # WhatsApp aberto? (verificado a cada minuto)
        self.history_filter = "Todas"
        self.alive_since = datetime.now()   # desde quando o programa está a correr sem interrupção (arranque ou retoma)
        self.last_tick_at = None
        self.catchup_attempts = {}          # (data, horário) -> tentativas de recuperação
        self.central_state = (None, "")     # resultado do último sinal de vida
        self.last_attempt = {}
        self.running = False
        self.worker = None
        self.publishing = False
        self.exit_requested = False
        self.dialog_open = False
        self.action_queue = queue.Queue()
        self.ui_queue = queue.Queue()
        self.recent = deque(maxlen=7)
        self.start_hidden = "--minimized" in sys.argv
        self.started_at = None
        self.current_page = "painel"
        self.update_info = None        # versão nova encontrada
        self.update_path = None        # instalador descarregado, à espera de um momento seguro
        self.update_busy = False
        self.update_last_check = None
        self.tick_count = 0
        self.standby_type = "unknown"

        # Energia
        self.woken_at = None
        self.suspend_after = None    # depois de publicar: a partir de quando pode suspender
        self.suspend_at = None       # contagem final (30 s) antes de suspender
        self.test_wake_at = None
        self.test_publish_at = None
        self.was_needed = False
        self.wake_warning_shown = False
        self.tray = None
        self.wake = power.WakeTimer(
            on_fire=lambda target, resumed: self.ui_queue.put(("wake", (target, resumed))),
            on_resume=lambda seconds: self.ui_queue.put(("resumed", seconds)),
        )

        self.whatsapp = WhatsApp(log_callback=self.post_log)

        self.build_ui()
        self.toaster = Toast(self)
        self.load_ui()
        self.show_page("painel")
        self.refresh()

        self.tray = TrayIcon(
            title="WhatsStatusBot — Well Done",
            on_show=lambda: self.action_queue.put("show"),
            on_toggle=lambda: self.action_queue.put("toggle"),
            on_publish_fixed=lambda: self.action_queue.put("fixed"),
            on_publish_random=lambda: self.action_queue.put("random"),
            on_exit=lambda: self.action_queue.put("exit"),
            icon_path=ASSETS_DIR / "icon.ico",
        )
        self.tray.start()

        self.log_message(f"Sistema iniciado (v{APP_VERSION}). Pasta de trabalho: {BASE_DIR}")
        if startup_note: self.log_message(startup_note)
        self.log_message("Fechar a janela [X] deixa o programa a trabalhar na bandeja do sistema (junto ao relógio).")
        threading.Thread(target=self._detect_standby, daemon=True).start()

        if self.cfg.get("auto_start_scheduler", True):
            self.after(1200, self.start_scheduler)
        if self.cfg.get("start_with_windows", False):
            self._set_windows_startup(True)

        self.after(500, self.tick)
        self.after(1200, self._apply_start_hidden)
        self.after(300, self._apply_taskbar_icon)
        self.after(60_000, self.check_updates)  # 1 minuto depois de abrir, depois a cada 6 horas
        self.after(5_000, self.check_whatsapp)   # a cada minuto
        self.after(8_000, self.send_heartbeat)   # sinal de vida para a Central, a cada minuto
        self._bind_shortcuts()

    # ---------------------------------------------------------------- UI
    def build_ui(self):
        self.grid_columnconfigure(2, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ---- Menu lateral ----
        side = ctk.CTkFrame(self, fg_color=C["side_bg"], corner_radius=0, width=244)
        self.side_frame = side
        side.grid(row=0, column=0, sticky="ns")
        side.grid_propagate(False)
        side.pack_propagate(False)
        self.side_sep = ctk.CTkFrame(self, fg_color=C["side_line"], corner_radius=0, width=1)
        self.side_sep.grid(row=0, column=1, sticky="ns")

        brand = ctk.CTkFrame(side, fg_color="transparent")
        brand.pack(fill="x", padx=16, pady=(16, 10))
        tile = ctk.CTkFrame(brand, width=44, height=44, corner_radius=12, fg_color="#ffffff", border_width=1, border_color=C["line"])
        tile.pack(side="left"); tile.pack_propagate(False)
        self.logo_tile = tile
        try:
            from PIL import Image
            logo = ctk.CTkImage(Image.open(ASSETS_DIR / "logo.png"), size=(38, 38))
            ctk.CTkLabel(tile, text="", image=logo).place(relx=0.5, rely=0.5, anchor="center")
        except Exception:
            ctk.CTkLabel(tile, text="WD", text_color="#d9261f", font=font(14, "bold")).place(relx=0.5, rely=0.5, anchor="center")
        names = ctk.CTkFrame(brand, fg_color="transparent")
        names.pack(side="left", padx=11)
        label(names, "Well Done", 17, "side_text", weight="bold").pack(anchor="w")
        label(names, "Status do WhatsApp", 11.5, "side_muted").pack(anchor="w")

        self.nav = {}
        groups = [("Principal", [("painel", "Painel", "home"), ("conteudos", "Conteúdos", "photo"),
                                 ("agenda", "Agenda", "calendar"), ("historico", "Histórico", "history")]),
                  ("Sistema", [("avisos", "Avisos", "send"), ("energia", "Energia", "power"),
                               ("actualizacoes", "Actualizações", "download")])]
        for title, items in groups:
            label(side, title.upper(), 10.5, "side_faint", semi=True).pack(anchor="w", padx=26, pady=(14, 4))
            for key, text, icon in items:
                item = NavItem(side, text, icon, lambda k=key: self.show_page(k))
                item.pack(fill="x", padx=14, pady=1)
                self.nav[key] = item

        foot = ctk.CTkFrame(side, fg_color="transparent")
        foot.pack(side="bottom", fill="x", padx=16, pady=14)
        self.pulse_sched = self._pulse(foot, "A iniciar…")
        self.pulse_wa = self._pulse(foot, "WhatsApp: a verificar…")
        self.pulse_next = self._pulse(foot, "Próximo: —")
        self.pulse_power = self._pulse(foot, "Energia: —")
        self.theme_var = ctk.StringVar(value={v: k for k, v in THEMES.items()}.get(self.cfg.get("theme", "dark"), "Escuro"))
        label(foot, f"v{APP_VERSION} · Fechar [X] = bandeja", 10.5, "side_faint").pack(anchor="w", pady=(10, 0))

        # ---- Área principal (uma página por módulo) ----
        main = ctk.CTkFrame(self, fg_color=C["bg"], corner_radius=0)
        main.grid(row=0, column=2, sticky="nsew")
        self._build_topbar(main)
        self.pages = {}
        for key in ("painel", "conteudos", "agenda", "historico", "avisos", "energia", "actualizacoes"):
            page = ctk.CTkScrollableFrame(main, fg_color=C["bg"], corner_radius=0,
                                          scrollbar_button_color=C["surface3"], scrollbar_button_hover_color=C["line_strong"])
            self.pages[key] = page

        self._build_painel(self.pages["painel"])
        self._build_conteudos(self.pages["conteudos"])
        self._build_agenda(self.pages["agenda"])
        self._build_historico(self.pages["historico"])
        self._build_energia(self.pages["energia"])
        self._build_actualizacoes(self.pages["actualizacoes"])
        self._build_avisos(self.pages["avisos"])

        self.protocol("WM_DELETE_WINDOW", self.close)

    # ---- Barra do topo: ✦ Aparência e ☾ Tema (como na Gestão) ----
    def _build_topbar(self, main):
        bar = ctk.CTkFrame(main, fg_color=C["bg"], corner_radius=0, height=52)
        bar.pack(fill="x", side="top")
        bar.pack_propagate(False)
        ctk.CTkFrame(main, fg_color=C["line"], corner_radius=0, height=1).pack(fill="x", side="top")
        mode = self.cfg.get("theme", "dark")
        if theme.FONT["icons"]:
            theme_glyph, theme_font = ("\uE708" if mode == "dark" else ("\uE706" if mode == "light" else "\uE7F4")), icon_font(16)
        else:
            theme_glyph, theme_font = ("☾" if mode == "dark" else ("☀" if mode == "light" else "◐")), font(17)
        common = dict(width=38, height=38, corner_radius=10, fg_color="transparent", hover_color=C["surface3"], text_color=C["muted"])
        self.theme_btn = ctk.CTkButton(bar, text=theme_glyph, font=theme_font, command=self.change_theme, **common)
        self.theme_btn.pack(side="right", padx=(4, 22), pady=7)
        self.look_btn = ctk.CTkButton(bar, text="✦", font=font(17), command=self.toggle_appearance, **common)
        self.look_btn.pack(side="right", padx=4, pady=7)
        self.look_pop = None

    def toggle_appearance(self):
        if self.look_pop is not None:
            self.look_pop.destroy(); self.look_pop = None; return
        pop = ctk.CTkFrame(self, fg_color=C["field"], corner_radius=12, border_width=1, border_color=C["line_strong"])
        label(pop, "Cor de destaque", 12, "muted", semi=True).pack(anchor="w", padx=14, pady=(12, 6))
        row = ctk.CTkFrame(pop, fg_color="transparent"); row.pack(anchor="w", padx=12)
        current = self.cfg.get("accent", "red")
        for key, acc in theme.ACCENTS.items():
            ctk.CTkButton(row, text="✓" if key == current else "", width=26, height=26, corner_radius=13,
                          fg_color=acc["dot"], hover_color=acc["dot"], text_color="#ffffff", font=font(12, "bold"),
                          border_width=2 if key == current else 0, border_color=C["text"],
                          command=lambda k=key: self.set_appearance(accent=k)).pack(side="left", padx=3)
        label(pop, "Menu lateral", 12, "muted", semi=True).pack(anchor="w", padx=14, pady=(12, 6))
        row = ctk.CTkFrame(pop, fg_color="transparent"); row.pack(anchor="w", padx=12, pady=(0, 12))
        current = self.cfg.get("sidebar", "auto")
        for key, sd in theme.SIDES.items():
            dot = sd["dot"] or "#808080"
            mark = "✓" if key == current else ("A" if key == "auto" else "")
            ctk.CTkButton(row, text=mark, width=26, height=26, corner_radius=13, fg_color=dot, hover_color=dot,
                          text_color="#ffffff" if key in ("red", "black", "auto") else "#1b1915", font=font(11, "bold"),
                          border_width=2 if key == current else 1, border_color=C["text"] if key == current else C["line_strong"],
                          command=lambda k=key: self.set_appearance(sidebar=k)).pack(side="left", padx=3)
        pop.place(relx=1.0, x=-24, y=50, anchor="ne")
        pop.lift()
        self.look_pop = pop

    def set_appearance(self, accent=None, sidebar=None):
        if accent: self.cfg["accent"] = accent
        if sidebar: self.cfg["sidebar"] = sidebar
        if self.look_pop is not None:
            self.look_pop.destroy(); self.look_pop = None
        old = dict(C)
        theme.apply_palette(self.cfg.get("accent", "red"), self.cfg.get("sidebar", "auto"))
        try:
            self.recolor_ui(old)       # rápido: troca só as cores
            self.save_config_quiet()
        except Exception as exc:
            register_error(f"recolor_ui: {exc}")
            self.rebuild_ui()          # plano B: redesenhar a janela
        what = (f"Cor de destaque: {theme.ACCENTS[accent]['name'].lower()}" if accent else
                f"Menu lateral: {theme.SIDES[sidebar]['name'].lower()}")
        self.toast(what + ".")

    # ---------------------------------------------------------------- Mudar cores sem reconstruir
    COLOR_ATTRS = {
        "_fg_color": "fg_color", "_border_color": "border_color", "_hover_color": "hover_color",
        "_text_color": "text_color", "_text_color_disabled": "text_color_disabled",
        "_placeholder_text_color": "placeholder_text_color", "_button_color": "button_color",
        "_button_hover_color": "button_hover_color", "_progress_color": "progress_color",
        "_checkmark_color": "checkmark_color", "_scrollbar_button_color": "scrollbar_button_color",
        "_scrollbar_button_hover_color": "scrollbar_button_hover_color",
        "_sb_fg_color": "fg_color", "_sb_selected_color": "selected_color",
        "_sb_selected_hover_color": "selected_hover_color", "_sb_unselected_color": "unselected_color",
        "_sb_unselected_hover_color": "unselected_hover_color", "_sb_text_color": "text_color",
    }

    def _freeze(self, frozen):
        """Congela o desenho da janela (Windows) para a mudança aparecer de uma vez, sem piscar."""
        if sys.platform != "win32":
            return
        try:
            import ctypes
            user32 = ctypes.windll.user32
            user32.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
            hwnd = int(self.wm_frame(), 16)
            user32.SendMessageW(hwnd, 0x000B, 0 if frozen else 1, 0)  # WM_SETREDRAW
            if not frozen:
                # RDW_ERASE | RDW_FRAME | RDW_INVALIDATE | RDW_ALLCHILDREN | RDW_UPDATENOW
                user32.RedrawWindow(ctypes.c_void_p(hwnd), None, None, 0x4 | 0x400 | 0x1 | 0x80 | 0x100)
        except Exception:
            pass

    def _recolor(self, widget, remap, skip=()):
        """Troca as cores antigas pelas novas em todos os elementos (recursivo)."""
        if widget in skip:
            return
        changes = {}
        target = widget
        if isinstance(widget, ctk.CTkScrollableFrame):
            for attr, kw in (("_fg_color", "fg_color"),):
                value = getattr(widget._parent_frame, attr, None)
                if isinstance(value, (tuple, str)) and value in remap:
                    changes[kw] = remap[value]
            sb = getattr(widget, "_scrollbar", None)
            if sb is not None:
                for attr, kw in (("_button_color", "scrollbar_button_color"), ("_button_hover_color", "scrollbar_button_hover_color")):
                    value = getattr(sb, attr, None)
                    if isinstance(value, (tuple, str)) and value in remap:
                        changes[kw] = remap[value]
        elif isinstance(widget, ctk.CTkBaseClass) or isinstance(widget, ctk.CTk):
            for attr, kw in self.COLOR_ATTRS.items():
                value = getattr(widget, attr, None)
                if isinstance(value, (tuple, str)) and value in remap:
                    changes[kw] = remap[value]
        if changes:
            try: target.configure(**changes)
            except Exception: pass
        for child in widget.winfo_children():
            self._recolor(child, remap, skip)

    def recolor_ui(self, old):
        """Aplica a nova paleta (já em C) aos elementos existentes. old = cópia de C antes da mudança."""
        general, side = {}, {}
        for key, new in C.items():
            prev = old.get(key)
            if prev is None or prev == new:
                continue
            (side if key.startswith("side_") else general).setdefault(prev, new)
        side_map = {**general, **side}
        self._freeze(True)
        try:
            self._recolor(self.side_frame, side_map, skip=(self.logo_tile,))
            self._recolor(self.side_sep, side_map)
            self._recolor(self.logo_tile, general)  # o contorno do logótipo usa as cores gerais
            self._recolor(self, general, skip=(self.side_frame, self.side_sep))
            for name, item in self.nav.items():
                item.set_active(name == self.current_page)
            self.refresh()
            self.update_idletasks()
        finally:
            self._freeze(False)

    def rebuild_ui(self):
        """Volta a desenhar a janela com as novas cores (mantém o estado e o registo)."""
        if not self.save_config_quiet():
            return
        page = self.current_page
        try: log_text = self.log.get("1.0", "end").rstrip("\n")
        except Exception: log_text = ""
        for child in self.winfo_children():
            try: child.destroy()
            except Exception: pass
        theme.apply_palette(self.cfg.get("accent", "red"), self.cfg.get("sidebar", "auto"))
        self.configure(fg_color=C["bg"])
        self.build_ui()
        self.toaster = Toast(self)
        self.load_ui()
        if log_text:
            self.log.insert("1.0", log_text + "\n"); self.log.see("end")
        for i, lbl in enumerate(self.recent_labels):
            lbl.configure(text=self.recent[i] if i < len(self.recent) else "")
        if self.standby_type != "unknown": self.on_standby(self.standby_type)
        if self.central_state[0] is not None: self.on_central_state(*self.central_state)
        if self.wa_open is not None: self.on_whatsapp_state(self.wa_open)
        self.show_page(page)
        self.refresh()

    def _pulse(self, parent, text):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=2)
        dot = ctk.CTkLabel(row, text="●", font=font(11), text_color=C["faint"], width=14)
        dot.pack(side="left")
        txt = label(row, text, 12, "side_muted", anchor="w")
        txt.pack(side="left", padx=(4, 0))
        return dot, txt

    def _set_pulse(self, pulse, text, tone):
        dot, txt = pulse
        if self.cfg.get("sidebar") == "red":  # sobre vermelho: tons claros para se verem
            light = {"ok": "#9ff0c2", "bad": "#ffffff", "warn": "#ffe08a", "info": "#cfe0ff"}
            dot.configure(text_color=light.get(tone, C["side_faint"]))
        else:
            dot.configure(text_color=C[TONES[tone][0]] if tone != "muted" else C["side_faint"])
        txt.configure(text=text)

    def _page_header(self, page, title, subtitle, actions=()):
        head = ctk.CTkFrame(page, fg_color="transparent")
        head.pack(fill="x", padx=28, pady=(26, 18))
        left = ctk.CTkFrame(head, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True)
        label(left, title, 28, weight="bold").pack(anchor="w")
        label(left, subtitle, 13.5, "muted", wraplength=640, justify="left").pack(anchor="w", pady=(4, 0))
        right = ctk.CTkFrame(head, fg_color="transparent")
        right.pack(side="right", anchor="s")
        made = []
        for spec in actions:
            b = button(right, **spec)
            b.pack(side="left", padx=(8, 0))
            made.append(b)
        return made

    # ---- Painel ----
    def _build_painel(self, page):
        (self.toggle_btn, _, _) = self._page_header(page, "Painel", "Resumo do dia e próximas publicações de status no WhatsApp.", [
            dict(text="Iniciar agendamento", command=self.toggle_scheduler, kind="primary", icon="play"),
            dict(text="Publicar fixo", command=self.publish_fixed_now, icon="pin"),
            dict(text="Publicar aleatório", command=self.publish_random_now, icon="shuffle"),
        ])
        grid = ctk.CTkFrame(page, fg_color="transparent")
        grid.pack(fill="x", padx=28)
        self.kpi = {}
        for col, (key, title) in enumerate([("estado", "Agendamento"), ("proximo", "Próxima publicação"),
                                            ("aleatorios", "Aleatórios disponíveis"), ("semana", "Últimos 7 dias")]):
            grid.grid_columnconfigure(col, weight=1, uniform="kpi")
            box = card(grid)
            box.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 6, 0 if col == 3 else 6))
            v = label(box, "—", 26, weight="bold"); v.pack(anchor="w", padx=18, pady=(16, 0))
            l = label(box, title, 12.5, "muted", semi=True); l.pack(anchor="w", padx=18)
            d = label(box, "", 12, "faint"); d.pack(anchor="w", padx=18, pady=(0, 14))
            self.kpi[key] = (v, d)

        plan = card(page)
        plan.pack(fill="x", padx=28, pady=(16, 0))
        card_header(plan, "Plano de hoje", "Cada horário publica uma vez por dia. Tolerância de 10 minutos se o PC estiver ocupado.")
        self.plan_rows = []
        for i in range(3):
            row = ctk.CTkFrame(plan, fg_color="transparent")
            row.pack(fill="x", padx=18, pady=(0, 10 if i == 2 else 4))
            t = label(row, "--:--", 20, weight="bold", width=80, anchor="w"); t.pack(side="left")
            m = badge(row, "Fixo", "info"); m.pack(side="left", padx=(6, 0))
            s = badge(row, "—", "muted"); s.pack(side="right")
            self.plan_rows.append((t, m, s))

        act = card(page)
        act.pack(fill="x", padx=28, pady=(16, 28))
        head = card_header(act, "Actividade recente")
        button(head, "Ver histórico", lambda: self.show_page("historico"), kind="ghost", width=120).place(relx=1.0, rely=0.0, anchor="ne")
        self.recent_box = ctk.CTkFrame(act, fg_color="transparent")
        self.recent_box.pack(fill="x", padx=18, pady=(0, 14))
        self.recent_labels = [label(self.recent_box, "", 12.5, "muted", anchor="w", justify="left", wraplength=900) for _ in range(7)]
        for l in self.recent_labels: l.pack(fill="x", anchor="w")

    # ---- Conteúdos ----
    def _build_conteudos(self, page):
        self._page_header(page, "Conteúdos", "Um vídeo fixo para cada dia (segunda a sábado) e pasta de aleatórios (cada um é publicado uma vez).", [
            dict(text="Guardar", command=self.save_ui, kind="primary", icon="save"),
        ])
        c1 = card(page); c1.pack(fill="x", padx=28)
        card_header(c1, "Vídeos fixos — um por dia",
                    "Nos horários «Fixo» publica o vídeo do dia: segunda a sábado, um vídeo para cada dia. "
                    "Repete todas as semanas. Ao domingo não se publica. Os ficheiros não são movidos.")
        self.fixed_entries, self.fixed_day_badges = [], []
        for i in range(MAX_VIDEOS):
            r = ctk.CTkFrame(c1, fg_color="transparent"); r.pack(fill="x", padx=18, pady=(0, 16 if i == MAX_VIDEOS - 1 else 6))
            label(r, DAY_SHORT[i], 14, weight="bold", width=40, anchor="w").pack(side="left")
            e = entry(r, placeholder_text=f"Vídeo de {DAY_FULL[i]}"); e.pack(side="left", fill="x", expand=True, padx=(6, 0))
            button(r, "Escolher", lambda i=i: self.choose_fixed(i), width=110).pack(side="left", padx=(8, 0))
            button(r, "Limpar", lambda e=e: (e.delete(0, "end"), self.save_ui()), kind="ghost", width=80).pack(side="left", padx=(4, 0))
            holder = ctk.CTkFrame(r, fg_color="transparent", width=96, height=26); holder.pack(side="left", padx=(6, 0))
            holder.pack_propagate(False)
            b = badge(holder, "", "muted"); b.pack(anchor="center", expand=True)
            self.fixed_entries.append(e); self.fixed_day_badges.append(b)

        c2 = card(page); c2.pack(fill="x", padx=28, pady=(16, 0))
        card_header(c2, "Conteúdos aleatórios",
                    "Nos horários «Aleatório» escolhe um ficheiro desta pasta e, depois de confirmado, move-o para Publicados. "
                    "Fotos que devem sair JUNTAS (ex.: um par): ponha-as numa subpasta dentro desta pasta — saem na mesma "
                    "publicação, pela ordem do nome, e a subpasta inteira passa para Publicados.")
        r = ctk.CTkFrame(c2, fg_color="transparent"); r.pack(fill="x", padx=18, pady=(0, 8))
        self.random_entry = entry(r); self.random_entry.pack(side="left", fill="x", expand=True)
        button(r, "Escolher", self.choose_random_folder, width=110).pack(side="left", padx=(8, 0))
        button(r, "Abrir pasta", lambda: self.open_path(self.random_entry.get()), width=110).pack(side="left", padx=(8, 0))
        button(r, "Novo grupo", self.create_group, width=110).pack(side="left", padx=(8, 0))
        self.random_count = badge(c2, "0 disponíveis", "muted")
        self.random_count.pack(anchor="w", padx=18, pady=(0, 16))

        c3 = card(page); c3.pack(fill="x", padx=28, pady=(16, 28))
        card_header(c3, "Publicados", "Para onde vão os aleatórios já publicados.")
        r = ctk.CTkFrame(c3, fg_color="transparent"); r.pack(fill="x", padx=18, pady=(0, 16))
        self.published_entry = entry(r); self.published_entry.pack(side="left", fill="x", expand=True)
        button(r, "Abrir pasta", lambda: self.open_path(self.published_entry.get()), width=110).pack(side="left", padx=(8, 0))

    # ---- Agenda ----
    def _build_agenda(self, page):
        self._page_header(page, "Agenda", "Três horários por dia. Cada um publica o conteúdo fixo ou um aleatório.", [
            dict(text="Guardar", command=self.save_ui, kind="primary", icon="save"),
        ])
        c = card(page); c.pack(fill="x", padx=28)
        card_header(c, "Horários", "Formato HH:MM (ex.: 08:00).")
        self.enabled_vars, self.time_vars, self.mode_vars, self.agenda_badges = [], [], [], []
        defaults = [(True, "08:00", "Fixo"), (True, "13:00", "Aleatório"), (True, "18:00", "Aleatório")]
        for i in range(3):
            row = ctk.CTkFrame(c, fg_color="transparent"); row.pack(fill="x", padx=18, pady=(0, 16 if i == 2 else 8))
            en, tm, md = ctk.BooleanVar(value=defaults[i][0]), ctk.StringVar(value=defaults[i][1]), ctk.StringVar(value=defaults[i][2])
            switch(row, f"Horário {i + 1}", en).pack(side="left")
            ctk.CTkEntry(row, textvariable=tm, width=90, height=38, corner_radius=10, fg_color=C["field"],
                         border_color=C["line_strong"], text_color=C["text"], font=font(15, "bold"),
                         justify="center").pack(side="left", padx=(18, 12))
            segmented(row, ["Fixo", "Aleatório"], md, width=190).pack(side="left")
            b = badge(row, "—", "muted"); b.pack(side="right")
            self.enabled_vars.append(en); self.time_vars.append(tm); self.mode_vars.append(md); self.agenda_badges.append(b)

        cd = card(page); cd.pack(fill="x", padx=28, pady=(16, 0))
        card_header(cd, "Dias de publicação", "Nos dias desligados não se publica nada (nem fixo nem aleatório) e a rotação não avança.")
        row = ctk.CTkFrame(cd, fg_color="transparent"); row.pack(fill="x", padx=18, pady=(0, 16))
        days = self.cfg.get("publish_days", DEFAULT_PUBLISH_DAYS)
        self.day_vars = []
        for i, name in enumerate(WEEKDAY_NAMES):
            var = ctk.BooleanVar(value=i in days)
            ctk.CTkCheckBox(row, text=name, variable=var, command=self.save_ui, width=70, checkbox_width=20, checkbox_height=20,
                            corner_radius=6, fg_color=C["ink"], hover_color=C["ink_strong"], border_color=C["line_strong"],
                            text_color=C["text"], font=font(13, semi=True)).pack(side="left", padx=(0, 10))
            self.day_vars.append(var)

        c2 = card(page); c2.pack(fill="x", padx=28, pady=(16, 28))
        card_header(c2, "Arranque")
        self.start_windows_var = ctk.BooleanVar(value=self.cfg.get("start_with_windows", False))
        self.auto_schedule_var = ctk.BooleanVar(value=self.cfg.get("auto_start_scheduler", True))
        switch(c2, "Iniciar automaticamente com o Windows", self.start_windows_var, self.save_ui).pack(anchor="w", padx=18, pady=(0, 8))
        switch(c2, "Iniciar o agendamento ao abrir o programa", self.auto_schedule_var, self.save_ui).pack(anchor="w", padx=18, pady=(0, 8))
        self.catch_up_var = ctk.BooleanVar(value=self.cfg.get("catch_up", True))
        switch(c2, "Publicar os horários perdidos quando o PC voltar a ligar (no mesmo dia)", self.catch_up_var, self.save_ui).pack(anchor="w", padx=18, pady=(0, 16))

    # ---- Histórico ----
    def _build_historico(self, page):
        self._page_header(page, "Histórico", "Todas as publicações, com o resultado de cada uma.", [
            dict(text="Exportar para Excel (CSV)", command=self.export_history, kind="primary"),
            dict(text="Registo técnico", command=lambda: self.open_path(LOG_FILE)),
        ])
        grid = ctk.CTkFrame(page, fg_color="transparent"); grid.pack(fill="x", padx=28)
        self.hkpi = {}
        for col, (key, title) in enumerate([("hoje", "Hoje"), ("semana", "Últimos 7 dias"),
                                            ("taxa", "Taxa de sucesso"), ("ultima", "Última publicação")]):
            grid.grid_columnconfigure(col, weight=1, uniform="hkpi")
            box = card(grid); box.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 6, 0 if col == 3 else 6))
            v = label(box, "—", 24, weight="bold"); v.pack(anchor="w", padx=18, pady=(14, 0))
            l = label(box, title, 12.5, "muted", semi=True); l.pack(anchor="w", padx=18, pady=(0, 14))
            self.hkpi[key] = v

        table = card(page); table.pack(fill="x", padx=28, pady=(16, 0))
        head = card_header(table, "Publicações", "As 80 mais recentes. A exportação inclui todas.")
        self.history_var = ctk.StringVar(value="Todas")
        segmented(head, ["Todas", "Publicadas", "Problemas"], self.history_var,
                  command=lambda _v: self.render_history()).place(relx=1.0, rely=0.0, anchor="ne")
        self.history_rows = ctk.CTkFrame(table, fg_color="transparent")
        self.history_rows.pack(fill="x", padx=18, pady=(0, 14))

        box = card(page); box.pack(fill="x", padx=28, pady=(16, 28))
        card_header(box, "Registo técnico", "Cada passo do programa (útil para analisar problemas).")
        self.log = ctk.CTkTextbox(box, height=260, fg_color="transparent", text_color=C["text"],
                                  font=ctk.CTkFont(family="Consolas", size=12), wrap="word", border_width=0,
                                  scrollbar_button_color=C["surface3"])
        self.log.pack(fill="x", padx=10, pady=(0, 10))

    def render_history(self):
        """Reconstrói a tabela e os números do Histórico."""
        st = self.pubs.stats()
        self.hkpi["hoje"].configure(text=f"{st['today_ok']}/{st['today_total']}" if st["today_total"] else "—")
        self.hkpi["semana"].configure(text=f"{st['week_ok']}/{st['week_total']}" if st["week_total"] else "—")
        self.hkpi["taxa"].configure(text=f"{st['rate']}%" if st["rate"] is not None else "—",
                                    text_color=C["ok"] if (st["rate"] or 0) >= 90 else (C["warn"] if st["rate"] is not None else C["text"]))
        last = st["last_ok"]
        self.hkpi["ultima"].configure(text=(last["ts"][11:16] + " · " + last["ts"][8:10] + "/" + last["ts"][5:7]) if last else "—")

        for child in self.history_rows.winfo_children():
            child.destroy()
        flt = self.history_var.get()
        rows = self.pubs.rows(limit=400)
        if flt == "Publicadas": rows = [r for r in rows if r.get("result") == "ok"]
        elif flt == "Problemas": rows = [r for r in rows if r.get("result") != "ok"]
        rows = rows[:80]
        if not rows:
            label(self.history_rows, "Ainda não há publicações registadas." if flt == "Todas" else "Nada para mostrar com este filtro.",
                  13, "muted").pack(anchor="w", pady=10)
            return
        for r in rows:
            line = ctk.CTkFrame(self.history_rows, fg_color="transparent")
            line.pack(fill="x", pady=1)
            ctk.CTkFrame(self.history_rows, fg_color=C["line"], height=1).pack(fill="x")
            ts = r.get("ts", "")
            label(line, f"{ts[8:10]}/{ts[5:7]}  {ts[11:16]}", 13, "muted", width=100, anchor="w").pack(side="left", pady=8)
            holder = ctk.CTkFrame(line, fg_color="transparent", width=150, height=26); holder.pack(side="left", padx=(4, 10))
            holder.pack_propagate(False)
            badge(holder, r.get("kind") or r.get("slot") or "—", "info" if str(r.get("kind", "")).startswith("Fixo") else "ink").pack(side="left")
            text_box = ctk.CTkFrame(line, fg_color="transparent"); text_box.pack(side="left", fill="x", expand=True)
            name = r.get("file") or "—"
            label(text_box, name if len(name) <= 70 else name[:67] + "…", 13, anchor="w").pack(anchor="w")
            if r.get("result") != "ok" and r.get("detail"):
                label(text_box, r["detail"][:140], 11.5, "muted", anchor="w", justify="left", wraplength=640).pack(anchor="w")
            text, tone = RESULT_LABELS.get(r.get("result"), (r.get("result", "—"), "muted"))
            badge(line, text, tone).pack(side="right")

    def export_history(self):
        target = BASE_DIR / "Logs" / f"publicacoes_{datetime.now():%Y%m%d_%H%M}.csv"
        try:
            count = self.pubs.export_csv(target)
            self.toast(f"Histórico exportado: {count} publicações.", "ok")
            self.log_message(f"Histórico exportado para {target}")
            self.open_path(target)
        except Exception as exc:
            self.toast(f"Não foi possível exportar: {exc}", "bad")

    def record(self, slot, kind, file, result, detail=""):
        """Regista uma publicação (seguro a partir de qualquer thread)."""
        try:
            if file and Path(str(file)).exists(): file = item_label(file)
        except Exception:
            pass
        try: self.pubs.add(slot, kind, file, result, detail)
        except Exception: pass
        self.ui_queue.put(("history", None))

    # ---- Energia ----
    def _build_energia(self, page):
        self._page_header(page, "Energia", "Como o PC se mantém disponível para publicar nos horários.", [
            dict(text="Configurar Windows", command=self.configure_windows, kind="primary", icon="settings"),
        ])
        c0 = card(page); c0.pack(fill="x", padx=28)
        card_header(c0, "Este PC")
        r = ctk.CTkFrame(c0, fg_color="transparent"); r.pack(fill="x", padx=18, pady=(0, 16))
        self.standby_badge = badge(r, "A verificar…", "muted"); self.standby_badge.pack(side="left")
        self.standby_text = label(r, "", 12.5, "muted", wraplength=640, justify="left")
        self.standby_text.pack(side="left", padx=10)

        c1 = card(page); c1.pack(fill="x", padx=28, pady=(16, 0))
        card_header(c1, "Modo de energia")
        self.energy_var = ctk.StringVar(value={v: k for k, v in ENERGY_MODES.items()}.get(self.cfg.get("energy_mode", "always_on"), "Sempre ligado"))
        segmented(c1, list(ENERGY_MODES), self.energy_var, command=lambda _v: (self.save_ui(), self.update_energy_texts())).pack(anchor="w", padx=18)
        self.energy_text = label(c1, "", 12.5, "muted", wraplength=760, justify="left")
        self.energy_text.pack(anchor="w", padx=18, pady=(10, 8))
        self.resleep_var = ctk.BooleanVar(value=self.cfg.get("resleep_after_publish", True))
        self.resleep_switch = switch(c1, "Suspender o PC 2 minutos depois de publicar (se ninguém o estiver a usar)",
                                     self.resleep_var, self.save_ui)
        self.resleep_switch.pack(anchor="w", padx=18, pady=(0, 16))

        c2 = card(page); c2.pack(fill="x", padx=28, pady=(16, 28))
        card_header(c2, "Testes", "Faça estes testes depois de «Configurar Windows».")
        r = ctk.CTkFrame(c2, fg_color="transparent"); r.pack(fill="x", padx=18, pady=(0, 6))
        button(r, "Testar publicação daqui a 3 min", self.test_publish, icon="test").pack(side="left")
        label(r, "Publica o conteúdo fixo. Pode fechar a tampa e ver depois no WhatsApp se saiu.", 12.5, "muted",
              wraplength=460, justify="left").pack(side="left", padx=12)
        r = ctk.CTkFrame(c2, fg_color="transparent"); r.pack(fill="x", padx=18, pady=(6, 16))
        self.test_wake_btn = button(r, "Testar acordar (2 min)", self.test_wake, icon="clock")
        self.test_wake_btn.pack(side="left")
        label(r, "Só para o modo «Suspender e acordar»: suspenda o PC logo a seguir.", 12.5, "muted",
              wraplength=460, justify="left").pack(side="left", padx=12)

    # ---- Avisos (WhatsApp através da Gestão) ----
    def _build_avisos(self, page):
        self._page_header(page, "Avisos", "Receba no WhatsApp o resultado das publicações, através da Gestão.", [
            dict(text="Enviar aviso de teste", command=self.test_gestao_notify, kind="primary"),
            dict(text="Guardar", command=self.save_gestao),
        ])
        c = card(page); c.pack(fill="x", padx=28)
        card_header(c, "Ligação à Gestão",
                    "É a mesma ligação que a Central de Publicações usa. A chave de integração é a variável "
                    "GESTAO_KEY da Central (ou AUTOMATOR_SHARED_KEY da Gestão) no Railway. Fica guardada cifrada neste PC.")
        r = ctk.CTkFrame(c, fg_color="transparent"); r.pack(fill="x", padx=18, pady=(0, 8))
        label(r, "Endereço", 13, "muted", semi=True, width=110, anchor="w").pack(side="left")
        self.gestao_url_entry = entry(r, placeholder_text=gestao.DEFAULT_URL); self.gestao_url_entry.pack(side="left", fill="x", expand=True)
        r = ctk.CTkFrame(c, fg_color="transparent"); r.pack(fill="x", padx=18, pady=(0, 8))
        label(r, "Chave", 13, "muted", semi=True, width=110, anchor="w").pack(side="left")
        self.gestao_key_entry = entry(r, show="•"); self.gestao_key_entry.pack(side="left", fill="x", expand=True)
        r = ctk.CTkFrame(c, fg_color="transparent"); r.pack(fill="x", padx=18, pady=(0, 8))
        label(r, "Central", 13, "muted", semi=True, width=110, anchor="w").pack(side="left")
        self.central_url_entry = entry(r, placeholder_text=gestao.DEFAULT_CENTRAL_URL); self.central_url_entry.pack(side="left", fill="x", expand=True)
        r = ctk.CTkFrame(c, fg_color="transparent"); r.pack(fill="x", padx=18, pady=(4, 16))
        self.gestao_badge = badge(r, "Por configurar", "muted"); self.gestao_badge.pack(side="left")
        self.gestao_text = label(r, "", 12.5, "muted", wraplength=640, justify="left"); self.gestao_text.pack(side="left", padx=10)

        c2 = card(page); c2.pack(fill="x", padx=28, pady=(16, 0))
        card_header(c2, "Quando avisar")
        self.notify_ok_var = ctk.BooleanVar(value=self.cfg.get("notify_published", True))
        self.notify_fail_var = ctk.BooleanVar(value=self.cfg.get("notify_failed", True))
        self.notify_summary_var = ctk.BooleanVar(value=self.cfg.get("notify_summary", True))
        switch(c2, "Cada status publicado", self.notify_ok_var, self.save_ui).pack(anchor="w", padx=18, pady=(0, 8))
        switch(c2, "Quando um horário falha ou fica por publicar (com o motivo)", self.notify_fail_var, self.save_ui).pack(anchor="w", padx=18, pady=(0, 8))
        switch(c2, "Resumo do dia (depois do último horário)", self.notify_summary_var, self.save_ui).pack(anchor="w", padx=18, pady=(0, 16))

        c4 = card(page); c4.pack(fill="x", padx=28, pady=(16, 0))
        card_header(c4, "Lembretes antes de cada horário",
                    "Enviados pela Central de Publicações (que está sempre ligada) SÓ quando o portátil não está disponível: "
                    "desligado, suspenso, sem Internet ou com o agendamento parado. Se estiver tudo bem, não recebe nada.")
        self.remind15_var = ctk.BooleanVar(value=self.cfg.get("remind_15", True))
        self.remind5_var = ctk.BooleanVar(value=self.cfg.get("remind_5", True))
        switch(c4, "15 minutos antes", self.remind15_var, self.save_ui).pack(anchor="w", padx=18, pady=(0, 8))
        switch(c4, "5 minutos antes", self.remind5_var, self.save_ui).pack(anchor="w", padx=18, pady=(0, 8))
        r = ctk.CTkFrame(c4, fg_color="transparent"); r.pack(fill="x", padx=18, pady=(4, 16))
        self.central_badge = badge(r, "A verificar…", "muted"); self.central_badge.pack(side="left")
        self.central_text = label(r, "", 12.5, "muted", wraplength=640, justify="left"); self.central_text.pack(side="left", padx=10)

        c3 = card(page); c3.pack(fill="x", padx=28, pady=(16, 28))
        card_header(c3, "Quem recebe",
                    "Os números escolhem-se na Gestão: Administração → Avisos WhatsApp. Cada contacto recebe os avisos dos tipos "
                    "«Central: publicação feita com sucesso» (status publicado e resumo sem falhas) e "
                    "«Central: publicação falhou ou ficou parcial» (falhas, resumo com falhas e lembretes).")

    def _gestao_key(self):
        return gestao.unprotect(self.cfg.get("gestao_key_protected", ""))

    def _central_url(self):
        return (self.cfg.get("central_url") or gestao.DEFAULT_CENTRAL_URL).strip()

    def send_heartbeat(self):
        """Sinal de vida para a Central (a cada minuto): é o que evita os lembretes quando está tudo bem."""
        self.after(60_000, self.send_heartbeat)
        key = self._gestao_key()
        if not key:
            return
        reminders = ([15] if self.cfg.get("remind_15", True) else []) + ([5] if self.cfg.get("remind_5", True) else [])
        payload = {
            "version": APP_VERSION, "running": self.running, "pc": os.environ.get("COMPUTERNAME", ""),
            "slots": [{"time": sl.get("time"), "enabled": bool(sl.get("enabled")), "mode": sl.get("mode")}
                      for sl in self.sched_cfg.get("slots", [])[:3]],
            "publish_days": self.sched_cfg.get("publish_days", DEFAULT_PUBLISH_DAYS),
            "reminders": reminders,
        }
        url = self._central_url()

        def worker():
            ok, msg = gestao.heartbeat(url, key, payload)
            self.ui_queue.put(("central", (ok, msg)))
        threading.Thread(target=worker, daemon=True, name="WhatsStatusHeartbeat").start()

    def on_central_state(self, ok, msg):
        before = self.central_state[0]
        self.central_state = (ok, msg)
        if ok:
            set_badge(self.central_badge, "Ligado à Central", "ok")
            self.central_text.configure(text=f"Último sinal: {datetime.now():%H:%M}. Os lembretes só são enviados se o portátil deixar de estar disponível.")
        else:
            set_badge(self.central_badge, "Sem ligação", "warn")
            self.central_text.configure(text=msg)
            if before is True:
                self.log_message(f"Lembretes: {msg}")

    def _gestao_url(self):
        return (self.cfg.get("gestao_url") or gestao.DEFAULT_URL).strip()

    def update_gestao_status(self, ok=None, message=""):
        if not self._gestao_key():
            set_badge(self.gestao_badge, "Por configurar", "muted")
            self.gestao_text.configure(text="Cole a chave de integração e carregue em Guardar.")
            return
        if ok is None:
            set_badge(self.gestao_badge, "Configurado", "info")
            self.gestao_text.configure(text="Chave guardada. Use «Enviar aviso de teste» para confirmar.")
        else:
            set_badge(self.gestao_badge, "A funcionar" if ok else "Erro", "ok" if ok else "bad")
            self.gestao_text.configure(text=message)

    def save_gestao(self):
        url = self.gestao_url_entry.get().strip() or gestao.DEFAULT_URL
        if not url.startswith("https://"):
            self.toast("O endereço da Gestão tem de começar por https://", "bad"); return
        key = self.gestao_key_entry.get().strip()
        self.cfg["gestao_url"] = url.rstrip("/")
        central = self.central_url_entry.get().strip() or gestao.DEFAULT_CENTRAL_URL
        if not central.startswith("https://"):
            self.toast("O endereço da Central tem de começar por https://", "bad"); return
        self.cfg["central_url"] = central.rstrip("/")
        if key:
            self.cfg["gestao_key_protected"] = gestao.protect(key)
            self.gestao_key_entry.delete(0, "end")
            self.gestao_key_entry.configure(placeholder_text="•••••••• (chave guardada — escreva outra para substituir)")
        self.save_ui(quiet=True)
        self.update_gestao_status()
        self.toast("Ligação à Gestão guardada.")

    def test_gestao_notify(self):
        if (self.gestao_key_entry.get().strip() or self.gestao_url_entry.get().strip() != self._gestao_url()
                or self.central_url_entry.get().strip() != self._central_url()):
            self.save_gestao()
        if not self._gestao_key():
            self.toast("Cole primeiro a chave de integração e carregue em Guardar.", "warn"); return
        self.toast("A enviar aviso de teste…", "info")
        url, key = self._gestao_url(), self._gestao_key()

        def worker():
            ok, msg = gestao.send(url, key, gestao.EVENT_OK, "Teste do WhatsStatusBot",
                                  f"Se recebeu esta mensagem, os avisos do WhatsStatusBot estão a funcionar. ({datetime.now():%d/%m %H:%M})")
            self.post_log(f"Avisos: {msg}")
            self.post_toast(msg, "ok" if ok else "bad", 7000)
            self.ui_queue.put(("gestao", (ok, msg)))
        threading.Thread(target=worker, daemon=True, name="WhatsStatusGestaoTest").start()

    def wa_notify(self, kind, title, body=""):
        """Aviso por WhatsApp através da Gestão. Nunca deixa um erro aqui afectar a publicação."""
        try:
            self._wa_notify(kind, title, body)
        except Exception as exc:
            register_error(f"wa_notify: {exc}")

    def _wa_notify(self, kind, title, body=""):
        """kind: published | failed | summary_ok | summary_fail"""
        cfg = self.cfg
        if not self._gestao_key():
            return
        if kind == "published" and not cfg.get("notify_published", True): return
        if kind == "failed" and not cfg.get("notify_failed", True): return
        if kind.startswith("summary") and not cfg.get("notify_summary", True): return
        event = gestao.EVENT_FAIL if kind in ("failed", "summary_fail") else gestao.EVENT_OK
        url, key = self._gestao_url(), self._gestao_key()

        def worker():
            ok, msg = gestao.send(url, key, event, title, body)
            if not ok:
                time.sleep(60)  # uma nova tentativa (ex.: Internet em baixo por momentos)
                ok, msg = gestao.send(url, key, event, title, body)
            self.post_log(f"Aviso WhatsApp ({title}): {msg}")
            self.ui_queue.put(("gestao", (ok, msg)))
        threading.Thread(target=worker, daemon=True, name="WhatsStatusGestaoNotify").start()

    # ---- Actualizações ----
    def _build_actualizacoes(self, page):
        self._page_header(page, "Actualizações", "O programa procura versões novas no GitHub e instala-as sozinho.", [
            dict(text="Verificar agora", command=lambda: self.check_updates(manual=True), kind="primary"),
        ])
        c = card(page); c.pack(fill="x", padx=28)
        card_header(c, "Versão instalada")
        r = ctk.CTkFrame(c, fg_color="transparent"); r.pack(fill="x", padx=18, pady=(0, 8))
        label(r, f"v{APP_VERSION}", 26, weight="bold").pack(side="left")
        self.update_badge = badge(r, "Por verificar", "muted"); self.update_badge.pack(side="left", padx=12)
        self.update_text = label(c, "A primeira verificação é feita 1 minuto depois de abrir o programa, e depois a cada 6 horas.",
                                 12.5, "muted", wraplength=760, justify="left")
        self.update_text.pack(anchor="w", padx=18, pady=(0, 16))

        c2 = card(page); c2.pack(fill="x", padx=28, pady=(16, 28))
        card_header(c2, "Instalação automática",
                    "A actualização só é instalada quando não há publicação a decorrer nem nos 15 minutos seguintes. "
                    "O programa fecha, actualiza e volta a abrir sozinho (cerca de 30 segundos). "
                    "A configuração, os horários e o histórico mantêm-se.")
        self.auto_update_var = ctk.BooleanVar(value=self.cfg.get("auto_update", True))
        switch(c2, "Instalar actualizações automaticamente", self.auto_update_var, self.save_ui).pack(anchor="w", padx=18, pady=(0, 16))

    def check_updates(self, manual=False):
        if not manual:
            self.after(6 * 3600 * 1000, self.check_updates)
        if self.update_busy: return
        if self.update_path:
            if manual: self.log_message(f"A actualização v{self.update_info['version']} já está descarregada; instala no próximo momento seguro.")
            return
        self.update_busy = True
        if manual:
            set_badge(self.update_badge, "A verificar…", "muted")
        auto = self.cfg.get("auto_update", True)

        def worker():
            info, path, error = None, None, None
            try:
                info = updater.check_latest(APP_VERSION)
                if info and auto and updater.installed_copy(BASE_DIR):
                    path = updater.download(info)
            except Exception as exc:
                error = str(exc)
            self.ui_queue.put(("update", (info, path, error, manual)))
        threading.Thread(target=worker, daemon=True, name="WhatsStatusUpdate").start()

    def on_update_result(self, info, path, error, manual):
        self.update_busy = False
        self.update_last_check = datetime.now()
        when = f"Última verificação: {self.update_last_check:%d/%m %H:%M}."
        if error:
            set_badge(self.update_badge, "Sem ligação", "warn")
            self.update_text.configure(text=f"Não foi possível verificar ({error}). {when}")
            if manual:
                self.log_message(f"Actualizações: não foi possível verificar ({error}).")
                self.toast("Não foi possível verificar actualizações (sem Internet?).", "warn")
            return
        if not info:
            set_badge(self.update_badge, "Actualizado", "ok")
            self.update_text.configure(text=f"Tem a versão mais recente. {when}")
            if manual:
                self.log_message("Actualizações: já tem a versão mais recente.")
                self.toast(f"Já tem a versão mais recente (v{APP_VERSION}).")
            return
        self.update_info = info
        if path:
            self.update_path = path
            set_badge(self.update_badge, f"v{info['version']} pronta", "info")
            self.update_text.configure(text=f"A versão {info['version']} foi descarregada e será instalada no próximo momento seguro. {when}")
            self.log_message(f"Actualização v{info['version']} descarregada. Será instalada quando não houver publicações próximas.")
            self.toast(f"Versão {info['version']} descarregada. Instala sozinha no próximo momento seguro.", "info", 6000)
        else:
            set_badge(self.update_badge, f"v{info['version']} disponível", "warn")
            reason = ("A instalação automática está desligada." if not self.cfg.get("auto_update", True) else
                      "Esta cópia não foi instalada com o WhatsStatusBot-Setup.exe, por isso não se actualiza sozinha.")
            self.update_text.configure(text=f"Há uma versão nova ({info['version']}). {reason} "
                                            f"Descarregue-a em github.com/{updater.REPO}/releases. {when}")
            self.log_message(f"Actualização v{info['version']} disponível. {reason}")
            self.notify("Actualização disponível", f"WhatsStatusBot v{info['version']}")

    def _safe_to_update(self, now):
        if self.publishing or self.awake_needed(now) or self.test_publish_at is not None:
            return False
        nxt = self.next_publication(now)
        return nxt is None or nxt[0] - now > timedelta(minutes=15)

    def maybe_install_update(self, now):
        if not self.update_path or not self.cfg.get("auto_update", True) or not self._safe_to_update(now):
            return
        path, version = self.update_path, self.update_info["version"]
        self.update_path = None
        try:
            self.log_message(f"A instalar a actualização v{version}. O programa volta a abrir dentro de momentos.")
            self.notify("A actualizar o WhatsStatusBot", f"Versão {version}. Volta a abrir sozinho.")
            updater.launch_installer(path)
            self.after(1500, self.exit_app)
        except Exception as exc:
            self.log_message(f"Não foi possível instalar a actualização: {exc}")

    def update_energy_texts(self):
        mode = ENERGY_MODES.get(self.energy_var.get(), "always_on")
        if mode == "always_on":
            text = ("Ligado à corrente, o PC não suspende sozinho — nem com a tampa fechada. O ecrã apaga-se e "
                    "o programa acende-o só para publicar. Na bateria o PC funciona normalmente.\n"
                    "Com a opção abaixo, o PC suspende 2 minutos depois de cada publicação. Este PC não acorda sozinho: "
                    "a Central avisa no WhatsApp 15 e 5 minutos antes do horário seguinte para o ligar, e se ligar mais "
                    "tarde o programa publica o que ficou para trás.")
        else:
            text = ("O programa acorda o PC da suspensão 3 minutos antes de cada horário e volta a suspendê-lo depois. "
                    "Só funciona em PCs com suspensão S3 — veja «Este PC» acima.")
        self.energy_text.configure(text=text)
        self.energy_text.pack_configure(pady=(10, 8))
        self.test_wake_btn.configure(state="normal" if mode == "sleep_wake" else "disabled")

    def _detect_standby(self):
        kind = power.detect_standby()
        self.ui_queue.put(("standby", kind))

    def on_standby(self, kind):
        self.standby_type = kind
        if kind == "modern":
            set_badge(self.standby_badge, "Modern Standby (S0)", "warn")
            self.standby_text.configure(text="Este PC não pode ser acordado da suspensão por programas. Use o modo «Sempre ligado».")
            if self.cfg.get("energy_mode") == "sleep_wake":
                self.log_message("AVISO: este PC usa Modern Standby (S0) e não acorda sozinho. Mude para «Sempre ligado» em Energia.")
        elif kind == "s3":
            set_badge(self.standby_badge, "Suspensão S3", "ok")
            self.standby_text.configure(text="Este PC pode ser acordado da suspensão. Os dois modos funcionam.")
        else:
            set_badge(self.standby_badge, "Desconhecido", "muted")
            self.standby_text.configure(text="Não foi possível ler o tipo de suspensão. Em caso de dúvida, use «Sempre ligado».")

    def show_page(self, key):
        if getattr(self, "look_pop", None) is not None:
            self.look_pop.destroy(); self.look_pop = None
        for name, page in self.pages.items():
            page.pack_forget()
        self.pages[key].pack(fill="both", expand=True)
        for name, item in self.nav.items():
            item.set_active(name == key)
        self.current_page = key
        if key == "historico":
            try: self.render_history()
            except Exception as exc: self.log_message(f"Erro ao mostrar o histórico: {exc}")

    def change_theme(self, value=None):
        """Como na Gestão: automático → escuro → claro → automático."""
        if value is None:
            nxt = {"system": "dark", "dark": "light", "light": "system"}.get(self.cfg.get("theme", "dark"), "dark")
        else:
            nxt = THEMES.get(value, "dark")
        self.cfg["theme"] = nxt
        self.theme_var.set({v: k for k, v in THEMES.items()}[nxt])
        self._freeze(True)
        try:
            ctk.set_appearance_mode(nxt)
            self.update_idletasks()
        finally:
            self._freeze(False)
        if theme.FONT["icons"]:
            self.theme_btn.configure(text="\uE708" if nxt == "dark" else ("\uE706" if nxt == "light" else "\uE7F4"))
        else:
            self.theme_btn.configure(text="☾" if nxt == "dark" else ("☀" if nxt == "light" else "◐"))
        self.after(400, self._apply_taskbar_icon)  # o CustomTkinter recria a barra de título
        self.save_ui(quiet=True)
        self.toast("Tema: " + {"system": "automático", "dark": "escuro", "light": "claro"}[nxt], "info", 2000)

    def open_path(self, value):
        try:
            path = resolve_path(BASE_DIR, str(value).strip() or ".")
            if not path.exists() and not path.suffix: path.mkdir(parents=True, exist_ok=True)
            os.startfile(str(path))
        except Exception as exc:
            self.log_message(f"Não foi possível abrir: {exc}")

    def _apply_taskbar_icon(self):
        """Ícone Well Done na barra de tarefas (ícone grande) e na barra de título (pequeno)."""
        ico = ASSETS_DIR / "icon.ico"
        try:
            from PIL import Image, ImageTk
            self._icon_photo = ImageTk.PhotoImage(Image.open(ASSETS_DIR / "logo.png"))
            self.wm_iconphoto(True, self._icon_photo)
        except Exception:
            pass
        if sys.platform != "win32" or not ico.exists():
            return
        try:
            import ctypes
            user32 = ctypes.windll.user32
            user32.LoadImageW.restype = ctypes.c_void_p
            user32.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
            hwnd = int(self.wm_frame(), 16)
            IMAGE_ICON, LR_LOADFROMFILE, WM_SETICON = 1, 0x10, 0x80
            big = user32.LoadImageW(None, str(ico), IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
            small = user32.LoadImageW(None, str(ico), IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
            if big: user32.SendMessageW(hwnd, WM_SETICON, 1, big)
            if small: user32.SendMessageW(hwnd, WM_SETICON, 0, small)
        except Exception:
            pass

    # ---------------------------------------------------------------- Atalhos e erros
    def _bind_shortcuts(self):
        """Como na Central: Ctrl+S guarda, Ctrl+1…7 muda de página, F5 actualiza."""
        order = ["painel", "conteudos", "agenda", "historico", "avisos", "energia", "actualizacoes"]
        self.bind_all("<Control-s>", lambda _e: (self.save_ui(), "break")[1])
        self.bind_all("<Control-S>", lambda _e: (self.save_ui(), "break")[1])
        for i, key in enumerate(order, start=1):
            self.bind_all(f"<Control-Key-{i}>", lambda _e, k=key: (self.show_page(k), "break")[1])
        self.bind_all("<F5>", lambda _e: (self.refresh(), self.check_whatsapp(manual=True),
                                          self.render_history() if self.current_page == "historico" else None,
                                          self.toast("Actualizado.", "info", 1500)))

    def report_callback_exception(self, exc, val, tb):
        """Erros inesperados na janela: ficam registados em vez de passarem em silêncio."""
        text = "".join(traceback.format_exception(exc, val, tb))
        register_error(text)
        try:
            self.log_message(f"Erro inesperado: {val} (detalhes em Logs\\erros.txt)")
            self.toast("Ocorreu um erro inesperado. Ficou registado em Logs\\erros.txt.", "bad", 6000)
        except Exception:
            pass

    # ---------------------------------------------------------------- WhatsApp (verificação)
    def check_whatsapp(self, manual=False):
        """Verifica se o WhatsApp está aberto; perto de um horário, abre-o se estiver fechado."""
        if not manual:
            self.after(60_000, self.check_whatsapp)
        if self.publishing or getattr(self, "_wa_checking", False):
            return
        self._wa_checking = True
        near_slot = self.awake_needed(datetime.now())

        def worker():
            try:
                is_open = self.whatsapp.is_open()
                if not is_open and near_slot and self.running:
                    ok, msg = self.whatsapp.ensure_open()
                    self.post_log(msg)
                    is_open = ok
                self.ui_queue.put(("wa", is_open))
            except Exception:
                pass
            finally:
                self._wa_checking = False
        threading.Thread(target=worker, daemon=True, name="WhatsStatusCheckWA").start()

    def on_whatsapp_state(self, is_open):
        was = self.wa_open
        self.wa_open = is_open
        self._set_pulse(self.pulse_wa, "WhatsApp aberto" if is_open else "WhatsApp fechado", "ok" if is_open else "bad")
        if was is True and not is_open:
            self.log_message("O WhatsApp foi fechado. O programa abre-o sozinho antes do próximo horário.")
            self.toast("O WhatsApp foi fechado. Será aberto automaticamente antes do próximo horário.", "warn", 6000)

    # ---------------------------------------------------------------- Alertas do dia
    def check_missed(self, now):
        """Horário que passou sem publicar -> regista, avisa. No fim do dia: resumo."""
        if not self.running or not self.publishes_on(now):
            return
        date_text = now.strftime("%Y-%m-%d")
        grace = timedelta(minutes=max(1, int(self.sched_cfg.get("grace_minutes", 10))))
        enabled, last_end, ok_count, pending_catchup = 0, None, 0, False
        for i, slot in enumerate(self.sched_cfg.get("slots", [])[:3]):
            if not slot.get("enabled"): continue
            try: start = self._slot_datetime(slot, now)
            except Exception: continue
            enabled += 1
            end = start + grace
            last_end = end if last_end is None or end > last_end else last_end
            status = self.scheduler_state.status(date_text, i)
            if status in ("done", "unconfirmed"):
                ok_count += status == "done"
                continue
            if status in ("missed", "catchup") or now < end or self.publishing:
                if status == "catchup": pending_catchup = True
                continue
            never_tried = (date_text, i) not in self.last_attempt
            if self.sched_cfg.get("catch_up", True) and never_tried and self.alive_since > start:
                # O PC/programa não estava a funcionar à hora: publica agora (recuperação)
                self.scheduler_state.mark_catchup(date_text, i)
                pending_catchup = True
                self.log_message(f"O horário das {slot.get('time')} ficou para trás (PC desligado ou suspenso). "
                                 "Vai ser publicado agora.")
                self.toast(f"A recuperar o horário das {slot.get('time')}: vai ser publicado agora.", "info", 6000)
                self.notify("A recuperar horário", f"O status das {slot.get('time')} vai ser publicado agora.")
                continue
            if self.alive_since > start or (self.started_at and self.started_at > end):
                reason = "O programa não estava a funcionar a essa hora (PC desligado, suspenso ou programa fechado)."
            else:
                reason = self.last_error.get((date_text, i)) or "Não foi possível publicar dentro da tolerância."
            self.scheduler_state.mark_missed(date_text, i)
            mode = slot.get("mode")
            kind = f"Fixo · {DAY_SHORT[now.weekday()]}" if mode == "Fixo" else "Aleatório"
            self.record(slot.get("time"), kind, "", "missed", reason)
            self.log_message(f"ATENÇÃO: o horário das {slot.get('time')} não foi publicado. {reason}")
            self.notify("Horário não publicado", f"{slot.get('time')}: {reason}")
            self.wa_notify("failed", "Status do WhatsApp NÃO publicado", f"{slot.get('time')} · {kind}\nMotivo: {reason}")
            self.toast(f"O horário das {slot.get('time')} não foi publicado. Veja o Histórico.", "bad", 8000)
        if enabled and last_end and now >= last_end and not self.publishing and not pending_catchup:
            if not self.scheduler_state.flag(date_text, "summary"):
                text = f"Hoje: {ok_count} de {enabled} status publicados."
                self.log_message("Resumo do dia — " + text)
                self.notify("Resumo do dia", text + (" Tudo certo." if ok_count == enabled else " Veja o Histórico."))
                self.wa_notify("summary_ok" if ok_count == enabled else "summary_fail", "Resumo do dia — Status do WhatsApp",
                               text + (" Tudo certo." if ok_count == enabled else " Veja o Histórico no WhatsStatusBot."))

    def toast(self, text, tone="ok", duration=3500):
        """Mensagem no canto (só na thread principal)."""
        try: self.toaster.show(text, tone, duration)
        except Exception: pass

    def post_toast(self, text, tone="ok", duration=4500):
        """Mensagem no canto, a partir de qualquer thread."""
        self.ui_queue.put(("toast", (text, tone, duration)))

    def notify(self, title, message):
        """Notificação do Windows junto ao relógio (seguro a partir de qualquer thread)."""
        try:
            if self.tray: self.tray.notify(title, message)
        except Exception:
            pass

    def on_resumed(self, seconds):
        """O PC voltou de uma suspensão."""
        if seconds < 60:
            return
        minutes = int(seconds // 60)
        since = datetime.now() - timedelta(seconds=seconds)
        msg = f"O PC esteve suspenso cerca de {minutes} min (desde as {since:%H:%M})."
        if self.sched_cfg.get("energy_mode", "always_on") == "always_on":
            self.log_message("ATENÇÃO: " + msg + " No modo «Sempre ligado» não use Suspender: "
                             "nesse período nada é publicado. Pode fechar a tampa ou deixar o ecrã apagar.")
            self.notify("O PC esteve suspenso", msg + " Neste modo não use Suspender.")
        else:
            self.log_message(msg)

    def create_group(self):
        """Cria uma subpasta «Grupo N» na pasta dos aleatórios e abre-a para lá pôr as fotos."""
        try:
            base = resolve_path(BASE_DIR, self.random_entry.get().strip() or "Conteudos/Aleatorios")
            base.mkdir(parents=True, exist_ok=True)
            n = 1
            while (base / f"Grupo {n}").exists(): n += 1
            folder = base / f"Grupo {n}"
            folder.mkdir()
            os.startfile(str(folder))
            self.toast(f"Criada a pasta «Grupo {n}». Ponha lá as fotos que saem juntas (pode mudar o nome).", "ok", 6000)
            self.log_message(f"Grupo criado: {folder}")
        except Exception as exc:
            self.toast(f"Não foi possível criar o grupo: {exc}", "bad")

    def load_ui(self):
        files = weekly_files(self.cfg)  # inclui a conversão das versões anteriores (vídeo de sábado à parte)
        for i, e in enumerate(self.fixed_entries):
            if files[i]: e.insert(0, files[i])
        self.random_entry.insert(0, existing_or_default(self.cfg.get("random_folder"), "Conteudos/Aleatorios"))
        self.published_entry.insert(0, existing_or_default(self.cfg.get("published_folder"), "Publicados"))
        slots = self.cfg.get("slots", [])
        for i in range(3):
            slot = slots[i] if i < len(slots) else {}
            self.enabled_vars[i].set(bool(slot.get("enabled", True)))
            self.time_vars[i].set(slot.get("time", ["08:00", "13:00", "18:00"][i]))
            self.mode_vars[i].set(slot.get("mode", "Aleatório"))
        self.update_energy_texts()
        self.gestao_url_entry.insert(0, self._gestao_url())
        self.central_url_entry.insert(0, self._central_url())
        if not self._gestao_key():
            set_badge(self.central_badge, "Por configurar", "muted")
            self.central_text.configure(text="Precisa da chave de integração (acima).")
        if self._gestao_key():
            self.gestao_key_entry.configure(placeholder_text="•••••••• (chave guardada — escreva outra para substituir)")
        else:
            self.gestao_key_entry.configure(placeholder_text="Chave de integração (GESTAO_KEY)")
        self.update_gestao_status()

    # ---------------------------------------------------------------- Registo
    def log_message(self, message):
        timestamp = datetime.now().strftime("%H:%M:%S")
        try:
            self.log.insert("end", f"[{timestamp}] {message}\n")
            self.log.see("end")
        except Exception:
            pass
        self.recent.appendleft(f"{timestamp}   {message}")
        try:
            for i, lbl in enumerate(self.recent_labels):
                lbl.configure(text=self.recent[i] if i < len(self.recent) else "")
        except Exception:
            pass
        try: register(message)
        except Exception: pass

    def post_log(self, message):
        self.ui_queue.put(("log", message))

    def post_refresh(self):
        self.ui_queue.put(("refresh", None))

    def process_ui_queue(self):
        try:
            while True:
                kind, value = self.ui_queue.get_nowait()
                if kind == "log": self.log_message(value)
                elif kind == "refresh": self.refresh()
                elif kind == "wake": self.on_wake(*value)
                elif kind == "chosen": self.on_chosen(*value)
                elif kind == "standby": self.on_standby(value)
                elif kind == "resumed": self.on_resumed(value)
                elif kind == "update": self.on_update_result(*value)
                elif kind == "toast": self.toast(*value)
                elif kind == "history":
                    if self.pages["historico"].winfo_ismapped(): self.render_history()
                elif kind == "wa": self.on_whatsapp_state(value)
                elif kind == "gestao": self.update_gestao_status(*value)
                elif kind == "central": self.on_central_state(*value)
                elif kind == "published_slot": self.schedule_suspend()
        except queue.Empty:
            pass

    # ---------------------------------------------------------------- Configuração
    def collect_config(self):
        slots = []
        for i in range(3):
            value = self.time_vars[i].get().strip()
            try: h, m = parse_hhmm(value)
            except ValueError: raise ValueError(f"Horário inválido no horário {i + 1}: {value}")
            mode = self.mode_vars[i].get()
            if mode not in ("Fixo", "Aleatório"):
                raise ValueError(f"Modo inválido no horário {i + 1}: {mode}")
            slots.append({"enabled": bool(self.enabled_vars[i].get()), "time": f"{h:02d}:{m:02d}", "mode": mode})
        data = dict(self.cfg)
        energy_mode = ENERGY_MODES.get(self.energy_var.get(), "always_on")
        data.update({
            "publish_days": [i for i, v in enumerate(self.day_vars) if v.get()],
            "auto_update": bool(self.auto_update_var.get()),
            "notify_published": bool(self.notify_ok_var.get()),
            "notify_failed": bool(self.notify_fail_var.get()),
            "notify_summary": bool(self.notify_summary_var.get()),
            "remind_15": bool(self.remind15_var.get()),
            "remind_5": bool(self.remind5_var.get()),
            "catch_up": bool(self.catch_up_var.get()),
            "fixed_files": [e.get().strip() for e in self.fixed_entries],
            "saturday_file": "",
            "fixed_file": next((e.get().strip() for e in self.fixed_entries if e.get().strip()), ""),
            "random_folder": relative_to_base(self.random_entry.get().strip()),
            "published_folder": relative_to_base(self.published_entry.get().strip()),
            "slots": slots,
            "start_with_windows": bool(self.start_windows_var.get()),
            "auto_start_scheduler": bool(self.auto_schedule_var.get()),
            "energy_mode": energy_mode,
            "wake_enabled": energy_mode == "sleep_wake",
            "resleep_after_publish": bool(self.resleep_var.get()),
            "theme": THEMES.get(self.theme_var.get(), "dark"),
            "accent": self.cfg.get("accent", "red"),
            "sidebar": self.cfg.get("sidebar", "auto"),
        })
        return data

    def _apply_config(self):
        self.cfg = self.collect_config()
        save_config(self.cfg)
        self.sched_cfg = dict(self.cfg)
        for i, slot in enumerate(self.cfg["slots"]):
            self.time_vars[i].set(slot["time"])
        self._set_windows_startup(self.cfg.get("start_with_windows", False))

    def save_ui(self, quiet=False):
        try:
            self._apply_config()
            if not quiet:
                self.log_message("Configuração guardada.")
                self.toast("Configuração guardada com sucesso.")
            self.refresh()
        except Exception as exc:
            self.log_message(f"Erro de configuração: {exc}")
            self.toast(f"Não foi guardado: {exc}", "bad", 6000)

    def save_config_quiet(self):
        try:
            self._apply_config(); return True
        except Exception as exc:
            self.log_message(f"Erro de configuração: {exc}"); return False

    # ---------------------------------------------------------------- Arranque com o Windows
    def _startup_command(self):
        if getattr(sys, "frozen", False):
            return f'"{Path(sys.executable).resolve()}" --minimized'
        exe = Path(sys.executable)
        pythonw = exe.with_name("pythonw.exe")
        if pythonw.exists(): exe = pythonw
        return f'"{exe}" "{BASE_DIR / "app.py"}" --minimized'

    def _set_windows_startup(self, enabled):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                if enabled:
                    winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, self._startup_command())
                else:
                    try: winreg.DeleteValue(key, APP_NAME)
                    except FileNotFoundError: pass
        except Exception as exc:
            self.log_message(f"Não foi possível alterar o arranque do Windows: {exc}")

    # ---------------------------------------------------------------- Escolha de ficheiros
    def _open_dialog(self, kind, field, title):
        if self.dialog_open:
            self.log_message("Já existe uma janela de escolha aberta (veja a barra de tarefas)."); return
        self.dialog_open = True
        callback = lambda path, error: self.ui_queue.put(("chosen", (field, path, error)))
        if kind == "file": dialogs.ask_file(self, title, callback)
        else: dialogs.ask_folder(self, title, callback)

    def choose_fixed(self, index=0):
        self._open_dialog("file", f"fixed:{index}", f"Seleccione o vídeo de {DAY_FULL[index]}")

    def choose_random_folder(self):
        self._open_dialog("folder", "random", "Seleccione a pasta dos conteúdos aleatórios")

    def on_chosen(self, field, path, error):
        self.dialog_open = False
        if error is not None:
            self.log_message(f"Erro na janela de escolha: {error}. Escreva o caminho no campo e clique em Guardar.")
            return
        if not path: return
        if field.startswith("fixed:"): target = self.fixed_entries[int(field.split(":")[1])]
        else: target = self.random_entry
        target.delete(0, "end"); target.insert(0, path); self.save_ui(quiet=True)
        what = (f"Vídeo de {DAY_FULL[int(field.split(':')[1])]}" if field.startswith("fixed:") else "Pasta dos aleatórios")
        self.toast(f"{what} escolhido e guardado.")
        self.lift(); self.focus_force()

    @staticmethod
    def _published_folder(cfg):
        path = resolve_path(BASE_DIR, cfg.get("published_folder") or "Publicados")
        path.mkdir(parents=True, exist_ok=True)
        return path

    # ---------------------------------------------------------------- Estado / painel
    def slot_status(self, index, slot, now):
        """(texto, tom) do estado de um horário hoje."""
        if not slot.get("enabled"): return "Desactivado", "muted"
        if not self.publishes_on(now): return f"Sem publicação ({WEEKDAY_NAMES[now.weekday()]})", "muted"
        date_text = now.strftime("%Y-%m-%d")
        state = self.scheduler_state.data.get(self.scheduler_state.key(date_text, index))
        if state == "done": return "Publicado", "ok"
        if state == "unconfirmed": return "Por confirmar", "warn"
        if state == "catchup": return ("A recuperar…" if self.publishing else "A recuperar"), "warn"
        if state == "missed": return "Não publicado", "bad"
        try: start = self._slot_datetime(slot, now)
        except Exception: return "Horário inválido", "bad"
        if now < start: return ("Agendado", "info") if self.running else ("Parado", "muted")
        if self._in_window(slot, now): return ("A publicar…", "warn") if self.publishing else ("Agora", "warn")
        return "Não publicado", "bad"

    def refresh(self):
        now = datetime.now()
        ui_fixed = [e.get().strip() for e in self.fixed_entries]
        items = available_media(resolve_path(BASE_DIR, self.random_entry.get().strip()), ui_fixed)
        count = len(items)
        for i, b in enumerate(self.fixed_day_badges):
            if i == now.weekday(): set_badge(b, "Hoje", "info")
            elif not ui_fixed[i]: set_badge(b, "Sem vídeo", "warn")
            else: b.configure(text="", fg_color="transparent")
        today_fixed = self.rotation.pick(self.sched_cfg, now.date())[1]
        groups = sum(1 for it in items if it.is_dir())
        set_badge(self.random_count, f"{count} disponíveis" + (f" · {groups} em grupo" if groups else ""), "ok" if count else "warn")

        # KPI
        v, d = self.kpi["estado"]
        v.configure(text="Activo" if self.running else "Parado", text_color=C["ok"] if self.running else C["muted"])
        d.configure(text=f"desde {self.started_at:%H:%M}" if self.running and self.started_at else "Inicie para publicar nos horários")
        nxt = self.next_publication(now)
        v, d = self.kpi["proximo"]
        if nxt:
            when, mode = nxt
            v.configure(text=when.strftime("%H:%M"))
            delta = (when.date() - now.date()).days
            day_txt = "Hoje" if delta == 0 else ("Amanhã" if delta == 1 else f"{WEEKDAY_NAMES[when.weekday()]} {when.day:02d}")
            d.configure(text=f"{day_txt} · {mode}")
        else:
            v.configure(text="—"); d.configure(text="Nenhum horário activo" if self.running else "Agendamento parado")
        v, d = self.kpi["aleatorios"]
        v.configure(text=str(count), text_color=C["text"] if count else C["warn"])
        d.configure(text="na pasta de aleatórios" if count else "Acrescente conteúdos à pasta")
        mode = self.sched_cfg.get("energy_mode", "always_on")
        v, d = self.kpi["semana"]
        st = self.pubs.stats(now)
        v.configure(text=f"{st['week_ok']}/{st['week_total']}" if st["week_total"] else "—", text_color=C["text"])
        d.configure(text=f"{st['rate']}% de sucesso" if st["rate"] is not None else "Ainda sem publicações registadas")

        # Plano de hoje + Agenda
        for i, slot in enumerate(self.sched_cfg.get("slots", [])[:3]):
            t, m, s = self.plan_rows[i]
            t.configure(text=slot.get("time", "--:--"), text_color=C["text"] if slot.get("enabled") else C["faint"])
            is_fixed = slot.get("mode") == "Fixo"
            set_badge(m, f"Fixo · {today_fixed}" if is_fixed and today_fixed in DAY_SHORT else slot.get("mode", "—"),
                      "info" if is_fixed else "ink")
            text, tone = self.slot_status(i, slot, now)
            set_badge(s, text, tone)
            set_badge(self.agenda_badges[i], text, tone)

        # Menu lateral
        self._set_pulse(self.pulse_sched, "Agendamento activo" if self.running else "Agendamento parado", "ok" if self.running else "muted")
        self._set_pulse(self.pulse_next, f"Próximo: {nxt[0]:%H:%M} · {nxt[1]}" if nxt else "Próximo: —", "info" if nxt else "muted")
        ac = power.on_ac_power()
        self._set_pulse(self.pulse_power, ("Corrente" if ac else "Bateria") + (" · sempre ligado" if mode == "always_on" else " · suspender"),
                        "ok" if ac or mode != "always_on" else "warn")
        try:
            self.toggle_btn.configure(text="Parar agendamento" if self.running else "Iniciar agendamento",
                                      fg_color=C["bad_soft"] if self.running else C["ink"],
                                      text_color=C["bad"] if self.running else C["on_ink"],
                                      hover_color=C["surface3"] if self.running else C["ink_strong"])
        except Exception:
            pass

    def next_publication(self, now):
        if not self.running: return None
        for offset in range(8):
            day = now + timedelta(days=offset)
            if not self.publishes_on(day): continue
            date_text = day.strftime("%Y-%m-%d"); best = None
            for i, slot in enumerate(self.sched_cfg.get("slots", [])[:3]):
                if not slot.get("enabled"): continue
                try:
                    candidate = self._slot_datetime(slot, day)
                    if offset == 0:
                        finished = self.scheduler_state.finished(date_text, i)
                        pending_now = self._in_window(slot, now) and not finished
                        if finished or (candidate <= now and not pending_now): continue
                    if best is None or candidate < best[0]: best = (candidate, slot.get("mode"))
                except Exception:
                    pass
            if best: return best
        return None

    # ---------------------------------------------------------------- Agendador
    def publishes_on(self, day):
        days = self.sched_cfg.get("publish_days", DEFAULT_PUBLISH_DAYS)
        return day.weekday() in days

    def _slot_datetime(self, slot, day):
        h, m = parse_hhmm(slot.get("time"))
        return day.replace(hour=h, minute=m, second=0, microsecond=0)

    def _in_window(self, slot, now):
        try: start = self._slot_datetime(slot, now)
        except Exception: return False
        grace = max(1, int(self.sched_cfg.get("grace_minutes", 10)))
        return start <= now < start + timedelta(minutes=grace)

    def slot_due(self, index, slot, now, date_text):
        if not slot.get("enabled"): return False
        if not self.publishes_on(now): return False
        catching_up = self.scheduler_state.status(date_text, index) == "catchup"
        if not catching_up and not self._in_window(slot, now): return False
        if self.scheduler_state.finished(date_text, index): return False
        last = self.last_attempt.get((date_text, index))
        retry = max(1, int(self.sched_cfg.get("retry_minutes", 2)))
        if last is not None and now - last < timedelta(minutes=retry): return False
        return True

    def toggle_scheduler(self):
        if self.running: self.stop_scheduler()
        else: self.start_scheduler()

    def start_scheduler(self):
        if self.running: return
        if not self.save_config_quiet(): return
        self.running = True
        self.started_at = datetime.now()
        self.log_message("Agendamento iniciado.")
        self.toast("Agendamento iniciado.")
        self.worker = threading.Thread(target=self.scheduler_loop, daemon=True, name="WhatsStatusScheduler")
        self.worker.start()
        self.refresh()

    def stop_scheduler(self):
        self.running = False
        self.log_message("Agendamento parado.")
        self.toast("Agendamento parado. Nada será publicado até o voltar a iniciar.", "warn")
        self.refresh()

    def scheduler_loop(self):
        while self.running:
            try:
                if not self.publishing:
                    cfg = self.sched_cfg
                    now = datetime.now(); date_text = now.strftime("%Y-%m-%d")
                    for i, slot in enumerate(cfg.get("slots", [])[:3]):
                        if not self.running or self.publishing: break
                        if self.slot_due(i, slot, now, date_text):
                            self.execute_slot(i, slot, cfg, date_text)
                            break
            except Exception as exc:
                self.post_log(f"Erro inesperado no agendador: {exc}")
            time.sleep(1)

    def _prepare_screen(self):
        """Acende o ecrã (modo sempre ligado) e confirma que não está bloqueado."""
        power.nudge_display()
        time.sleep(1.5)
        return not power.session_locked()

    def execute_slot(self, index, slot, cfg, date_text):
        self.publishing = True
        self.last_attempt[(date_text, index)] = datetime.now()
        mode = slot.get("mode")
        retry = int(cfg.get("retry_minutes", 2))
        catching_up = self.scheduler_state.status(date_text, index) == "catchup"
        if catching_up:
            n = self.catchup_attempts.get((date_text, index), 0) + 1
            self.catchup_attempts[(date_text, index)] = n
            if n > 3:
                self.publishing = False
                reason = self.last_error.get((date_text, index)) or "A recuperação falhou 3 vezes."
                self.scheduler_state.mark_missed(date_text, index)
                kind = f"Fixo · {DAY_SHORT[_date_of(date_text).weekday()]}" if mode == "Fixo" else "Aleatório"
                self.record(slot.get("time"), kind + " (recuperação)", "", "missed", reason)
                self.post_log(f"ATENÇÃO: não foi possível recuperar o horário das {slot.get('time')}. {reason}")
                self.notify("Horário não publicado", f"{slot.get('time')}: {reason}")
                self.wa_notify("failed", "Status do WhatsApp NÃO publicado", f"{slot.get('time')} · recuperação falhou\nMotivo: {reason}")
                return
        try:
            self.post_log(f"Horário {slot.get('time')} {'a recuperar' if catching_up else 'atingido'}. Modo: {mode}.")
            rot_idx, fixed_label, kind_label = None, "", "Aleatório"
            if mode == "Fixo":
                selected, fixed_label, rot_idx = self.rotation.pick(cfg, date_text)
                if selected is None:
                    self.last_error[(date_text, index)] = fixed_label
                    self.post_log(f"ERRO: {fixed_label}. Nova tentativa em {retry} min (dentro da tolerância).")
                    return
                self.post_log(f"Fixo do dia: vídeo de {fixed_label}.")
                kind_label = f"Fixo · {fixed_label}"
            else:
                available = available_media(resolve_path(BASE_DIR, cfg.get("random_folder", "")), all_fixed_paths(cfg))
                if not available:
                    self.last_error[(date_text, index)] = "Não havia aleatórios disponíveis na pasta."
                    self.post_log(f"Aleatório: não existem ficheiros disponíveis. Nova tentativa em {retry} min (dentro da tolerância).")
                    return
                selected = random.choice(available)
            if catching_up:
                kind_label += " (recuperado)"

            if not self._prepare_screen():
                self.last_error[(date_text, index)] = "O ecrã do Windows estava bloqueado (PIN)."
                self.notify("Ecrã bloqueado", f"Horário {slot.get('time')}: o Windows pede o PIN. Nova tentativa em {retry} min.")
                self.post_log("ERRO: o ecrã do Windows está bloqueado (pede PIN/palavra-passe). "
                              f"Nova tentativa em {retry} min. Veja Definições > Contas > Opções de início de sessão.")
                return

            self.post_log(f"Conteúdo escolhido: {item_label(selected)}")
            ok, message = self.whatsapp.publicar_status(selected)
            self.post_log(message)

            if not ok:
                if self.whatsapp.send_clicked:
                    self.notify("Publicação por confirmar", f"Horário {slot.get('time')}: verifique o Status no WhatsApp.")
                    self.scheduler_state.mark_unconfirmed(date_text, index)
                    self.rotation.confirm(date_text, rot_idx)  # provavelmente saiu: não repetir o mesmo vídeo
                    self.record(slot.get("time"), kind_label, selected, "unconfirmed", message)
                    self.wa_notify("failed", "Status do WhatsApp por confirmar",
                                   f"{slot.get('time')} · {kind_label} · {item_label(selected)}\nO envio foi feito mas não confirmado. Verifique o Status no WhatsApp.")
                    self.post_log("ATENÇÃO: 'Send' foi clicado mas a publicação não foi confirmada. "
                                  "Este horário NÃO será repetido hoje. Verifique o Status no WhatsApp.")
                else:
                    self.last_error[(date_text, index)] = message
                    self.post_log(f"Falhou antes do envio. Nova tentativa em {retry} min (dentro da tolerância).")
                    self.notify("Falha ao publicar", f"Horário {slot.get('time')}: {message} Nova tentativa em {retry} min.")
                return

            self.scheduler_state.mark_done(date_text, index)
            self.rotation.confirm(date_text, rot_idx)
            self.record(slot.get("time"), kind_label, selected, "ok")
            self.post_toast(f"Status das {slot.get('time')} publicado: {item_label(selected)}")
            self.ui_queue.put(("published_slot", None))
            self.wa_notify("published", "Status do WhatsApp publicado", f"{slot.get('time')} · {kind_label} · {item_label(selected)}")
            self.notify("Status publicado", f"{slot.get('time')} · {mode}{' · ' + fixed_label if fixed_label else ''}: {item_label(selected)}")
            if mode == "Aleatório":
                try:
                    destination = move_to_published(selected, self._published_folder(cfg))
                    self.post_log(f"Aleatório movido para Publicados: {destination.name}")
                except Exception as exc:
                    self.post_log(f"Publicação confirmada, mas erro ao mover: {exc}")
            else:
                self.post_log(f"Publicação fixa confirmada (vídeo de {fixed_label}).")
            self.post_refresh()
        finally:
            self.publishing = False

    # ---------------------------------------------------------------- Publicação manual
    def _can_publish_manually(self, allow_running=False):
        if self.running and not allow_running:
            self.log_message("Pare o agendamento antes de publicar manualmente (botão no Painel).")
            self.toast("Pare o agendamento antes de publicar manualmente.", "warn"); return False
        if self.publishing:
            self.log_message("Já existe uma publicação em curso. Aguarde.")
            self.toast("Já existe uma publicação em curso. Aguarde.", "warn"); return False
        return True

    def publish_fixed_now(self, allow_running=False, kind=None):
        if not self._can_publish_manually(allow_running): return
        self.save_config_quiet()
        selected, fixed_label, _idx = self.rotation.pick(self.cfg, datetime.now().date())
        if selected is None:
            self.log_message(f"Não foi possível publicar o fixo: {fixed_label}.")
            self.toast(f"Não foi possível publicar: {fixed_label}.", "bad", 6000); return
        self.log_message(f"Publicação manual do fixo de hoje ({fixed_label}): {item_label(selected)}.")
        self.toast(f"A publicar o fixo de hoje ({fixed_label})…", "info")
        self.publishing = True
        kind = kind or f"Fixo · {fixed_label} (manual)"
        threading.Thread(target=self.manual_fixed_worker, args=(selected, kind), daemon=True).start()

    def manual_fixed_worker(self, selected, kind="Fixo (manual)"):
        try:
            if not self._prepare_screen():
                self.post_log("ERRO: o ecrã do Windows está bloqueado. Não foi possível publicar.")
                self.record("Manual", kind, selected, "failed", "Ecrã do Windows bloqueado.")
                self.post_toast("Ecrã bloqueado: o Windows pede o PIN.", "bad")
                self.notify("Ecrã bloqueado", "O Windows pede o PIN. Não foi possível publicar."); return
            ok, message = self.whatsapp.publicar_status(selected); self.post_log(message)
            if ok:
                self.post_log("Publicação fixa confirmada. O ficheiro continua disponível.")
                self.record("Manual", kind, selected, "ok")
                self.post_toast(f"Status publicado: {item_label(selected)}")
                self.notify("Status publicado", f"Fixo: {item_label(selected)}")
            else:
                self.record("Manual", kind, selected, "unconfirmed" if self.whatsapp.send_clicked else "failed", message)
                self.post_toast(f"Falha ao publicar: {message}", "bad", 7000)
                self.notify("Falha ao publicar", str(message))
        except Exception as exc:
            self.post_log(f"Erro na publicação manual: {exc}")
        finally:
            self.publishing = False

    def publish_random_now(self):
        if not self._can_publish_manually(): return
        available = available_media(resolve_path(BASE_DIR, self.random_entry.get().strip()),
                                    [e.get().strip() for e in self.fixed_entries])
        if not available:
            self.log_message("Não existem aleatórios disponíveis.")
            self.toast("Não há aleatórios disponíveis. Acrescente ficheiros à pasta.", "warn"); return
        selected = random.choice(available); self.log_message(f"Publicação manual aleatória: {item_label(selected)}")
        self.toast(f"A publicar um aleatório: {item_label(selected)}…", "info")
        published = self._published_folder({"published_folder": self.published_entry.get().strip()})
        self.publishing = True
        threading.Thread(target=self.manual_worker, args=(selected, published), daemon=True).start()

    def manual_worker(self, selected, published):
        try:
            if not self._prepare_screen():
                self.post_log("ERRO: o ecrã do Windows está bloqueado. Não foi possível publicar.")
                self.notify("Ecrã bloqueado", "O Windows pede o PIN. Não foi possível publicar."); return
            ok, message = self.whatsapp.publicar_status(selected); self.post_log(message)
            if not ok:
                if self.whatsapp.send_clicked:
                    self.post_log("ATENÇÃO: 'Send' foi clicado mas sem confirmação. O ficheiro NÃO foi movido; verifique o Status.")
                self.record("Manual", "Aleatório (manual)", selected, "unconfirmed" if self.whatsapp.send_clicked else "failed", message)
                self.post_toast(f"Falha ao publicar: {message}", "bad", 7000)
                return
            self.record("Manual", "Aleatório (manual)", selected, "ok")
            self.post_toast(f"Status publicado: {item_label(selected)}")
            self.notify("Status publicado", f"Aleatório: {item_label(selected)}")
            try:
                destination = move_to_published(selected, published)
                self.post_log(f"Manual confirmado e movido para Publicados: {destination.name}")
            except Exception as exc:
                self.post_log(f"Publicação confirmada, mas erro ao mover: {exc}")
            self.post_refresh()
        except Exception as exc:
            self.post_log(f"Erro na publicação manual: {exc}")
        finally:
            self.publishing = False

    # ---------------------------------------------------------------- Energia
    def next_wake_time(self, now):
        cfg = self.sched_cfg
        lead = timedelta(minutes=max(1, int(cfg.get("wake_lead_minutes", 3))))
        best = None
        for offset in range(8):
            day = now + timedelta(days=offset)
            if not self.publishes_on(day): continue
            date_text = day.strftime("%Y-%m-%d")
            for i, slot in enumerate(cfg.get("slots", [])[:3]):
                if not slot.get("enabled"): continue
                try: when = self._slot_datetime(slot, day) - lead
                except Exception: continue
                if when <= now + timedelta(seconds=5): continue
                if self.scheduler_state.finished(date_text, i): continue
                if best is None or when < best: best = when
        return best

    def awake_needed(self, now):
        """True perto de um horário pendente (lead antes até ao fim da tolerância) ou a publicar."""
        if self.publishing: return True
        cfg = self.sched_cfg
        lead = timedelta(minutes=max(1, int(cfg.get("wake_lead_minutes", 3))))
        grace = timedelta(minutes=max(1, int(cfg.get("grace_minutes", 10))))
        # Publicação de teste marcada (funciona mesmo com o agendamento parado)
        if self.test_publish_at is not None and self.test_publish_at - lead <= now: return True
        if not self.running or not self.publishes_on(now): return False
        date_text = now.strftime("%Y-%m-%d")
        for i in range(3):
            if self.scheduler_state.status(date_text, i) == "catchup": return True
        for i, slot in enumerate(cfg.get("slots", [])[:3]):
            if not slot.get("enabled"): continue
            try: start = self._slot_datetime(slot, now)
            except Exception: continue
            if start - lead <= now < start + grace and not self.scheduler_state.finished(date_text, i):
                return True
        return False

    def manage_power(self, now):
        """Chamado a cada 0,5 s na thread principal."""
        mode = self.sched_cfg.get("energy_mode", "always_on")
        needed = self.awake_needed(now)

        if mode == "always_on":
            # Com o agendamento activo e ligado à corrente, o PC nunca suspende sozinho.
            power.set_keep_awake(needed or (self.running and power.on_ac_power()), display=needed)
        else:
            power.set_keep_awake(needed, display=needed)

        if needed and not self.was_needed:
            power.nudge_display()  # acender o ecrã antes do horário
        self.was_needed = needed

        # Temporizador de acordar (só no modo suspender e acordar, ou durante um teste)
        target = None
        if self.running and mode == "sleep_wake":
            target = self.next_wake_time(now)
        if self.test_wake_at is not None and (target is None or self.test_wake_at < target):
            target = self.test_wake_at
        if target is None:
            self.wake.cancel()
        elif target != self.wake.target:
            ok, message = self.wake.set(target)
            if message and not self.wake_warning_shown:
                self.log_message(message); self.wake_warning_shown = True

        # Teste de publicação
        if self.test_publish_at is not None and now >= self.test_publish_at:
            planned, self.test_publish_at = self.test_publish_at, None
            if (now - planned).total_seconds() > 120:
                msg = (f"Teste NÃO executado: estava marcado para as {planned:%H:%M:%S}, mas o PC estava suspenso "
                       f"e só voltou às {now:%H:%M:%S}. No modo «Sempre ligado» não use Suspender.")
                self.log_message("TESTE FALHOU: " + msg)
                self.notify("Teste falhou", msg)
            else:
                self.log_message("TESTE: hora da publicação de teste.")
                self.publish_fixed_now(allow_running=True, kind="Teste")

        # Suspender depois de publicar
        self.manage_suspend(now, needed)

    def schedule_suspend(self):
        """Chamado depois de uma publicação agendada com sucesso."""
        if self.sched_cfg.get("resleep_after_publish", True):
            self.suspend_after = datetime.now() + timedelta(minutes=2)
            self.suspend_at = None
            self.log_message("Publicado. Se ninguém usar o PC, ele suspende dentro de 2 minutos.")

    def manage_suspend(self, now, needed):
        if self.suspend_at is not None:
            if now < self.suspend_at:
                if power.idle_seconds() < 5:  # mexeu no rato/teclado durante a contagem
                    self.suspend_at = self.suspend_after = None
                    self.log_message("Suspensão cancelada: o PC está a ser usado.")
                    self.toast("Suspensão cancelada.", "info")
                return
            self.suspend_at = self.suspend_after = None
            if self.publishing or needed:
                return
            self.log_message("A suspender o PC (publicação concluída e ninguém a usá-lo).")
            self.after(500, power.suspend)
            return
        if self.suspend_after is None or now < self.suspend_after:
            return
        if not self.sched_cfg.get("resleep_after_publish", True) or now - self.suspend_after > timedelta(minutes=30):
            self.suspend_after = None  # opção desligada, ou o PC esteve sempre a ser usado
            return
        if self.publishing or needed or power.idle_seconds() < 90:
            return  # espera: outro horário perto, a publicar, ou alguém a usar o PC
        self.suspend_at = now + timedelta(seconds=30)
        self.toast("O PC vai suspender em 30 segundos. Mexa no rato para cancelar.", "warn", 30000)
        self.notify("A suspender o PC", "Status publicado. O PC suspende em 30 segundos — mexa no rato para cancelar.")

    def on_wake(self, target, resumed):
        now = datetime.now()
        late = (now - target).total_seconds() if target else 9999
        on_time = resumed and late <= 60
        if self.test_wake_at is not None and target == self.test_wake_at:
            self.test_wake_at = None
            if on_time:
                self.log_message(f"TESTE OK: o PC acordou sozinho às {now:%H:%M:%S}.")
                self.notify("Teste OK", f"O PC acordou sozinho às {now:%H:%M:%S}.")
                self.log_message("TESTE: ecrã BLOQUEADO — reveja as opções de início de sessão."
                                 if power.session_locked() else "TESTE: ecrã desbloqueado. Tudo pronto.")
            elif resumed:
                self.log_message(f"TESTE FALHOU: o PC NÃO acordou sozinho às {target:%H:%M:%S}; só reagiu quando foi "
                                 f"acordado manualmente às {now:%H:%M:%S}. Use o modo «Sempre ligado».")
                self.notify("Teste falhou", "O PC não acordou sozinho. Use o modo «Sempre ligado».")
            else:
                self.log_message("TESTE: o temporizador disparou, mas o PC não estava suspenso. Suspenda-o antes da hora indicada.")
            power.nudge_display()
            return
        if on_time:
            self.woken_at = now
            power.nudge_display()
            self.log_message(f"PC acordado da suspensão para o horário (acordar marcado às {target:%H:%M}).")

    def test_wake(self):
        self.test_wake_at = (datetime.now() + timedelta(minutes=2)).replace(microsecond=0)
        self.log_message(f"TESTE: suspenda agora o PC. Deve acordar sozinho às {self.test_wake_at:%H:%M:%S}.")
        self.toast(f"Teste activado: suspenda agora o PC. Deve acordar sozinho às {self.test_wake_at:%H:%M:%S}.", "info", 9000)

    def test_publish(self):
        if self.publishing:
            self.log_message("Já existe uma publicação em curso. Aguarde."); return
        self.save_config_quiet()
        if self.rotation.pick(self.cfg, datetime.now().date())[0] is None:
            self.log_message("TESTE: escolha primeiro o vídeo de hoje em Conteúdos.")
            self.toast("Escolha primeiro o vídeo de hoje em Conteúdos.", "warn"); return
        self.test_publish_at = (datetime.now() + timedelta(minutes=3)).replace(microsecond=0)
        self.log_message(f"TESTE: publicação do conteúdo fixo marcada para as {self.test_publish_at:%H:%M:%S}.")
        self.toast(f"Teste activado: publica às {self.test_publish_at:%H:%M:%S}. Pode fechar a tampa — não use Suspender.",
                   "info", 9000)

    def configure_windows(self):
        mode = ENERGY_MODES.get(self.energy_var.get(), "always_on")
        what = ("• ligado à corrente: o PC deixa de suspender e de hibernar;\n"
                "• ligado à corrente: fechar a tampa deixa de suspender;\n"
                "• o ecrã apaga-se após 5 minutos;\n") if mode == "always_on" else \
               "• permitir que o programa acorde o PC da suspensão;\n"
        if not messagebox.askyesno("Configurar Windows", "Isto vai:\n" + what +
                                   "• tentar desligar o pedido de PIN ao acordar.\n\nNa bateria o PC continua a funcionar como sempre.\n\nContinuar?"):
            return
        self.log_message("A configurar o Windows...")

        def worker():
            failed_required = False
            for description, ok, detail, required in power.configure_windows(mode):
                if ok: self.post_log(f"OK: {description}")
                elif required:
                    failed_required = True
                    self.post_log(f"FALHOU: {description}" + (f" ({detail})" if detail else ""))
                else:
                    self.post_log(f"Ignorado (precisa de administrador, não é obrigatório): {description}")
            self.post_log("Concluído." if not failed_required else
                          "Algumas definições falharam. Mande uma fotografia do Histórico para análise.")
            self.post_toast("Windows configurado." if not failed_required else
                            "Algumas definições falharam (veja o Histórico).", "ok" if not failed_required else "warn")
            self.post_log("Confirme em Definições > Contas > Opções de início de sessão que "
                          "«Se tiver saído, quando deverá o Windows pedir que inicie a sessão novamente?» está em «Nunca».")
        threading.Thread(target=worker, daemon=True).start()

    # ---------------------------------------------------------------- Bandeja
    def _apply_start_hidden(self):
        if self.start_hidden: self.hide_to_tray()

    def process_action_queue(self):
        try:
            while True:
                action = self.action_queue.get_nowait()
                if action == "show": self.show_from_tray()
                elif action == "toggle": self.toggle_scheduler()
                elif action == "fixed": self.publish_fixed_now()
                elif action == "random": self.publish_random_now()
                elif action == "exit": self.exit_app()
        except queue.Empty:
            pass

    def hide_to_tray(self):
        self.withdraw(); self.tray.set_scheduler_state(self.running)

    def show_from_tray(self):
        self.deiconify(); self.state("normal"); self.lift(); self.focus_force()
        self.after(300, self._apply_taskbar_icon)

    def close(self):
        if self.exit_requested: return
        self.log_message("Janela fechada: o programa continua activo na bandeja do sistema.")
        self.hide_to_tray()

    def exit_app(self):
        if self.exit_requested: return
        self.exit_requested = True
        self.running = False
        try: self.wake.stop()
        except Exception: pass
        try: power.set_keep_awake(False)
        except Exception: pass
        try: self.tray.stop()
        except Exception: pass
        self.destroy()

    def tick(self):
        if self.exit_requested: return
        now_t = datetime.now()
        if self.last_tick_at is not None and now_t - self.last_tick_at > timedelta(seconds=90):
            self.alive_since = now_t  # o PC esteve parado (suspenso/hibernado)
        self.last_tick_at = now_t
        self.process_action_queue()
        if self.exit_requested: return
        self.process_ui_queue()
        try: self.manage_power(datetime.now())
        except Exception as exc: self.log_message(f"Erro na gestão de energia: {exc}")
        try: self.maybe_install_update(datetime.now())
        except Exception as exc: self.log_message(f"Erro na actualização: {exc}")
        self.tick_count += 1
        if self.tick_count % 4 == 0:  # a cada 2 s
            try: self.refresh()
            except Exception: pass
            try: self.check_missed(datetime.now())
            except Exception as exc: register_error(f"check_missed: {exc}")
        try: self.tray.set_scheduler_state(self.running)
        except Exception: pass
        self.after(500, self.tick)
