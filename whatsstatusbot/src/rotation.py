"""Vídeos fixos por dia da semana.

Seis vídeos (config "fixed_files"): Seg, Ter, Qua, Qui, Sex, Sáb — um para cada dia.
Repete todas as semanas. Ao domingo não há vídeo fixo.

Compatibilidade:
- v1.9.8/1.9.9 tinham «saturday_file» à parte: passa a ser o vídeo de sábado (6.º campo).
- versões antigas com um só «fixed_file»: usado em todos os dias.
"""
from datetime import date as date_cls
from pathlib import Path

MAX_VIDEOS = 6
DAY_SHORT = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
DAY_FULL = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
SUNDAY = 6


def weekly_files(cfg):
    """Lista de 6 caminhos (segunda a sábado); '' = dia sem vídeo."""
    files = [str(p or "").strip() for p in list(cfg.get("fixed_files") or [])[:MAX_VIDEOS]]
    files += [""] * (MAX_VIDEOS - len(files))
    saturday = str(cfg.get("saturday_file") or "").strip()
    if saturday:
        files[5] = saturday
    if not any(files) and str(cfg.get("fixed_file") or "").strip():
        files = [str(cfg["fixed_file"]).strip()] * MAX_VIDEOS
    return files


def all_fixed_paths(cfg):
    return [p for p in weekly_files(cfg) if p]


def _as_date(value):
    return value if isinstance(value, date_cls) else date_cls.fromisoformat(str(value)[:10])


class RotationState:
    """Mantém a mesma interface da versão anterior (pick / confirm)."""

    def __init__(self, base_dir=None):
        pass

    def pick(self, cfg, day):
        """Vídeo fixo do dia: (Path, «Qua», índice) ou (None, motivo, None)."""
        wd = _as_date(day).weekday()
        if wd == SUNDAY:
            return None, "ao domingo não há vídeo fixo", None
        path = weekly_files(cfg)[wd]
        if not path:
            return None, f"não há vídeo escolhido para {DAY_FULL[wd]} (Conteúdos)", None
        if not Path(path).exists():
            return None, f"o vídeo de {DAY_FULL[wd]} não foi encontrado: {path}", None
        return Path(path), DAY_SHORT[wd], wd

    def confirm(self, day, idx):
        """Nada a guardar: o vídeo depende só do dia da semana."""
        return None
