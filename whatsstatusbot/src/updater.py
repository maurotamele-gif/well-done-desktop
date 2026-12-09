"""Actualizações automáticas a partir das Releases do GitHub.

O GitHub Actions publica cada versão como Release com a etiqueta «whatsstatusbot-vX.Y.Z»
e o ficheiro WhatsStatusBot-Setup.exe. O programa:
  1. pergunta à API do GitHub qual é a versão mais recente;
  2. se for mais nova, descarrega o instalador (verifica tamanho e SHA-256);
  3. num momento seguro (sem publicação a decorrer nem próxima), corre-o em modo
     silencioso e fecha-se; o instalador volta a abrir o programa no fim.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

REPO = "maurotamele-gif/well-done-desktop"
TAG_PREFIX = "whatsstatusbot-v"
ASSET_NAME = "WhatsStatusBot-Setup.exe"
USER_AGENT = "WellDone-WhatsStatusBot"
CREATE_NO_WINDOW = 0x08000000


def parse_version(text):
    parts = [int(x) for x in re.findall(r"\d+", str(text))[:4]]
    return tuple(parts + [0] * (4 - len(parts)))


def _get_json(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)


def check_latest(current_version):
    """Devolve dict da versão mais nova que a actual, ou None se já está actualizado."""
    releases = _get_json(f"https://api.github.com/repos/{REPO}/releases?per_page=30")
    best = None
    for rel in releases:
        if rel.get("draft") or rel.get("prerelease"):
            continue
        tag = str(rel.get("tag_name") or "")
        if not tag.startswith(TAG_PREFIX):
            continue
        asset = next((a for a in rel.get("assets", []) if a.get("name") == ASSET_NAME), None)
        if not asset:
            continue
        version = tag[len(TAG_PREFIX):]
        if best is None or parse_version(version) > parse_version(best["version"]):
            best = {
                "version": version,
                "url": asset.get("browser_download_url"),
                "size": int(asset.get("size") or 0),
                "digest": asset.get("digest") or "",
                "notes": (rel.get("body") or "").strip(),
            }
    if best and parse_version(best["version"]) > parse_version(current_version):
        return best
    return None


def download(info):
    """Descarrega o instalador para a pasta temporária e devolve o caminho."""
    url = str(info.get("url") or "")
    if not url.startswith("https://github.com/"):
        raise ValueError("Endereço de transferência inesperado.")
    target = Path(tempfile.gettempdir()) / f"WhatsStatusBot-Setup-{info['version']}.exe"
    partial = target.with_suffix(".part")
    sha = hashlib.sha256()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp, open(partial, "wb") as out:
        while True:
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            sha.update(chunk)
            out.write(chunk)
    size = partial.stat().st_size
    if info.get("size") and size != info["size"]:
        partial.unlink(missing_ok=True)
        raise ValueError("Transferência incompleta.")
    digest = str(info.get("digest") or "")
    if digest.startswith("sha256:") and digest.split(":", 1)[1].lower() != sha.hexdigest():
        partial.unlink(missing_ok=True)
        raise ValueError("O ficheiro descarregado não corresponde à versão publicada.")
    if target.exists():
        target.unlink()
    partial.rename(target)
    return target


def installed_copy(base_dir):
    """True se o programa está a correr da pasta do instalador (e não de uma cópia portátil)."""
    if not getattr(sys, "frozen", False):
        return False
    local = os.environ.get("LOCALAPPDATA", "")
    if not local:
        return False
    expected = Path(local) / "Programs" / "WhatsStatusBot"
    try:
        return Path(base_dir).resolve() == expected.resolve()
    except Exception:
        return False


CREATE_BREAKAWAY_FROM_JOB = 0x01000000


def write_update_script(path):
    """Cria um .cmd que espera o programa fechar e corre o instalador em silêncio.

    (Versões até à 1.11.0 passavam tudo numa só linha ao cmd e as aspas ficavam
    estragadas: o instalador nunca chegava a correr.)
    """
    path = Path(path)
    script = path.with_name("WhatsStatusBot-actualizar.cmd")
    log = path.with_name("WhatsStatusBot-actualizar.log")
    script.write_text(
        "@echo off\r\n"
        "ping -n 6 127.0.0.1 >nul\r\n"
        f'"{path}" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /LOG="{log}"\r\n',
        encoding="mbcs" if os.name == "nt" else "utf-8",
    )
    return script


def launch_installer(path):
    """Corre o instalador em silêncio uns segundos depois (dá tempo ao programa de fechar)."""
    script = write_update_script(path)
    args = ["cmd", "/c", str(script)]  # sem aspas dentro dos argumentos
    try:
        subprocess.Popen(args, creationflags=CREATE_NO_WINDOW | CREATE_BREAKAWAY_FROM_JOB, close_fds=True)
    except OSError:
        subprocess.Popen(args, creationflags=CREATE_NO_WINDOW, close_fds=True)
