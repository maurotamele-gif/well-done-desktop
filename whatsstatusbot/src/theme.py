"""Design system do WhatsStatusBot, igual ao da Central de Publicações (ui_kit.py).

Cores em pares (claro, escuro) — o CustomTkinter troca sozinho conforme o tema.
"""
import ctypes
import sys

from src.paths import ASSETS_DIR

# ---- Paleta (mesmos valores de --bg, --surface, --ink... da Central) ----
C = {
    "bg":          ("#ffffff", "#000000"),
    "surface":     ("#fdf2f2", "#0b0b0b"),
    "surface2":    ("#fcebeb", "#101010"),
    "surface3":    ("#fae3e2", "#1a1a1a"),
    "field":       ("#ffffff", "#0b0b0b"),
    "line":        ("#e4cfd2", "#222222"),
    "line_strong": ("#d3b3b7", "#363636"),
    "text":        ("#1b1915", "#f3efe6"),
    "muted":       ("#6b665b", "#a49e90"),
    "faint":       ("#9a9486", "#756f62"),
    "ink":         ("#d9261f", "#ff5d54"),
    "ink_soft":    ("#fdeceb", "#3a1816"),
    "ink_strong":  ("#b21b15", "#ff8a83"),
    "on_ink":      ("#ffffff", "#1b0907"),
    "ok":          ("#14804a", "#43d18a"),
    "ok_soft":     ("#e5f5ec", "#12291d"),
    "warn":        ("#a96a00", "#f0b645"),
    "warn_soft":   ("#fbf0d9", "#2f2410"),
    "bad":         ("#c4281f", "#ff6b61"),
    "bad_soft":    ("#fdeae8", "#341815"),
    "info":        ("#2457d6", "#7ea3ff"),
    "info_soft":   ("#e8eefc", "#17213d"),
    "story":       ("#d98a00", "#f3b53f"),
}

TONES = {
    "ok": ("ok", "ok_soft"),
    "warn": ("warn", "warn_soft"),
    "bad": ("bad", "bad_soft"),
    "info": ("info", "info_soft"),
    "ink": ("ink_strong", "ink_soft"),
    "muted": ("muted", "surface3"),
}

# Ícones (Segoe Fluent Icons no Windows 11, Segoe MDL2 Assets no Windows 10)
ICONS = {
    "home": "", "photo": "", "calendar": "", "history": "",
    "power": "", "play": "", "pause": "", "send": "",
    "shuffle": "", "pin": "", "folder": "", "save": "",
    "check": "", "clock": "", "test": "", "open": "",
    "clear": "", "settings": "", "download": "",
}

FONT = {"family": "Segoe UI", "semi": "Segoe UI Semibold", "icons": None}


def load_private_fonts():
    """Carrega a Inter (assets/fonts) só para este programa. Chamar ANTES de criar a janela."""
    if sys.platform != "win32":
        return
    try:
        gdi32 = ctypes.WinDLL("gdi32")
        FR_PRIVATE = 0x10
        for path in (ASSETS_DIR / "fonts").glob("*.otf"):
            gdi32.AddFontResourceExW(str(path), FR_PRIVATE, 0)
    except Exception:
        pass


def resolve_fonts(root):
    """Escolhe as famílias disponíveis. Chamar DEPOIS de criar a janela."""
    try:
        from tkinter import font as tkfont
        families = set(tkfont.families(root))
    except Exception:
        families = set()
    if "Inter" in families:
        FONT["family"] = "Inter"
        FONT["semi"] = "Inter SemiBold" if "Inter SemiBold" in families else "Inter"
    for name in ("Segoe Fluent Icons", "Segoe MDL2 Assets"):
        if name in families:
            FONT["icons"] = name
            break


def font(size=13, weight="normal", semi=False):
    import customtkinter as ctk
    family = FONT["semi"] if semi and weight == "normal" else FONT["family"]
    return ctk.CTkFont(family=family, size=int(round(size)), weight=weight)


def icon_font(size=15):
    import customtkinter as ctk
    return ctk.CTkFont(family=FONT["icons"] or FONT["family"], size=int(round(size)))
