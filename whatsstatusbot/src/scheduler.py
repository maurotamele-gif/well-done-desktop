import json
import threading
from datetime import datetime, timedelta
from pathlib import Path

KEEP_DAYS = 30


class SchedulerState:
    """Estado diário de cada slot, guardado em Logs/scheduler_state.json.

    Valores possíveis por slot/dia:
      "done"        -> publicado e confirmado
      "unconfirmed" -> 'Send' foi clicado mas não houve confirmação;
                       NÃO se volta a tentar (evita status duplicado)
    """

    def __init__(self, base_dir):
        self.path = Path(base_dir) / "Logs" / "scheduler_state.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self.data = self._load()
        self._prune()

    def _load(self):
        if not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _prune(self):
        limit = (datetime.now() - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
        old = [k for k in self.data if k.split("|", 1)[0] < limit]
        if old:
            for k in old:
                self.data.pop(k, None)
            self.save()

    def save(self):
        with self._lock:
            self.path.write_text(
                json.dumps(self.data, ensure_ascii=False, indent=4),
                encoding="utf-8"
            )

    def key(self, date_text, slot_index):
        return f"{date_text}|slot_{slot_index + 1}"

    def finished(self, date_text, slot_index):
        """True se o slot já não deve ser executado hoje."""
        return self.data.get(self.key(date_text, slot_index)) in ("done", "unconfirmed")

    # Compatibilidade com a v1.9
    def done(self, date_text, slot_index):
        return self.finished(date_text, slot_index)

    def mark_done(self, date_text, slot_index):
        self.data[self.key(date_text, slot_index)] = "done"
        self.save()

    def status(self, date_text, slot_index):
        return self.data.get(self.key(date_text, slot_index))

    def mark_catchup(self, date_text, slot_index):
        """Horário perdido porque o PC estava desligado/suspenso: publicar logo que possível (mesmo dia)."""
        self.data[self.key(date_text, slot_index)] = "catchup"
        self.save()

    def mark_missed(self, date_text, slot_index):
        self.data[self.key(date_text, slot_index)] = "missed"
        self.save()

    def flag(self, date_text, name):
        """Marcadores do dia (ex.: resumo enviado). Devolve True se já existia."""
        key = f"{date_text}|{name}"
        if self.data.get(key):
            return True
        self.data[key] = True
        self.save()
        return False

    def mark_unconfirmed(self, date_text, slot_index):
        self.data[self.key(date_text, slot_index)] = "unconfirmed"
        self.save()
