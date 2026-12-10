"""Preferências pequenas do usuário (ex.: margem da busca no Trade), em %APPDATA%."""
import json
import logging

from Configuracao import data_file, write_atomic

PATH = data_file("Preferencias.json")
log = logging.getLogger("preferencias")


def load_preference(key, default):
    try:
        return json.loads(PATH.read_text(encoding="utf-8")).get(key, default)
    except (OSError, ValueError, AttributeError):
        return default


def save_preference(key, value):
    try:
        data = json.loads(PATH.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data[key] = value
    try:
        write_atomic(PATH, json.dumps(data, ensure_ascii=False, indent=2))
    except OSError:
        log.warning("Não foi possível salvar a preferência %s", key, exc_info=True)
