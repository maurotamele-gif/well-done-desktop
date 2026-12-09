import threading
from datetime import datetime

from src.paths import BASE_DIR

LOG_FILE = BASE_DIR / "Logs" / "historico.txt"
_lock = threading.Lock()


def register(message):
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with _lock, LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(
            f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | "
            f"{message}\n"
        )
