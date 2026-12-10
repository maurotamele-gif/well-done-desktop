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


# ---------------- Aparência (igual ao botão ✦ da Gestão) ----------------
# Cor de destaque: (claro, escuro) para ink, ink_soft, ink_strong
ACCENTS = {
    "red":    {"name": "Vermelho", "dot": "#d9261f", "ink": ("#d9261f", "#ff5d54"), "ink_soft": ("#fdeceb", "#3a1816"), "ink_strong": ("#b21b15", "#ff8a83")},
    "gold":   {"name": "Dourado",  "dot": "#b97a00", "ink": ("#b97a00", "#f0b645"), "ink_soft": ("#fbf0d9", "#2f2410"), "ink_strong": ("#8a5b00", "#f6cc7a")},
    "blue":   {"name": "Azul",     "dot": "#2457d6", "ink": ("#2457d6", "#7ea3ff"), "ink_soft": ("#e8eefc", "#17213d"), "ink_strong": ("#1a43a8", "#a9c1ff")},
    "violet": {"name": "Violeta",  "dot": "#6d3fd0", "ink": ("#6d3fd0", "#a98bff"), "ink_soft": ("#efe9fc", "#241a3d"), "ink_strong": ("#5229a8", "#c6b3ff")},
    "green":  {"name": "Verde",    "dot": "#14804a", "ink": ("#14804a", "#43d18a"), "ink_soft": ("#e5f5ec", "#12291d"), "ink_strong": ("#0e6439", "#7fe3b0")},
}

# Menu lateral: auto (segue o tema), vermelho, branco, preto
SIDES = {
    "auto":  {"name": "Automático", "dot": None},
    "red":   {"name": "Vermelho", "dot": "#c8171d", "bg": "#c8171d", "text": "#ffffff", "muted": "#ffe1df", "faint": "#ffb9b4",
              "hover": "#b0141a", "active_bg": "#ffffff", "active_text": "#c8171d", "bar": "#ffffff", "line": "#a81217"},
    "white": {"name": "Branco", "dot": "#ffffff", "bg": "#ffffff", "text": "#1b1915", "muted": "#6b665b", "faint": "#9a9486",
              "hover": "#f3f1ec", "active_bg": None, "active_text": None, "bar": None, "line": "#e6e3dc"},
    "black": {"name": "Preto", "dot": "#000000", "bg": "#000000", "text": "#f3efe6", "muted": "#a49e90", "faint": "#756f62",
              "hover": "#1a1a1a", "active_bg": None, "active_text": None, "bar": None, "line": "#222222"},
}


def _mix(hex_a, hex_b, t):
    a = [int(hex_a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(hex_b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(b, a))


def apply_palette(accent="red", side="auto"):
    """Actualiza C com a cor de destaque e a cor do menu lateral. Chamar antes de construir a janela."""
    acc = ACCENTS.get(accent) or ACCENTS["red"]
    for key in ("ink", "ink_soft", "ink_strong"):
        C[key] = acc[key]
    ink_light = acc["ink"][0]
    # Fundos do tema claro com um toque da cor de destaque (como a Central); o escuro é neutro
    C["surface"] = (_mix(ink_light, "#ffffff", 0.06), "#0b0b0b")
    C["surface2"] = (_mix(ink_light, "#ffffff", 0.09), "#101010")
    C["surface3"] = (_mix(ink_light, "#ffffff", 0.13), "#1a1a1a")
    C["line"] = (_mix(ink_light, "#e6e6ea", 0.12), "#222222")
    C["line_strong"] = (_mix(ink_light, "#d2d2d8", 0.18), "#363636")
    TONES["ink"] = ("ink_strong", "ink_soft")

    sd = SIDES.get(side) or SIDES["auto"]
    if side == "auto" or sd.get("bg") is None:
        C.update({"side_bg": C["surface"], "side_text": C["text"], "side_muted": C["muted"], "side_faint": C["faint"],
                  "side_hover": C["surface3"], "side_active_bg": C["ink_soft"], "side_active_text": C["ink_strong"],
                  "side_bar": C["ink"], "side_line": C["line"]})
    else:
        same = lambda v: (v, v)
        C.update({
            "side_bg": same(sd["bg"]), "side_text": same(sd["text"]), "side_muted": same(sd["muted"]),
            "side_faint": same(sd["faint"]), "side_hover": same(sd["hover"]), "side_line": same(sd["line"]),
            "side_active_bg": same(sd["active_bg"]) if sd["active_bg"] else
                (ACCENTS.get(accent, ACCENTS["red"])["ink_soft"][0 if side == "white" else 1],) * 2,
            "side_active_text": same(sd["active_text"]) if sd["active_text"] else
                (ACCENTS.get(accent, ACCENTS["red"])["ink_strong"][0 if side == "white" else 1],) * 2,
            "side_bar": same(sd["bar"]) if sd["bar"] else (ACCENTS.get(accent, ACCENTS["red"])["ink"][0 if side == "white" else 1],) * 2,
        })


apply_palette("red", "auto")
