"""Registo estruturado das publicações (Logs/publicacoes.jsonl), para o Histórico e as estatísticas.

Cada linha: {"ts": "2026-12-09T08:00:41", "slot": "08:00", "kind": "Fixo · Qua",
             "file": "video.mp4", "result": "ok", "detail": "..."}
result: "ok" | "unconfirmed" | "missed" | "failed"
"""
import csv
import json
import threading
from datetime import datetime, timedelta
from pathlib import Path

RESULT_LABELS = {
    "ok": ("Publicado", "ok"),
    "unconfirmed": ("Por confirmar", "warn"),
    "missed": ("Não publicado", "bad"),
    "failed": ("Falhou", "bad"),
}


class PublicationLog:
    def __init__(self, base_dir):
        self.path = Path(base_dir) / "Logs" / "publicacoes.jsonl"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def add(self, slot, kind, file, result, detail="", when=None):
        row = {
            "ts": (when or datetime.now()).replace(microsecond=0).isoformat(),
            "slot": slot or "",
            "kind": kind or "",
            "file": Path(str(file)).name if file else "",
            "result": result,
            "detail": str(detail or "")[:300],
        }
        with self._lock, self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return row

    def rows(self, limit=None):
        """Mais recentes primeiro."""
        if not self.path.exists():
            return []
        out = []
        with self._lock:
            lines = self.path.read_text(encoding="utf-8").splitlines()
        for line in reversed(lines):
            try:
                out.append(json.loads(line))
            except Exception:
                continue
            if limit and len(out) >= limit:
                break
        return out

    def stats(self, now=None, days=7):
        now = now or datetime.now()
        today = now.date().isoformat()
        since = (now - timedelta(days=days)).isoformat()
        rows = [r for r in self.rows() if r.get("ts", "") >= since]
        ok = sum(1 for r in rows if r.get("result") == "ok")
        total = len(rows)
        today_rows = [r for r in rows if r.get("ts", "").startswith(today)]
        return {
            "today_ok": sum(1 for r in today_rows if r.get("result") == "ok"),
            "today_total": len(today_rows),
            "week_ok": ok,
            "week_total": total,
            "rate": round(100 * ok / total) if total else None,
            "last_ok": next((r for r in rows if r.get("result") == "ok"), None),
        }

    def export_csv(self, target):
        rows = list(reversed(self.rows()))
        with open(target, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["Data", "Hora", "Horário", "Tipo", "Ficheiro", "Resultado", "Detalhe"])
            for r in rows:
                ts = r.get("ts", "")
                writer.writerow([ts[:10], ts[11:19], r.get("slot", ""), r.get("kind", ""), r.get("file", ""),
                                 RESULT_LABELS.get(r.get("result"), (r.get("result"), ""))[0], r.get("detail", "")])
        return len(rows)
