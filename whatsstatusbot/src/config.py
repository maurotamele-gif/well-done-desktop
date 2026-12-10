import copy
import json

from src.paths import BASE_DIR

CONFIG_FILE = BASE_DIR / "config.json"

DEFAULT_CONFIG = {
    "fixed_file": "",
    # Rotação dos vídeos fixos: até 6, um por dia. Ao sábado publica saturday_file (se houver).
    "fixed_files": ["", "", "", "", "", ""],
    "saturday_file": "",
    # Dias em que se publica (0 = segunda ... 6 = domingo). Por defeito: segunda a sábado.
    "publish_days": [0, 1, 2, 3, 4, 5],
    # Procurar e instalar actualizações do GitHub automaticamente.
    "auto_update": True,
    # Avisos por WhatsApp através da Gestão (chave guardada cifrada com o Windows)
    "gestao_url": "https://well-done-gestao-production.up.railway.app",
    "gestao_key_protected": "",
    "notify_published": True,
    "notify_failed": True,
    "notify_summary": True,
    # Lembretes enviados pela Central se o portátil não estiver disponível
    "central_url": "https://shimmering-empathy-production-7843.up.railway.app",
    "remind_15": True,
    "remind_5": True,
    # Publicar no mesmo dia os horários perdidos com o PC desligado/suspenso
    "catch_up": True,
    "random_folder": "Conteudos/Aleatorios",
    "published_folder": "Publicados",
    "slots": [
        {"enabled": True, "time": "08:00", "mode": "Fixo"},
        {"enabled": True, "time": "13:00", "mode": "Aleatório"},
        {"enabled": True, "time": "18:00", "mode": "Aleatório"},
    ],
    "start_with_windows": False,
    "auto_start_scheduler": True,
    # Minutos de tolerância depois do horário (ex.: PC ocupado às 13:00:00).
    "grace_minutes": 10,
    # Intervalo entre novas tentativas, dentro da tolerância, se falhar antes do envio.
    "retry_minutes": 2,
    # Acordar o PC da suspensão X minutos antes de cada horário.
    # Modo de energia: "always_on" (recomendado em portáteis Modern Standby/S0)
    # ou "sleep_wake" (suspender e acordar; só em PCs com S3).
    "energy_mode": "always_on",
    # Aspecto: "dark", "light" ou "system"
    "theme": "dark",
    # Aparência (botão ✦): cor de destaque e cor do menu lateral, como na Gestão
    "accent": "red",
    "sidebar": "auto",
    "wake_enabled": True,
    "wake_lead_minutes": 3,
    # Voltar a suspender depois de publicar, se foi o programa que acordou o PC
    # e ninguém mexeu no rato/teclado durante resleep_idle_seconds.
    "resleep_after_publish": True,
    "resleep_idle_seconds": 120,
}


def load_config():
    data = copy.deepcopy(DEFAULT_CONFIG)
    if CONFIG_FILE.exists():
        try:
            loaded = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data.update(loaded)
        except Exception:
            pass
    if not isinstance(data.get("slots"), list) or len(data["slots"]) < 3:
        data["slots"] = copy.deepcopy(DEFAULT_CONFIG["slots"])
    return data


def save_config(data):
    CONFIG_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=4),
        encoding="utf-8"
    )
