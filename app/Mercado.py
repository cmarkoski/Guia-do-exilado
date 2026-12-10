"""Public poe.ninja economy snapshots."""
import json
import re
import unicodedata
from statistics import median
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen

from Configuracao import USER_AGENT
from ImportarBuild import retry_seconds

BASE = "https://poe.ninja/poe2/api/economy/"
UNIQUE_TYPES = (
    "UniqueWeapons", "UniqueArmours", "UniqueAccessories", "UniqueFlasks",
    "UniqueCharms", "UniqueJewels", "UniqueSanctumRelics", "UniqueTablets",
)
CRAFT_ORBS = {
    "normal": "Orb of Transmutation", "magic": "Orb of Augmentation",
    "magico": "Orb of Augmentation", "rare": "Exalted Orb", "raro": "Exalted Orb",
}


def stashsage_price(raw, league, api_key):
    body = json.dumps({"item_text": raw, "league": league, "source": "craft-guiado"}).encode()
    request = Request("https://stashsage-serve.fly.dev/predict", data=body, headers={
        "Content-Type": "application/json", "Accept": "application/json",
        "User-Agent": USER_AGENT, "X-API-Key": api_key,
    })
    try:
        with urlopen(request, timeout=12) as response:
            data = json.loads(response.read(1_500_000))
    except HTTPError as error:
        if error.code == 401:
            return False, "Chave StashSage inválida ou revogada."
        if error.code == 429:
            return True, "Limite de consultas do StashSage atingido. Tente novamente em instantes."
        if error.code == 400:
            return True, "O StashSage não reconheceu o item ou ainda não oferece esta liga."
        if error.code == 404:
            return True, "O StashSage ainda não tem modelo para esta categoria."
        return True, "StashSage indisponível no momento."
    model = data.get("xgb", {}).get("predictions", {}).get("xgb")
    comparable = data.get("knn", {})
    midpoint = comparable.get("summary", {}).get("median")
    lines = ["StashSage · " + (data.get("league", {}).get("label") or league)]
    if isinstance(model, (float, int)) and 0 < model < float("inf"):
        lines.append(f"Estimativa do modelo: {model:.3g} Exalted Orbs")
    if isinstance(midpoint, (float, int)) and 0 < midpoint < float("inf"):
        lines.append(f"Mediana da amostra: {midpoint:.3g} Exalted Orbs")
    release = data.get("release", {})
    if stamp := release.get("training_data_as_of") or release.get("build_date"):
        lines.append(f"Referência dos dados: {stamp[:10]}")
    neighbors = comparable.get("neighbors", [])
    if neighbors:
        lines.extend(["", "Itens comparáveis da amostra"])
        for item in neighbors[:8]:
            currency = item.get("price_display") or item.get("price_simple") or "preço indisponível"
            lines.append(f"• {item.get('item_name') or 'Item'} · {currency}")
            lines.extend("    " + stat["display"] for stat in item.get("mods", [])[:6] if stat.get("display"))
    else:
        lines.append("Nenhum comparável retornado pelo modelo.")
    return True, "\n".join(lines)


class Market:
    CACHE_SECONDS = 600
    FAILURE_SECONDS = 60

    def __init__(self, opener=urlopen, clock=time.monotonic):
        self.cache = {}
        self.retry_until = {}
        self.lock = threading.Lock()  # o worker tem 3 threads
        self.opener = opener
        self.clock = clock

    def get(self, path, **params):
        url = BASE + path + ("?" + urlencode(params) if params else "")
        host = urlsplit(url).hostname
        with self.lock:
            now = self.clock()
            waiting = self.retry_until.get(host, 0) - now
            if waiting > 0:
                raise ValueError(f"O poe.ninja pediu uma pausa nas consultas. Tente em {int(waiting) + 1} s.")
            cached = self.cache.get(url)
            if cached:
                stamp, data, failure = cached
                if failure is None and now - stamp < self.CACHE_SECONDS:
                    return data
                if failure is not None and now - stamp < self.FAILURE_SECONDS:
                    raise ValueError(failure)
        request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        try:
            with self.opener(request, timeout=6) as response:
                data = json.load(response)
        except HTTPError as error:
            if error.code == 429:
                seconds = retry_seconds(error.headers.get("Retry-After") if error.headers else None)
                with self.lock:
                    self.retry_until[host] = self.clock() + seconds
                raise ValueError(f"O poe.ninja pediu uma pausa nas consultas. Tente em {seconds} s.") from error
            failure = f"poe.ninja respondeu com erro {error.code}. Tente mais tarde."
        except (URLError, OSError, ValueError):
            failure = "poe.ninja indisponível. Confira a conexão e a liga."
        else:
            with self.lock:
                self.cache[url] = self.clock(), data, None
            return data
        with self.lock:
            self.cache[url] = self.clock(), None, failure
        raise ValueError(failure)

    def league_names(self):
        data = self.get("leagues")
        if not isinstance(data, list):
            return []
        return list(dict.fromkeys(
            entry["name"].strip() for entry in data
            if isinstance(entry, dict) and isinstance(entry.get("name"), str) and entry["name"].strip()
        ))

    def craft_cost(self, league_name, suggestion):
        names = re.findall(r"Omen of (?:Sinistral Necromancy|Dextral Necromancy|Light)|Preserved (?:Jawbone|Rib|Collarbone|Cranium)|Orb of Annulment", suggestion)
        if not names:
            return None
        leagues = self.get("leagues")
        league = next((entry for entry in leagues if not league_name or league_name.casefold() in
                       {entry["id"].casefold(), entry["name"].casefold()}), None)
        if not league:
            return "Liga não encontrada no poe.ninja."
        prices = []
        for name in dict.fromkeys(names):
            group = "Ritual" if name.startswith("Omen") else "Abyss" if name.startswith("Preserved") else "Currency"
            exchange = self.get("exchange/current/overview", league=league["id"], type=group)
            core = exchange["core"]
            by_id = {entry["id"]: entry.get("name", entry["id"]) for entry in core.get("items", [])}
            value = next((row.get("primaryValue") for row in exchange["lines"]
                          if by_id.get(row["id"], row["id"]).casefold() == name.casefold()), None)
            prices.append((name, value, core["primary"]))
        coins = {unit for _, price, unit in prices if price is not None}
        head = f"poe.ninja · {league['name']} · custo indicativo"
        if len(coins) == 1 and all(price is not None for _, price, _ in prices):
            head += f" · total ~{sum(price for _, price, _ in prices):.3g} {next(iter(coins))}"
        return head + "\n" + "\n".join(
            f"{name}: ~{price:.3g} {unit}" if price is not None else f"{name}: sem cotação"
            for name, price, unit in prices
        )

    def quote(self, raw, item, league_name, suggestion):
        _, rarity, blocked, _ = item
        if rarity in {"unique", "unico"}:
            subject = unique_name(raw)
            if not subject:
                return "Mercado: nome do único ausente na cópia."
        else:
            combination = self.craft_cost(league_name, suggestion)
            if combination is not None:
                return combination
            subject = next((orb for orb in (*CRAFT_ORBS.values(), "Regal Orb")
                            if orb in suggestion), None)
            if not subject:
                return "Mercado: preço do raro depende dos afixos e requer anúncios comparáveis."
        leagues = self.get("leagues")
        league = next((entry for entry in leagues if league_name.casefold() in
                       {entry["id"].casefold(), entry["name"].casefold()}), None) if league_name else next(iter(leagues), None)
        if not league:
            return "Mercado: liga não encontrada no poe.ninja."
        league_id = league["id"]
        exchange = self.get("exchange/current/overview", league=league_id, type="Currency")
        core = exchange["core"]
        currency = core["primary"]
        currency = next((entry.get("name", currency) for entry in core.get("items", [])
                         if entry.get("id") == currency), currency)
        if rarity in {"unique", "unico"}:
            prices = []
            for category in unique_categories(item[0]):
                overview = self.get("stash/current/item/overview", league=league_id, type=category)
                prices = [row["primaryValue"] for row in overview["lines"]
                          if row["name"].casefold() == subject.casefold()
                          and bool(row.get("corrupted")) == blocked
                          and row.get("primaryValue", 0) > 0]
                if prices:
                    break
        else:
            ids = {row["id"] for row in core.get("items", []) if row.get("name", "").casefold() == subject.casefold()}
            prices = [row["primaryValue"] for row in exchange["lines"]
                      if row["id"] in ids and row.get("primaryValue", 0) > 0]
        if not prices:
            return f"Mercado: sem referência para {subject} em {league['name']}."
        value = f"{min(prices):.3g}"
        if max(prices) != min(prices):
            value += f"–{max(prices):.3g}"
        return f"poe.ninja · {league['name']}\n{subject}: ~{value} {currency}"

    def find_league(self, league_name):
        leagues = self.get("leagues")
        return next((entry for entry in leagues if not league_name or league_name.casefold() in
                     {entry["id"].casefold(), entry["name"].casefold()}), None)

    def unique_prices(self, pieces, league_name):
        """Preço de referência dos únicos de uma build: {nome: (valor ou None, moeda)}.

        Roda na thread do worker; as tabelas do poe.ninja ficam no cache de self.get.
        """
        league = self.find_league(league_name)
        if not league:
            raise ValueError("Liga não encontrada no poe.ninja.")
        exchange = self.get("exchange/current/overview", league=league["id"], type="Currency")
        core = exchange["core"]
        currency = next((entry.get("name", core["primary"]) for entry in core.get("items", [])
                         if entry.get("id") == core["primary"]), core["primary"])
        result = {}
        for piece in pieces:
            name = piece.get("name", "")
            if piece.get("rarity") != "unique" or not name or name in result:
                continue
            value = None
            for category in price_categories(piece.get("slot", "")):
                overview = self.get("stash/current/item/overview", league=league["id"], type=category)
                prices = [row["primaryValue"] for row in overview["lines"]
                          if row.get("name", "").casefold() == name.casefold()
                          and not row.get("corrupted") and row.get("primaryValue", 0) > 0]
                if prices:
                    value = min(prices)
                    break
            result[name] = (value, currency)
        return result

    def check_price(self, raw, item, league_name):
        category, rarity, _, _ = item
        if rarity in {"unique", "unico"}:
            return self.quote(raw, item, league_name, "")
        if rarity not in {"currency", "moeda"}:
            return "Compare anúncios da mesma base e com afixos próximos no Trade."
        subject = unique_name(raw)
        if not subject:
            return "Confira o nome da moeda na cópia do jogo."
        leagues = self.get("leagues")
        league = next((entry for entry in leagues if not league_name or league_name.casefold() in
                       {entry["id"].casefold(), entry["name"].casefold()}), None)
        if not league:
            return "Liga não encontrada no poe.ninja."
        group = category.casefold()
        types = ("Essences", "Ritual", "Runes", "SoulCores")
        hints = ("essence", "omen", "rune", "soul core")
        preferred = next((kind for kind, word in zip(types, hints)
                          if word in (subject.casefold() + " " + group)), "Currency")
        exchange = self.get("exchange/current/overview", league=league["id"], type=preferred)
        core = exchange["core"]
        names = {row["id"]: row.get("name", row["id"]) for row in core.get("items", [])}
        found = next((row for row in exchange["lines"] if
                      names.get(row["id"], row["id"]).casefold() == subject.casefold()), None)
        if not found or not found.get("primaryValue"):
            return f"Sem cotação para {subject} em {league['name']}."
        currency = names.get(core["primary"], core["primary"])
        return f"poe.ninja · {league['name']}\n{subject}: ~{found['primaryValue']:.3g} {currency} por unidade"


# Exact, single-value explicit stats. Unknown or hybrid lines stay visible for manual filtering.
TRADE_STATS = {
    "to maximum life": "3299347043",
    "to maximum mana": "1050105434",
    "to fire resistance": "3372524247",
    "to cold resistance": "4220027924",
    "to lightning resistance": "1671376347",
    "to all elemental resistances": "2901986750",
    "to strength": "4080418644",
    "to dexterity": "3261801346",
    "to intelligence": "328541901",
    "increased cast speed": "2891184298",
    "increased movement speed": "2250533757",
    "de vida maxima": "3299347043",
    "para vida maxima": "3299347043",
    "de mana maxima": "1050105434",
    "para mana maxima": "1050105434",
    "de resistencia a fogo": "3372524247",
    "de resistencia a gelo": "4220027924",
    "de resistencia a raio": "1671376347",
    "de resistencia a raios": "1671376347",
    "de forca": "4080418644",
    "de destreza": "3261801346",
    "de inteligencia": "328541901",
    "de aumento na velocidade de movimento": "2250533757",
    "de aumento da velocidade de movimento": "2250533757",
    "de velocidade de movimento aumentada": "2250533757",

}


def read_trade_catalog():
    base = "https://www.pathofexile.com/api/trade2/data/"
    catalog = {}
    for endpoint in ("stats", "filters"):
        try:
            request = Request(base + endpoint, headers={"User-Agent": USER_AGENT,
                                                         "Accept": "application/json"})
            with urlopen(request, timeout=5) as response:
                groups = json.loads(response.read(8_000_000))["result"]
            catalog[endpoint] = groups
        except (OSError, ValueError, KeyError, TypeError):
            catalog[endpoint] = []
    return catalog


def trade_template(text):
    return " ".join(text.casefold().split())


def explicit_catalog(catalog):
    result = {}
    for group in catalog.get("stats", []):
        for entry in group.get("entries", []):
            identifier = entry.get("id", "")
            label = entry.get("text", "")
            if re.fullmatch(r"explicit\.stat_\d+", identifier) and label.count("#") == 1:
                result.setdefault(trade_template(label), set()).add(identifier)
    return {label: next(iter(ids)) for label, ids in result.items() if len(ids) == 1}


def weapon_filters(raw, catalog=None):
    properties = {}
    for line in raw.splitlines():
        if line.lstrip().startswith("{"):
            break
        key, sep, value = line.partition(":")
        if sep:
            properties[key.strip().casefold()] = value.strip()
    def get(*labels):
        return next((properties[label] for label in labels if label in properties), "")
    def numbers(value):
        return [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", value)]
    aps = numbers(get("attacks per second", "ataques por segundo"))
    crit = numbers(get("critical hit chance", "chance de acerto crítico", "critical strike chance"))
    physical = numbers(get("physical damage", "dano físico"))
    elemental = numbers(get("elemental damage", "dano elemental"))
    chaos = numbers(get("chaos damage", "dano de caos"))
    groups = {entry.get("id"): group.get("id")
              for group in (catalog or {}).get("filters", [])
              if group.get("id") in {"equipment_filters", "weapon_filters"}
              for entry in group.get("filters", [])}
    metrics = []
    if aps and aps[0] > 0:
        average = lambda values: sum(values) / 2 if values and len(values) % 2 == 0 else 0
        edps = average(elemental) * aps[0]
        pdps = average(physical) * aps[0]
        total = pdps + edps + average(chaos) * aps[0]
        metrics.extend((("dps", "DPS total", total), ("edps", "DPS elemental", edps),
                        ("pdps", "DPS físico", pdps), ("aps", "Ataques por segundo", aps[0])))
    if crit:
        metrics.append(("crit", "Chance de crítico da arma", crit[0]))
    return [(f"property:{groups.get(key, 'weapon_filters')}:{key}", f"{label}: {value:.4g}", round(value, 3))
            for key, label, value in metrics if value > 0]


# Em armas, armaduras e escudos, afixos como "+# to Evasion Rating" e "+# to maximum Energy Shield"
# são locais: no Trade têm outro id, com " (Local)" no texto. Usar o id global não acha nada.
LOCAL_CLASSES = re.compile(
    r"helmet|body armour|armour|glove|boot|shield|buckler|focus|weapon|bow|crossbow|sword|axe|mace|"
    r"staff|quarterstaff|wand|sceptre|spear|flail|claw|dagger|talisman|elmo|capacete|armadura|luva|bota|"
    r"escudo|foco|arma|arco|besta|espada|machado|ma[cç]a|cajado|varinha|cetro|lan[cç]a|mangual|garra|adaga",
    re.IGNORECASE)


def is_local_class(category):
    return bool(category and LOCAL_CLASSES.search(category) and not re.search(r"quiver|aljava", category, re.I))


def supported_filters(item, catalog=None, local=None):
    templates = explicit_catalog(catalog or {})
    if local is None:
        local = is_local_class(item[0])
    result = {}
    for side, mod in item[3]:
        if any(flag in side for flag in ("Abissal", "Fraturado", "Craftado")):
            continue
        for line in mod.split(" / "):
            line = re.sub(r"\([^)]*\d[^)]*\)", "", line)
            match = re.fullmatch(r"\+?(\d+(?:[.,]\d+)?)%?\s+(.+)", line.strip())
            if not match:
                continue
            name = unicodedata.normalize("NFKD", match[2].casefold())
            name = " ".join("".join(c for c in name if not unicodedata.combining(c)).split())
            template = line[:match.start(1)] + "#" + line[match.end(1):]
            key = (local and templates.get(trade_template(template + " (Local)"))) or templates.get(trade_template(template))
            if not key and (fallback := TRADE_STATS.get(name)):
                key = "explicit.stat_" + fallback
            if key:
                value = float(match[1].replace(",", "."))
                result[key] = (key, line, value)
    return list(result.values())


def listing_summary(value):
    if not value.strip():
        raise ValueError("Informe pelo menos um preço na mesma moeda.")
    prices = [float(x.replace(",", ".")) for x in re.split(r"[;\s]+", value.strip()) if x]
    if any(not 0 < x < float("inf") for x in prices):
        raise ValueError("Use preços positivos e finitos.")
    return f"{len(prices)} anúncio(s) · mínimo {min(prices):g} · mediana {median(prices):g} · máximo {max(prices):g}"


def trade_bounds(minimum, maximum):
    bounds = {}
    for name, entry in (("min", minimum), ("max", maximum)):
        if entry.strip():
            value = float(entry.strip().replace(",", "."))
            if not 0 <= value < float("inf"):
                raise ValueError("Use valores positivos ou zero.")
            bounds[name] = value
    if "min" in bounds and "max" in bounds and bounds["min"] > bounds["max"]:
        raise ValueError("O mínimo não pode passar do máximo.")
    return bounds


def trade_link(raw, item, league_name, filters=(), same_base=True, minimum_matches=None):
    origin = "https://www.pathofexile.com/trade2/search/poe2"
    if not league_name:
        return origin
    title, base = item_names(raw, item[1])
    query = {"status": {"option": "online"}}
    if item[1] in {"unique", "unico"} and title:
        query["name"] = title
    if base and same_base:
        query["type"] = base
    stats = []
    for identifier, bounds in filters:
        value = bounds if isinstance(bounds, dict) else {"min": bounds}
        if identifier.startswith("property:"):
            _, group, key = identifier.split(":", 2)
            block = query.setdefault("filters", {}).setdefault(group, {"filters": {}})
            block["filters"][key] = value
        else:
            stat_id = identifier if identifier.startswith("explicit.") else "explicit.stat_" + identifier
            stats.append({"id": stat_id, "disabled": False, "value": value})
    if stats and minimum_matches:
        query["stats"] = [{"type": "count", "value": {"min": minimum_matches}, "filters": stats}]
    elif stats:
        query["stats"] = [{"type": "and", "filters": stats}]
    path = origin + "/" + quote(league_name, safe="")
    if len(query) > 1:
        path += "?" + urlencode({"q": json.dumps({"query": query, "sort": {"price": "asc"}}, ensure_ascii=False)})
    return path


DEFAULT_MARGIN = 10  # % abaixo do roll da build que ainda aceitamos (45 de fogo, 10% → a partir de 40)
MAX_PIECE_FILTERS = 6


def margin_minimum(value, margin):
    """Mínimo aceito para um roll: margem 10 em 45 → 40 (arredonda para baixo)."""
    margin = min(max(float(margin), 0), 90)
    if value < 2:
        return value
    return int(value * (1 - margin / 100))


def piece_filters(lines, catalog=None, slot="", margin=DEFAULT_MARGIN):
    """Filtros do Trade para os afixos de uma peça rara da build (mínimo = roll menos a margem)."""
    item = (slot, "rare", False, [("Afixo", line) for line in lines])
    return [(key, {"min": margin_minimum(value, margin)})
            for key, _label, value in supported_filters(item, catalog)[:MAX_PIECE_FILTERS]]


def piece_trade_link(piece, league_name, lines=(), catalog=None, margin=DEFAULT_MARGIN):
    """Trade2 para uma peça da build.

    Únicos: nome + base. Raros e mágicos: a base mais os afixos da peça, com mínimo um pouco
    abaixo do roll da build, para achar itens parecidos.
    """
    rarity = piece.get("rarity") or ""
    name, base = piece.get("name", ""), piece.get("base", "")
    filters = ()
    if rarity == "unique":
        raw = f"Rarity: Unique\n{name}\n{base or '--'}"
    elif base:
        raw, rarity = f"Rarity: Rare\n{name}\n{base}", "rare"
        filters = piece_filters(lines, catalog, piece.get("slot", ""), margin)
    else:
        raw = ""
    # Com muitos afixos, exigir todos quase nunca acha nada: pede todos menos um.
    matches = len(filters) - 1 if len(filters) >= 4 else None
    return trade_link(raw, ("", rarity, False, ()), league_name, filters, minimum_matches=matches)


def item_names(raw, rarity):
    lines = raw.splitlines()
    for i, line in enumerate(lines[:-1]):
        if line.strip().lower().startswith(("rarity:", "raridade:")):
            name = lines[i + 1].strip()
            if rarity in {"rare", "raro", "unique", "unico"} and len(lines) > i + 2:
                base = lines[i + 2].strip()
                return name, base if base.strip("-") else ""
            return name, name if rarity == "normal" else ""
    return "", ""


def unique_name(raw):
    lines = raw.splitlines()
    for index, line in enumerate(lines[:-1]):
        if line.lower().startswith(("rarity:", "raridade:")):
            name = lines[index + 1].strip()
            return name if name.strip("-") else ""
    return ""


def price_categories(slot):
    """Tabelas do poe.ninja para o preço de uma peça da build: só a do slot.

    A segunda arma pode ser arma, escudo/foco (UniqueArmours) ou aljava (UniqueAccessories).
    """
    preferred = unique_categories(slot)[0]
    if re.search(r"weapon\s*2|off\s*-?hand", slot, re.IGNORECASE):
        return tuple(dict.fromkeys((preferred, "UniqueWeapons", "UniqueArmours", "UniqueAccessories")))
    return (preferred,)


def unique_categories(category):
    category = category.casefold()
    groups = {
        "UniqueArmours": ("boot", "glove", "helmet", "armour", "shield", "bota", "luva", "elmo", "escudo"),
        "UniqueAccessories": ("amulet", "ring", "belt", "quiver", "anel", "cinto", "aljava"),
        "UniqueFlasks": ("flask", "frasco"),
        "UniqueCharms": ("charm", "talism"),
        "UniqueJewels": ("jewel", "joia"),
        "UniqueSanctumRelics": ("relic", "relíquia"),
        "UniqueTablets": ("tablet", "tábua"),
    }
    preferred = next((kind for kind, names in groups.items() if any(word in category for word in names)),
                     "UniqueWeapons")
    return (preferred, *(kind for kind in UNIQUE_TYPES if kind != preferred))
