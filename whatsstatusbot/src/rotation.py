"""Rotação dos vídeos fixos.

- Até 6 vídeos (config "fixed_files"); publica um por dia, pela ordem, e recomeça.
- Ao sábado publica "saturday_file" (se estiver escolhido); a rotação não avança nesse dia.
- A rotação só avança quando o vídeo do dia é publicado: se um dia falhar
  (sem corrente, por exemplo), no dia seguinte sai o vídeo que ficou por publicar.
- Vários horários «Fixo» no mesmo dia publicam o mesmo vídeo.

Estado guardado em Logs/rotation_state.json: {"next": 3, "day": "2026-12-09", "day_index": 2}
"""
import json
import threading
from datetime import date as date_cls, timedelta
from pathlib import Path

SATURDAY = 5
MAX_VIDEOS = 6
WEEKDAYS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]


def rotation_entries(cfg):
    """[(posição 0-5, caminho)] dos vídeos escolhidos, pela ordem."""
    files = list(cfg.get("fixed_files") or [])[:MAX_VIDEOS]
    entries = [(i, str(p).strip()) for i, p in enumerate(files) if str(p or "").strip()]
    if not entries and str(cfg.get("fixed_file") or "").strip():
        entries = [(0, str(cfg["fixed_file"]).strip())]  # compatibilidade com versões anteriores
    return entries


def all_fixed_paths(cfg):
    paths = [p for _i, p in rotation_entries(cfg)]
    if str(cfg.get("saturday_file") or "").strip():
        paths.append(str(cfg["saturday_file"]).strip())
    return paths


def _as_date(value):
    return value if isinstance(value, date_cls) else date_cls.fromisoformat(str(value)[:10])


class RotationState:
    def __init__(self, base_dir):
        self.path = Path(base_dir) / "Logs" / "rotation_state.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self.next, self.day, self.day_index = 0, None, 0
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.next = int(data.get("next", 0))
            self.day = data.get("day")
            self.day_index = int(data.get("day_index", 0))
        except Exception:
            pass

    def save(self):
        with self._lock:
            self.path.write_text(json.dumps({"next": self.next, "day": self.day, "day_index": self.day_index}, indent=4),
                                 encoding="utf-8")

    def pick(self, cfg, day):
        """Vídeo fixo do dia: (Path, rótulo, índice_na_rotação|None) ou (None, motivo, None)."""
        day = _as_date(day)
        saturday = str(cfg.get("saturday_file") or "").strip()
        if day.weekday() == SATURDAY and saturday:
            if Path(saturday).exists():
                return Path(saturday), "Sábado", None
            return None, "o vídeo de sábado não foi encontrado", None
        entries = rotation_entries(cfg)
        if not entries:
            return None, "nenhum vídeo fixo escolhido (Conteúdos)", None
        start = self.day_index if self.day == day.isoformat() else self.next
        for k in range(len(entries)):
            idx = (start + k) % len(entries)
            pos, path = entries[idx]
            if Path(path).exists():
                return Path(path), f"Vídeo {pos + 1}", idx
        return None, "nenhum dos vídeos fixos foi encontrado", None

    def confirm(self, day, idx):
        """Chamar depois de publicar o vídeo do dia (avança a rotação uma vez por dia)."""
        if idx is None:
            return
        day = _as_date(day).isoformat()
        if self.day != day:
            self.day, self.day_index, self.next = day, idx, idx + 1
            self.save()

    def preview(self, cfg, start_day, days=7, publish_days=None):
        """[(«Qua 09», rótulo)] dos próximos dias, supondo que todos publicam."""
        start_day = _as_date(start_day)
        entries = rotation_entries(cfg)
        saturday = str(cfg.get("saturday_file") or "").strip()
        nxt, out = self.next, []
        for k in range(days):
            d = start_day + timedelta(days=k)
            tag = f"{WEEKDAYS[d.weekday()]} {d.day:02d}"
            if publish_days is not None and d.weekday() not in publish_days:
                out.append((tag, "Sem publicação")); continue
            if d.weekday() == SATURDAY and saturday:
                out.append((tag, "Sábado")); continue
            if not entries:
                out.append((tag, "—")); continue
            if self.day == d.isoformat():
                idx = self.day_index % len(entries)
            else:
                idx = nxt % len(entries)
                nxt = idx + 1
            out.append((tag, f"Vídeo {entries[idx][0] + 1}"))
        return out
