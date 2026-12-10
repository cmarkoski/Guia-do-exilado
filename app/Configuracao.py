"""Caminhos, versão e registro de erros compartilhados pelo overlay."""
import logging
import os
import shutil
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

APP_NAME = "Guia do Exilado"
DISPLAY_NAME = "Guia do Exilado"
VERSION = "1.0.11"
THIRD_PARTY_NOTICE = "Este produto não é afiliado nem endossado pela Grinding Gear Games."


def resource(name):
    """Arquivo que acompanha o programa (dados, imagens, ícone).

    No executável gerado pelo PyInstaller, os arquivos ficam em sys._MEIPASS;
    rodando pelo código-fonte, ficam ao lado deste módulo.
    """
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / name


def _contact():
    """Contato exigido pela GGG no User-Agent.

    Vem de contato.txt, que o GitHub Actions gera a partir da variável CONTATO
    do repositório (Settings > Secrets and variables > Actions > Variables).
    """
    try:
        return resource("contato.txt").read_text(encoding="utf-8").strip() or "sem contato"
    except OSError:
        return os.environ.get("GUIA_CONTATO", "sem contato")


CONTACT = _contact()
USER_AGENT = f"GuiaDoExilado/{VERSION} (contact: {CONTACT})"


def _base(variable):
    value = os.environ.get(variable)
    return Path(value) if value else Path.home()


DATA_DIR = _base("APPDATA") / APP_NAME
LOG_DIR = _base("LOCALAPPDATA") / APP_NAME


def data_file(name, legacy_name=None):
    """Arquivo do usuário em %APPDATA%. Copia uma vez o arquivo antigo da pasta pessoal."""
    target = DATA_DIR / name
    legacy = Path.home() / (legacy_name or name)
    if not target.exists() and legacy.is_file():
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            shutil.copy2(legacy, target)
        except OSError:
            return legacy
    return target


def write_atomic(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def setup_logging():
    """Grava erros em arquivo; o pythonw não tem console para mostrar tracebacks."""
    path = LOG_DIR / "guia_do_exilado.log"
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(path, maxBytes=512_000, backupCount=2, encoding="utf-8")
    except OSError:
        handler = logging.NullHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
    return path
