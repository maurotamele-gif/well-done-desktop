"""Avisos por WhatsApp através da Gestão (a mesma ligação que a Central de Publicações usa).

POST {GESTAO_URL}/api/integracoes/automator/notify
cabeçalho X-Integration-Key = chave de integração (AUTOMATOR_SHARED_KEY na Gestão = GESTAO_KEY na Central)
corpo {"event": "post_published" | "post_failed", "title": "...", "body": "..."}

A Gestão envia a mensagem aos contactos de «Administração → Avisos WhatsApp» subscritos a:
  - «Central: publicação feita com sucesso»  (post_published)
  - «Central: publicação falhou ou ficou parcial»  (post_failed)

A chave fica guardada cifrada com o Windows (DPAPI): só este utilizador deste PC a consegue ler.
"""
import base64
import json
import urllib.error
import urllib.request

DEFAULT_URL = "https://well-done-gestao-production.up.railway.app"
EVENT_OK = "post_published"
EVENT_FAIL = "post_failed"
USER_AGENT = "WellDone-WhatsStatusBot"


def protect(text):
    """Cifra a chave com o Windows (DPAPI). Devolve texto base64 (ou '' se vazio)."""
    if not text:
        return ""
    try:
        import win32crypt
        blob = win32crypt.CryptProtectData(text.encode("utf-8"), "WhatsStatusBot", None, None, None, 0)
        return "dpapi:" + base64.b64encode(blob).decode("ascii")
    except Exception:
        return "plain:" + base64.b64encode(text.encode("utf-8")).decode("ascii")


def unprotect(value):
    if not value:
        return ""
    try:
        kind, data = value.split(":", 1)
        raw = base64.b64decode(data)
        if kind == "dpapi":
            import win32crypt
            return win32crypt.CryptUnprotectData(raw, None, None, None, 0)[1].decode("utf-8")
        return raw.decode("utf-8")
    except Exception:
        return ""


def send(url, key, event, title, body=""):
    """Envia um aviso. Devolve (ok, mensagem para o utilizador)."""
    url = (url or "").strip().rstrip("/")
    if not url or not key:
        return False, "Ligação à Gestão por configurar (página Avisos)."
    if not url.startswith("https://"):
        return False, "O endereço da Gestão tem de começar por https://"
    payload = json.dumps({"event": event, "title": title[:200], "body": body[:1500]}).encode("utf-8")
    req = urllib.request.Request(
        f"{url}/api/integracoes/automator/notify", data=payload, method="POST",
        headers={"Content-Type": "application/json", "X-Integration-Key": key, "User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8") or "{}")
        sent, failed = int(data.get("sent", 0)), int(data.get("failed", 0))
        if sent == 0 and failed == 0:
            return True, "A Gestão recebeu o aviso, mas não há contactos subscritos a este tipo de aviso."
        if failed:
            return True, f"Aviso enviado a {sent} contacto(s); falhou para {failed}."
        return True, f"Aviso enviado por WhatsApp a {sent} contacto(s)."
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            return False, "A Gestão recusou a chave de integração (chave errada)."
        if exc.code == 503:
            return False, "O WhatsApp da Gestão não está configurado."
        try:
            detail = json.loads(exc.read().decode("utf-8")).get("error", "")
        except Exception:
            detail = ""
        return False, f"A Gestão respondeu {exc.code}. {detail}".strip()
    except Exception as exc:
        return False, f"Sem ligação à Gestão: {exc}"


# ---------------- Central de Publicações: sinal de vida (para os lembretes) ----------------
DEFAULT_CENTRAL_URL = "https://shimmering-empathy-production-7843.up.railway.app"


def heartbeat(central_url, key, payload):
    """Diz à Central que o portátil está disponível. Devolve (ok, mensagem)."""
    url = (central_url or "").strip().rstrip("/")
    if not url or not key:
        return False, "Por configurar."
    if not url.startswith("https://"):
        return False, "O endereço da Central tem de começar por https://"
    req = urllib.request.Request(
        f"{url}/api/whatsstatusbot/heartbeat", data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "X-Integration-Key": key, "User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            json.loads(resp.read().decode("utf-8") or "{}")
        return True, "Ligado à Central."
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            return False, "A Central recusou a chave."
        if exc.code == 404:
            return False, "A Central ainda não tem a função de lembretes (falta actualizar a Central)."
        return False, f"A Central respondeu {exc.code}."
    except Exception as exc:
        return False, f"Sem ligação à Central: {exc}"
