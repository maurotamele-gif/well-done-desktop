"""Na primeira abertura de uma instalação nova, traz a configuração da cópia antiga
(C:\\WhatsStatusBot\\...) para não ter de configurar tudo de novo."""
import json
import shutil
from pathlib import Path

from src.paths import BASE_DIR

OLD_LOCATIONS = [
    Path(r"C:\WhatsStatusBot\dist\WhatsStatusBot"),
    Path(r"C:\WhatsStatusBot"),
]


def migrate_old_install():
    """Devolve uma mensagem se migrou alguma coisa, senão None."""
    if (BASE_DIR / "config.json").exists():
        return None
    for old in OLD_LOCATIONS:
        try:
            if not (old / "config.json").exists() or old.resolve() == BASE_DIR.resolve():
                continue
            data = json.loads((old / "config.json").read_text(encoding="utf-8"))
            # Pastas relativas da instalação antiga passam a apontar para lá (os ficheiros ficam onde estão)
            for key, default in (("random_folder", "Conteudos/Aleatorios"), ("published_folder", "Publicados")):
                value = str(data.get(key) or default)
                if not Path(value).is_absolute():
                    data[key] = str(old / value)
            (BASE_DIR / "config.json").write_text(json.dumps(data, ensure_ascii=False, indent=4), encoding="utf-8")
            (BASE_DIR / "Logs").mkdir(parents=True, exist_ok=True)
            for name in ("scheduler_state.json", "historico.txt"):
                if (old / "Logs" / name).exists():
                    shutil.copy2(old / "Logs" / name, BASE_DIR / "Logs" / name)
            return f"Configuração importada da instalação anterior: {old}"
        except Exception:
            continue
    return None
