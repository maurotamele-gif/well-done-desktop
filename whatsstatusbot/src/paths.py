import sys
from pathlib import Path


def get_base_dir():
    """Pasta onde ficam config.json, Logs, Conteudos e Publicados.

    - Em modo .exe (PyInstaller): a pasta do WhatsStatusBot.exe
      (e NÃO a pasta _internal).
    - Em modo Python: a pasta do projecto (onde está app.py).
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


BASE_DIR = get_base_dir()


def get_resource_dir():
    """Pasta dos recursos internos (logótipo, ícone, tipos de letra).

    No .exe ficam em _internal (sys._MEIPASS); em Python, na pasta do projecto.
    """
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    return Path(__file__).resolve().parent.parent


ASSETS_DIR = get_resource_dir() / "assets"
