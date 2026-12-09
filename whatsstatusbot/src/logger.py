import threading
from datetime import datetime

from src.paths import BASE_DIR

LOG_FILE = BASE_DIR / "Logs" / "historico.txt"
_lock = threading.Lock()


MAX_BYTES = 2 * 1024 * 1024  # 2 MB: depois passa para historico_anterior.txt


def _rotate():
    try:
        if LOG_FILE.exists() and LOG_FILE.stat().st_size > MAX_BYTES:
            old = LOG_FILE.with_name("historico_anterior.txt")
            if old.exists():
                old.unlink()
            LOG_FILE.rename(old)
    except Exception:
        pass


def register(message):
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    _rotate()
    with _lock, LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(
            f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | "
            f"{message}\n"
        )


def register_error(text):
    """Erros inesperados ficam em Logs/erros.txt (para análise)."""
    path = LOG_FILE.with_name("erros.txt")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with _lock, path.open("a", encoding="utf-8") as f:
            f.write(f"\n===== {datetime.now():%Y-%m-%d %H:%M:%S} =====\n{text}\n")
    except Exception:
        pass
