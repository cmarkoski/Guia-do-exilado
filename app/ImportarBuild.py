"""Read Path of Building 2 codes, build links and GGG Build Planner exports."""
import base64
import binascii
import json
import re
import time
import xml.etree.ElementTree as ET
import zlib
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from Configuracao import USER_AGENT

MAX_BYTES = 8 * 1024 * 1024
TIMEOUT = 12

# Links de build -> URL do código bruto. Tabela de src/Modules/BuildSiteTools.lua do
# Path of Building PoE2 (licença MIT). O identificador só aceita letras ASCII, números, - e _
# ({id} abaixo) e não pode ser uma palavra de caminho como "raw".
BUILD_SITES = (
    ("pobb.in", r"/(?:pob/)?({id})/?", "https://pobb.in/pob/{}"),
    ("poe.ninja", r"/poe2/pob/(?:raw/)?({id})/?", "https://poe.ninja/poe2/pob/raw/{}"),
    ("pastebin.com", r"/(?:raw/)?({id})/?", "https://pastebin.com/raw/{}"),
    ("maxroll.gg", r"/poe2/(?:api/)?pob/({id})/?", "https://maxroll.gg/poe2/api/pob/{}"),
    ("pob.codes", r"/b/({id})/?", "https://api.pob.codes/{}/raw"),
    ("api.pob.codes", r"/({id})/raw/?", "https://api.pob.codes/{}/raw"),
    ("poe2db.tw", r"/pob/({id})(?:/raw)?/?", "https://poe2db.tw/pob/{}/raw"),
)
BUILD_ID = r"[A-Za-z0-9_-]+"
RESERVED_IDS = {"raw", "u", "pob", "api", "b"}
BUILD_HOSTS = {urlsplit(template).hostname for _, _, template in BUILD_SITES}
SITE_NAMES = "pobb.in, poe.ninja (PoB), pastebin, maxroll, pob.codes ou poe2db"
_retry_until = {}

SUMMARY_STATS = {
    "Life": "life", "EnergyShield": "es", "Mana": "mana", "Spirit": "spirit",
    "FireResist": "fire", "ColdResist": "cold", "LightningResist": "lightning", "ChaosResist": "chaos",
    "Armour": "armour", "Evasion": "evasion", "Str": "str", "Dex": "dex", "Int": "int",
}
DPS_STATS = ("CombinedDPS", "TotalDPS", "FullDPS")

SLOT_NAMES = {
    "helmet": "Helmet", "bodyarmour": "Body Armour", "gloves": "Gloves",
    "boots": "Boots", "amulet": "Amulet", "belt": "Belt",
    "ring": "Ring", "weapon": "Weapon", "flask": "Flask", "charm": "Charm",
}


def decode_pob(text):
    if text.startswith("<"):
        return text.encode()
    if text.startswith(("https://", "http://")):
        raise ValueError(f"Link não reconhecido. Use um link de {SITE_NAMES}, o código PoB exportado "
                         "ou o arquivo .build.")
    try:
        code = "".join(text.split())
        compressed = base64.b64decode(code + "=" * (-len(code) % 4), altchars=b"-_", validate=True)
        for window in (zlib.MAX_WBITS, -zlib.MAX_WBITS):
            try:
                decoder = zlib.decompressobj(window)
                data = decoder.decompress(compressed, MAX_BYTES + 1)
                if len(data) <= MAX_BYTES and decoder.eof:
                    return data
            except zlib.error:
                continue
    except (ValueError, binascii.Error):
        pass
    raise ValueError("Código PoB2 inválido ou arquivo grande demais.")


def build_link(text):
    """URL do código bruto para um link de build conhecido; None se o texto não for link."""
    text = text.strip()
    if not re.match(r"(?:https?://)?(?:www\.)?[\w.-]+\.[a-z]{2,}/\S*$", text, re.IGNORECASE) or "\n" in text:
        return None
    if not text.lower().startswith(("http://", "https://")):
        text = "https://" + text
    parts = urlsplit(text)
    host = (parts.hostname or "").lower().removeprefix("www.")
    path = parts.path
    if host == "poe.ninja" and re.match(r"/poe2/builds?(?:/|$)", path):
        raise ValueError("Link de personagem do poe.ninja não é suportado. Na página do personagem, "
                         "clique em \"Copy PoB code\" e cole o código aqui.")
    for site, pattern, template in BUILD_SITES:
        if host == site and (match := re.fullmatch(pattern.replace("{id}", BUILD_ID), path)) \
                and match[1].casefold() not in RESERVED_IDS:
            return template.format(match[1])
    raise ValueError(f"Link não reconhecido. Use um link de {SITE_NAMES}, o código PoB exportado "
                     "ou o arquivo .build.")


def retry_seconds(value, default=60):
    try:
        return max(1, min(3600, int(float(value))))
    except (TypeError, ValueError):
        return default


def download_build(url, opener=urlopen, clock=time.monotonic):
    """Baixa o código de um link de build. Roda fora da thread da interface."""
    host = urlsplit(url).hostname or ""
    waiting = _retry_until.get(host, 0) - clock()
    if waiting > 0:
        raise ValueError(f"{host} pediu uma pausa nas consultas. Tente de novo em {int(waiting) + 1} s.")
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/plain, */*"})
    try:
        with opener(request, timeout=TIMEOUT) as response:
            final = urlsplit(response.geturl() or url)
            if final.scheme != "https" or (final.hostname or "").lower().removeprefix("www.") not in BUILD_HOSTS:
                raise ValueError("O link redirecionou para outro site. Abra-o no navegador e copie o código PoB.")
            data = response.read(MAX_BYTES + 1)
    except HTTPError as error:
        if error.code == 429:
            seconds = retry_seconds(error.headers.get("Retry-After") if error.headers else None)
            _retry_until[host] = clock() + seconds
            raise ValueError(f"{host} limitou as consultas (muitas seguidas). "
                             f"Tente de novo em {seconds} s.") from error
        if error.code in (403, 404, 410):
            raise ValueError("Build não encontrada nesse link. Confira se ele está completo "
                             "e se a build é pública.") from error
        raise ValueError(f"{host} respondeu com erro {error.code}. Tente mais tarde.") from error
    except (URLError, OSError) as error:
        raise ValueError("Não foi possível baixar a build. Confira a conexão.") from error
    if len(data) > MAX_BYTES:
        raise ValueError("A build do link é grande demais.")
    text = data.decode("utf-8-sig", errors="replace").strip()
    if not text:
        raise ValueError("O link não devolveu nenhum código de build.")
    if text.startswith("<") and "<PathOfBuilding2" not in text[:4096]:
        raise ValueError("O site devolveu uma página, não um código de build. Abra o link no navegador "
                         "e use Copy/Export.")
    return text


def build_summary(root):
    """Nível, classe e atributos calculados pelo PoB2 (<Build> e <PlayerStat>)."""
    build = root.find("Build")
    if build is None:
        return None
    summary = {}
    try:
        level = int(build.get("level", ""))
        if 0 < level <= 100:
            summary["level"] = level
    except ValueError:
        pass
    for key, attribute in (("class", "className"), ("ascendancy", "ascendClassName")):
        value = (build.get(attribute) or "").strip()
        if value and value.casefold() != "none":
            summary[key] = value
    stats = {}
    for entry in build.findall("PlayerStat"):
        try:
            value = float(entry.get("value", ""))
        except ValueError:
            continue
        if value != value or value in (float("inf"), float("-inf")):
            continue
        stat = entry.get("stat", "")
        if stat in SUMMARY_STATS:
            stats[SUMMARY_STATS[stat]] = value
        elif stat in DPS_STATS:
            stats.setdefault("dps_all", {})[stat] = value
    dps = stats.pop("dps_all", {})
    source = next((name for name in DPS_STATS if dps.get(name, 0) > 0), None)
    if source:
        stats["dps"] = dps[source]
        summary["dps_source"] = source
    if stats:
        summary["stats"] = stats
    return summary or None


def mod_signature(text):
    text = re.sub(r"\([^)]*\d[^)]*\)", "", text)
    text = re.sub(r"\d+(?:[.,]\d+)?", "", text)
    return " ".join(re.findall(r"[^\W\d_]+", text.casefold()))


def pob_piece(slot, text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) < 2 or not lines[0].lower().startswith("rarity:"):
        return None
    rarity = lines[0].split(":", 1)[1].strip().lower()
    name = lines[1]
    base = lines[2] if rarity in {"rare", "unique", "relic"} and len(lines) > 2 else ""
    affixes = []
    for index, line in enumerate(lines):
        marker = re.fullmatch(r"Implicits:\s*(\d+)", line, re.IGNORECASE)
        if marker:
            for affix in lines[index + 1 + int(marker[1]):]:
                if affix.startswith(("{variant:", "{disabled", "{custom", "{enchant")):
                    continue
                cleaned = re.sub(r"\{[^}]*\}", "", affix).strip()
                if re.search(r"\d", cleaned) and not re.match(r"^[\w ]+:", cleaned):
                    affixes.append(cleaned)
            break
    return {"slot": slot, "name": name, "base": base, "rarity": rarity,
            "detail": "\n".join(lines), "affixes": affixes if rarity != "unique" else []}


def pob_skills(root):
    container = root.find("Skills")
    if container is None:
        return []
    sets = container.findall("SkillSet") or [container]
    active = container.get("activeSkillSet")
    sets.sort(key=lambda entry: entry.get("id") != active)
    result = []
    for index, entry in enumerate(sets, 1):
        groups = []
        for group in entry.findall("Skill"):
            gems = []
            actives = []
            supports = []
            for gem in group.findall("Gem"):
                name = gem.get("nameSpec") or gem.get("name") or gem.get("skillId") or gem.get("gemId")
                if name:
                    details = []
                    if gem.get("level"):
                        details.append("nível " + gem.get("level"))
                    if gem.get("quality"):
                        details.append("qualidade " + gem.get("quality") + "%")
                    if gem.get("enabled") == "false":
                        details.append("desativada")
                    gems.append(name + (" · " + ", ".join(details) if details else ""))
                    gem_info = {"name": name, "level": gem.get("level"), "quality": gem.get("quality"),
                                "enabled": gem.get("enabled") != "false"}
                    ids = " ".join(gem.get(key, "") for key in ("gemId", "skillId")).casefold()
                    is_support = gem.get("isSupport")
                    if is_support == "true" or "supportgem" in ids or "supportskill" in ids:
                        supports.append(gem_info)
                    elif is_support == "false" or "skillgem" in ids or not actives and not supports:
                        actives.append(gem_info)
                    else:
                        supports.append(gem_info)
            if gems:
                heading = group.get("label") or group.get("slot") or "Grupo de gemas"
                if group.get("enabled") == "false":
                    heading += " · desativado"
                groups.append({"name": heading, "gems": gems, "active": actives, "supports": supports})
        if groups:
            result.append({"name": entry.get("title") or f"Conjunto {index}", "groups": groups})
    return result


def planner_skills(profile):
    def describe(entry):
        identifier = entry.get("id", "") if isinstance(entry, dict) else entry
        if not isinstance(identifier, str) or not identifier:
            return None
        identifier = identifier.rsplit("/", 1)[-1]
        name = re.sub(r"^(?:SkillGem|SupportGem)", "", identifier)
        name = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)
        return {"name": name or identifier, "interval": entry.get("level_interval") if isinstance(entry, dict) else None}

    groups = []
    for entry in profile.get("skills") or []:
        active = describe(entry)
        if not active:
            continue
        sources = (entry.get("support_skills") or []) if isinstance(entry, dict) else []
        supports = [value for source in sources if (value := describe(source))]
        groups.append({"name": active["name"], "gems": [gem["name"] for gem in supports],
                       "active": [active], "supports": supports})
    return [{"name": "Build Planner", "groups": groups}] if groups else []


def parse_pob(text, name):
    data = decode_pob(text)
    if re.search(rb"<!\s*(?:DOCTYPE|ENTITY)\b", data, re.IGNORECASE):
        raise ValueError("O XML contém declarações incompatíveis com uma exportação PoB2.")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as error:
        raise ValueError("O conteúdo não é um XML válido do Path of Building 2.") from error
    if root.tag != "PathOfBuilding2":
        raise ValueError("Requer uma exportação do Path of Building para PoE2.")
    skills = pob_skills(root)
    summary = build_summary(root)
    extra = {"summary": summary} if summary else {}
    container = root.find("Items")
    if container is None:
        return {name: {"slots": {}, "pieces": [], "skills": skills, **extra}} if skills or summary else {}
    items = {item.get("id"): item.text or "" for item in container.findall("Item")}
    sets = container.findall("ItemSet") or [container]
    active = container.get("activeItemSet")
    sets.sort(key=lambda entry: entry.get("id") != active)
    result = {}
    for number, entry in enumerate(sets, 1):
        title = entry.get("title") or f"Conjunto {number}"
        pieces = []
        for slot in entry.findall("Slot"):
            item = pob_piece(slot.get("name", "Slot"), items.get(slot.get("itemId"), ""))
            if item:
                pieces.append(item)
        if pieces:
            key = name if len(sets) == 1 else f"{name} · {title} ({number})"
            profile = {"slots": {}, "pieces": pieces, "skills": skills,
                       "guide": ["Equipamentos importados do PoB2."]}
            if summary and number == 1:
                # O PoB2 só calcula os atributos do conjunto ativo na exportação (o primeiro após ordenar).
                profile["summary"] = dict(summary, from_stage=title) if len(sets) > 1 else summary
            if entry.get("title"):
                profile["stage"] = entry.get("title")
            result[key] = profile
    return result or ({name: {"slots": {}, "pieces": [], "skills": skills, **extra}} if skills or summary else {})


def parse_planner(text, name):
    profile = json.loads(text)
    if not isinstance(profile, dict) or not any(isinstance(profile.get(key), list) for key in ("inventory_slots", "skills")):
        raise ValueError("O arquivo não contém slots de equipamento no formato .build da GGG.")
    pieces = []
    for slot in profile.get("inventory_slots") or []:
        if not isinstance(slot, dict) or not isinstance(slot.get("inventory_id"), str):
            continue
        hint = slot.get("additional_text") or ""
        hint = re.sub(r"</?\w+>\{|\}", "", hint) if isinstance(hint, str) else ""
        unique = slot.get("unique_name") or ""
        if not isinstance(unique, str) or not (hint or unique):
            continue
        inventory_id = slot["inventory_id"]
        base_slot = re.sub(r"\d+$", "", inventory_id).lower()
        pieces.append({"slot": SLOT_NAMES.get(base_slot, inventory_id), "name": unique or inventory_id,
                       "base": "", "rarity": "unique" if unique else "", "detail": hint,
                       "affixes": [], "levels": slot.get("level_interval")})
    skills = planner_skills(profile)
    if not pieces and not skills:
        return {}
    return {name: {"slots": {}, "pieces": pieces, "skills": skills, "guide": ["Referências de equipamento do Build Planner."]}}


def import_build(text, name):
    if len(text.encode()) > MAX_BYTES:
        raise ValueError("Arquivo grande demais.")
    text = text.lstrip("\ufeff").strip()
    result = parse_planner(text, name) if text.startswith("{") else parse_pob(text, name)
    if not result:
        raise ValueError("A exportação não contém equipamentos nem habilidades de referência.")
    return result
