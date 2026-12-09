"""'Isso é upgrade?': soma stats comuns do item copiado e da peça da build.

Só valores planos fáceis de somar (vida, ES, mana, resistências, atributos, armadura e
evasão vindas de afixos). Não calcula DPS nem multiplicadores percentuais.
"""
import re
import unicodedata

from ImportarBuild import mod_signature

LABELS = (
    ("life", "Vida", ""), ("es", "Escudo de energia", ""), ("mana", "Mana", ""),
    ("fire", "Res. fogo", "%"), ("cold", "Res. gelo", "%"), ("lightning", "Res. raio", "%"),
    ("chaos", "Res. caos", "%"), ("str", "Força", ""), ("dex", "Destreza", ""),
    ("int", "Inteligência", ""), ("armour", "Armadura (afixos)", ""), ("evasion", "Evasão (afixos)", ""),
)
ELEMENTS = {"fire": "fire", "cold": "cold", "lightning": "lightning",
            "fogo": "fire", "gelo": "cold", "raio": "lightning", "raios": "lightning"}
ATTRIBUTES = {"strength": "str", "dexterity": "dex", "intelligence": "int",
              "forca": "str", "destreza": "dex", "inteligencia": "int"}
NUM = r"([+-]?\d+(?:\.\d+)?)"
# Padrões em português ("de vida maxima", "resistencia a fogo"...): não validado com cliente PT-BR.
PATTERNS = (
    (NUM + r" to maximum life", ("life",)),
    (NUM + r" de vida maxima", ("life",)),  # não validado com cliente PT-BR
    (NUM + r" to maximum energy shield", ("es",)),
    (NUM + r" de escudo de energia maximo", ("es",)),  # não validado com cliente PT-BR
    (NUM + r" to maximum mana", ("mana",)),
    (NUM + r" de mana maxima", ("mana",)),  # não validado com cliente PT-BR
    (NUM + r"% to all elemental resistances", ("fire", "cold", "lightning")),
    (NUM + r"% de resistencia a todos os elementos", ("fire", "cold", "lightning")),  # não validado com cliente PT-BR
    (NUM + r"% to chaos resistance", ("chaos",)),
    (NUM + r"% de resistencia ao? caos", ("chaos",)),  # não validado com cliente PT-BR
    (NUM + r" to all attributes", ("str", "dex", "int")),
    (NUM + r" a todos os atributos", ("str", "dex", "int")),  # não validado com cliente PT-BR
    (NUM + r" to armour and evasion rating", ("armour", "evasion")),
    (NUM + r" to armour", ("armour",)),
    (NUM + r" de armadura", ("armour",)),  # não validado com cliente PT-BR
    (NUM + r" to evasion rating", ("evasion",)),
    (NUM + r" de evasao", ("evasion",)),  # não validado com cliente PT-BR
)


def plain(text):
    text = unicodedata.normalize("NFKD", text.casefold().replace("−", "-"))
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub(r"\([^)]*\)", "", text)       # faixas de roll e marcas como (rune), (implicit)
    text = re.sub(r"\{[^}]*\}", "", text)       # etiquetas do PoB2 ({crafted}, {tags:...})
    return " ".join(text.replace(",", ".").split())


def line_stats(line):
    """{stat: valor} de uma linha de afixo; vazio se a linha não for reconhecida."""
    text = plain(line)
    for pattern, keys in PATTERNS:
        if match := re.fullmatch(pattern, text):
            value = float(match[1])
            return {key: value for key in keys}
    # A segunda forma de cada par é em português: não validado com cliente PT-BR.
    match = re.fullmatch(NUM + r"% to (fire|cold|lightning)(?: and (fire|cold|lightning))? resistances?", text) or \
        re.fullmatch(NUM + r"% de resistencia a (fogo|gelo|raios?)(?: e (?:a )?(fogo|gelo|raios?))?", text)
    if match:
        return {ELEMENTS[name]: float(match[1]) for name in match.groups()[1:] if name}
    match = re.fullmatch(NUM + r" to (strength|dexterity|intelligence)(?: and (strength|dexterity|intelligence))?", text) or \
        re.fullmatch(NUM + r" de (forca|destreza|inteligencia)(?: e (forca|destreza|inteligencia))?", text)
    if match:
        return {ATTRIBUTES[name]: float(match[1]) for name in match.groups()[1:] if name}
    return {}


def total_stats(lines):
    totals = {}
    for line in lines:
        for key, value in line_stats(line).items():
            totals[key] = totals.get(key, 0) + value
    return totals


def item_lines(raw):
    """Linhas do item copiado no jogo, sem cabeçalhos avançados e separadores."""
    return [line.strip() for line in raw.splitlines()
            if line.strip() and not line.strip().startswith("{") and not re.fullmatch(r"-{4,}", line.strip())]


RANGE = re.compile(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)")


def resolve_ranges(line):
    """Troca as faixas do PoB2 "+(10-20)" pelo valor do roll: a + (b - a) * {range:r} (padrão 0,5)."""
    found = re.search(r"\{range:\s*([\d.]+)\}", line)
    try:
        ratio = min(1.0, max(0.0, float(found[1]))) if found else 0.5
    except ValueError:
        ratio = 0.5

    def value(match):
        low, high = float(match[1]), float(match[2])
        result = low + (high - low) * ratio
        if low.is_integer() and high.is_integer():
            result = int(result + 0.5) if result >= 0 else -int(-result + 0.5)
        return f"{result:g}"

    return RANGE.sub(value, line).replace("+-", "-")  # "+(-10-10)" com roll negativo


def piece_lines(piece):
    """Implícitos e afixos da peça da build (texto do PoB2), já com o roll das faixas.

    Linhas {variant:...} só entram se incluírem a "Selected Variant" (ou "Alt Variant") da peça.
    """
    lines = [line.strip() for line in (piece.get("detail") or "").splitlines() if line.strip()]
    start = next((index + 1 for index, line in enumerate(lines)
                  if re.fullmatch(r"Implicits:\s*\d+", line, re.IGNORECASE)), None)
    if start is None:
        return [resolve_ranges(line) for line in piece.get("affixes") or []]
    selected = {match[1] for line in lines[:start]
                if (match := re.fullmatch(r"Selected (?:Alt )?Variant[\w ]*:\s*(\d+)", line, re.IGNORECASE))}
    result = []
    for line in lines[start:]:
        if line.startswith(("{disabled", "{custom")):
            continue
        variant = re.search(r"\{variant:([\d,\s]+)\}", line)  # o PoB2 pode pôr {tags:...} antes
        if variant and selected.isdisjoint(part.strip() for part in variant[1].split(",")):
            continue
        result.append(resolve_ranges(line))
    return result


SLOT_KINDS = (
    ("body armour", ("body armour", "armadura corporal", "armaduras corporais", "peitora")),
    ("helmet", ("helmet", "elmo", "capacete")),
    ("gloves", ("glove", "luva")),
    ("boots", ("boot", "bota")),
    ("amulet", ("amulet", "amuleto")),
    ("ring", ("ring", "anel", "aneis")),
    ("belt", ("belt", "cinto")),
    ("flask", ("flask", "frasco")),
    ("charm", ("charm", r"talismas?\b")),
    ("jewel", ("jewel", "joia")),
)  # "Talismans" em inglês é arma, não charm


def slot_kind(text):
    text = plain(text)
    return next((kind for kind, words in SLOT_KINDS
                 if any(re.search(r"\b" + word, text) for word in words)), None)


def same_slot(category, slot):
    """A classe do item copiado combina com o slot da peça? Armas, escudos e aljavas não são separados."""
    if not category or not slot:
        return True
    return slot_kind(category) == slot_kind(slot)


def comparable(piece):
    detail = piece.get("detail") or ""
    return bool(piece.get("affixes")) or bool(re.search(r"^\s*Implicits:\s*\d+", detail, re.I | re.M))


def describe(key, value):
    label, unit = next((label, unit) for stat, label, unit in LABELS if stat == key)
    sign = "+" if value > 0 else "−"
    return f"{label} {sign}{abs(value):g}{unit}"


def upgrade_report(raw, piece):
    """Compara o item copiado com a peça da build.

    Devolve {"gains": [...], "losses": [...], "missing": [...], "slot_ok": bool}: ganhos e perdas
    em texto ("Vida +12") e os afixos da build cujo tipo não aparece no item copiado.
    None quando a peça não traz o texto do item (ex.: dica do Build Planner).
    """
    if not comparable(piece):
        return None
    category = next((line.split(":", 1)[1].strip() for line in raw.splitlines()
                     if re.match(r"\s*(?:item class|classe do item|classe de item)\s*:", line, re.IGNORECASE)), "")
    if not same_slot(category, piece.get("slot", "")):
        return {"gains": [], "losses": [], "missing": [], "slot_ok": False, "category": category}
    mine = total_stats(item_lines(raw))
    target = total_stats(piece_lines(piece))
    gains, losses = [], []
    for key, _, _ in LABELS:
        delta = round(mine.get(key, 0) - target.get(key, 0), 2)
        if delta > 0:
            gains.append(describe(key, delta))
        elif delta < 0:
            losses.append(describe(key, delta))
    present = {mod_signature(re.sub(r"\([a-z ]+\)\s*$", "", line, flags=re.IGNORECASE))
               for line in item_lines(raw)}
    missing = [affix for affix in piece.get("affixes") or []
               if mod_signature(affix) and mod_signature(affix) not in present]
    return {"gains": gains, "losses": losses, "missing": missing, "slot_ok": True}
