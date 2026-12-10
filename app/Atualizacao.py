"""Verifica novas versões publicadas no GitHub e instala a atualização."""
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
from urllib.request import Request, urlopen

from Configuracao import USER_AGENT, VERSION

REPO = "cmarkoski/Guia-do-exilado"
LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
DOWNLOAD_PREFIX = f"https://github.com/{REPO}/releases/download/"
ASSET = re.compile(r"GuiaDoExilado-Setup-(\d+\.\d+\.\d+)\.exe")
log = logging.getLogger("atualizacao")


def parse_version(text):
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", text.strip())
    return tuple(map(int, match.groups())) if match else None


def can_update():
    """Só o programa instalado se atualiza; rodando pelo código-fonte, não."""
    return getattr(sys, "frozen", False) and sys.platform == "win32"


def latest_release():
    """Devolve (versão, url do instalador, tamanho) se houver versão mais nova; senão None."""
    request = Request(LATEST, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    with urlopen(request, timeout=8) as response:
        data = json.loads(response.read(2_000_000))
    newest = parse_version(data.get("tag_name", ""))
    current = parse_version(VERSION)
    if not newest or not current or newest <= current:
        return None
    for asset in data.get("assets", []):
        name, url = asset.get("name", ""), asset.get("browser_download_url", "")
        found = ASSET.fullmatch(name)
        if found and parse_version(found[1]) == newest and url.startswith(DOWNLOAD_PREFIX):
            return ".".join(map(str, newest)), url, int(asset.get("size") or 0)
    return None


def download(url, size, progress=None):
    """Baixa o instalador para a pasta temporária e confere o tamanho anunciado."""
    if not url.startswith(DOWNLOAD_PREFIX):
        raise ValueError("Endereço de atualização inesperado.")
    target = os.path.join(tempfile.gettempdir(), url.rsplit("/", 1)[-1])
    request = Request(url, headers={"User-Agent": USER_AGENT})
    received = 0
    with urlopen(request, timeout=30) as response, open(target, "wb") as output:
        while chunk := response.read(256 * 1024):
            received += len(chunk)
            if received > 200 * 1024 * 1024:
                raise ValueError("Arquivo de atualização grande demais.")
            output.write(chunk)
            if progress and size:
                progress(received / size)
    if size and received != size:
        os.remove(target)
        raise ValueError("O download veio incompleto. Tente de novo.")
    return target


def installer_command(path):
    """Linha de comando do instalador silencioso; /ATUALIZAR=1 faz ele reabrir o programa no fim."""
    return [str(path), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/ATUALIZAR=1"]


def start_installer(path):
    """Roda o instalador direto (sem cmd, cujas aspas quebravam o caminho) e deixa o programa fechar.

    O instalador fecha o programa sozinho se ele ainda estiver aberto (CloseApplications) e o reabre no fim.
    """
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(installer_command(path), creationflags=flags, close_fds=True)
    log.info("Instalador iniciado: %s", path)
