"""Read local Path of Building 2 and GGG Build Planner exports."""
import base64
import binascii
import json
import re
import xml.etree.ElementTree as ET
import zlib

MAX_BYTES = 8 * 1024 * 1024

SLOT_NAMES = {
    "helmet": "Helmet", "bodyarmour": "Body Armour", "gloves": "Gloves",
    "boots": "Boots", "amulet": "Amulet", "belt": "Belt",
    "ring": "Ring", "weapon": "Weapon", "flask": "Flask", "charm": "Charm",
}


def decode_pob(text):
    if text.startswith("<"):
        return text.encode()
    if text.startswith(("https://", "http://")):
        raise ValueError("Use o código PoB exportado ou baixe o arquivo .build em vez do URL.")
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
    container = root.find("Items")
    if container is None:
        return {name: {"slots": {}, "pieces": [], "skills": skills}} if skills else {}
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
            result[key] = {"slots": {}, "pieces": pieces, "skills": skills, "guide": ["Equipamentos importados do PoB2."]}
    return result or ({name: {"slots": {}, "pieces": [], "skills": skills}} if skills else {})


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
