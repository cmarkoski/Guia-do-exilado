"""Ícones de moedas (oficiais, do Trade) e cor/tipo das gemas (tabela do PoB2).

Moedas: a lista "static" do Trade do PoE2 traz o nome e a imagem de cada moeda/orb. O programa baixa
cada ícone uma vez e guarda em %APPDATA%\\Guia do Exilado\\Icones. Sem internet, nada aparece e o
resto continua funcionando.

Gemas: não há imagem oficial com endereço fixo, então o programa desenha a gema na cor do atributo
(força, destreza, inteligência) a partir de Gemas.json, gerado do Data/Gems.lua do Path of Building
PoE2 ("Gem data (c) Grinding Gear Games").
"""
import hashlib
import json
import logging
import re
import threading
from urllib.request import Request, urlopen

from Configuracao import DATA_DIR, USER_AGENT, resource

STATIC_URL = "https://www.pathofexile.com/api/trade2/data/static"
CDN = "https://web.poecdn.com"
FOLDER = DATA_DIR / "Icones"
GEM_COLORS = {"str": "#c8503f", "dex": "#5aa64a", "int": "#4f86d9", "mix": "#b58cd6", "": "#c9c2b4"}
log = logging.getLogger("icones")


def plain(text):
    return " ".join(re.sub(r"[^\w\s']", " ", text.casefold()).split())


def currency_index(groups):
    """{nome simplificado: endereço da imagem} a partir do "result" da lista static do Trade."""
    index = {}
    for group in groups or []:
        for entry in group.get("entries", []) if isinstance(group, dict) else []:
            text, image = entry.get("text"), entry.get("image")
            if isinstance(text, str) and isinstance(image, str) and image:
                index.setdefault(plain(text), image if image.startswith("http") else CDN + image)
    return index


def find_currency(text, index):
    """A moeda citada no texto (o nome mais longo que aparece), ou None."""
    folded = f" {plain(text)} "
    found = [name for name in index if f" {name} " in folded]
    return max(found, key=len) if found else None


class CurrencyIcons:
    """Baixa a lista de moedas uma vez e cada ícone uma vez. Os métodos rodam no worker (sem Tk)."""

    def __init__(self, opener=urlopen, folder=FOLDER):
        self.opener = opener
        self.folder = folder
        self.index = None
        self.lock = threading.Lock()

    def load_index(self):
        with self.lock:
            if self.index is not None:
                return self.index
            cache = self.folder / "moedas.json"
            try:
                request = Request(STATIC_URL, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
                with self.opener(request, timeout=8) as response:
                    self.index = currency_index(json.loads(response.read(4_000_000))["result"])
                self.folder.mkdir(parents=True, exist_ok=True)
                cache.write_text(json.dumps(self.index), encoding="utf-8")
            except (OSError, ValueError, KeyError, TypeError):
                try:
                    self.index = json.loads(cache.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    log.info("Lista de moedas indisponível")
                    return {}
            return self.index

    def path_for(self, text):
        """Arquivo PNG do ícone da moeda citada no texto, ou None."""
        index = self.load_index()
        name = find_currency(text, index)
        if not name:
            return None
        url = index[name]
        path = self.folder / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".png")
        if path.is_file() and path.stat().st_size:
            return path
        try:
            request = Request(url, headers={"User-Agent": USER_AGENT})
            with self.opener(request, timeout=8) as response:
                data = response.read(2_000_000)
            if not data.startswith(b"\x89PNG"):
                return None
            self.folder.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(".tmp")
            temporary.write_bytes(data)
            temporary.replace(path)
            return path
        except OSError:
            log.info("Ícone indisponível: %s", name)
            return None


_GEMS = None


def gem_info(name):
    """(atributo, é suporte) da gema pelo nome; atributo "" quando não houver requisito/registro."""
    global _GEMS
    if _GEMS is None:
        try:
            _GEMS = {plain(key): value for key, value in
                     json.loads(resource("Gemas.json").read_text(encoding="utf-8")).items()}
        except (OSError, ValueError):
            _GEMS = {}
    key = plain(name or "")
    entry = _GEMS.get(key) or _GEMS.get(re.sub(r"\s+(?:i{1,3}|iv|support)$", "", key))
    if not entry:
        return "", False
    return entry.get("a", ""), bool(entry.get("s"))


def draw_gem(canvas, name, size=20, active=True):
    """Desenha a gema: losango para habilidade, círculo para suporte, na cor do atributo."""
    attribute, support = gem_info(name)
    color = GEM_COLORS.get(attribute, GEM_COLORS[""])
    pad = 2
    canvas.delete("all")
    if support:
        canvas.create_oval(pad + 2, pad + 2, size - pad - 2, size - pad - 2, fill=color, outline="#f2e6c8", width=1)
    else:
        half = size / 2
        canvas.create_polygon(half, pad, size - pad, half, half, size - pad, pad, half,
                              fill=color, outline="#f2e6c8" if active else color, width=1)
        canvas.create_line(pad + 3, half, half, pad + 3, fill="#ffffff", width=1)
    return attribute
