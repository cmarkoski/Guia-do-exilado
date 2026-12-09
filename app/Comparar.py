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
PATTERNS = (
    (NUM + r" to maximum life", ("life",)),
    (NUM + r" de vida maxima", ("life",)),
    (NUM + r" to maximum energy shield", ("es",)),
    (NUM + r" de escudo de energia maximo", ("es",)),
    (NUM + r" to maximum mana", ("mana",)),
    (NUM + r" de mana maxima", ("mana",)),
    (NUM + r"% to all elemental resistances", ("fire", "cold", "lightning")),
    (NUM + r"% de resistencia a todos os elementos", ("fire", "cold", "lightning")),
    (NUM + r"% to chaos resistance", ("chaos",)),
    (NUM + r"% de resistencia ao? caos", ("chaos",)),
    (NUM + r" to all attributes", ("str", "dex", "int")),
    (NUM + r" a todos os atributos", ("str", "dex", "int")),
    (NUM + r" to armour and evasion rating", ("armour", "evasion")),
    (NUM + r" to armour", ("armour",)),
    (NUM + r" de armadura", ("armour",)),
    (NUM + r" to evasion rating", ("evasion",)),
    (NUM + r" de evasao", ("evasion",)),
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


def piece_lines(piece):
    """Implícitos e afixos da peça da build (texto do PoB2), ignorando variantes desativadas."""
    lines = [line.strip() for line in (piece.get("detail") or "").splitlines() if line.strip()]
    start = next((index + 1 for index, line in enumerate(lines)
                  if re.fullmatch(r"Implicits:\s*\d+", line, re.IGNORECASE)), None)
    if start is None:
        return list(piece.get("affixes") or [])
    return [line for line in lines[start:]
            if not line.startswith(("{variant:", "{disabled", "{custom"))]


def comparable(piece):
    detail = piece.get("detail") or ""
    return bool(piece.get("affixes")) or bool(re.search(r"^\s*Implicits:\s*\d+", detail, re.I | re.M))


def describe(key, value):
    label, unit = next((label, unit) for stat, label, unit in LABELS if stat == key)
    sign = "+" if value > 0 else "−"
    return f"{label} {sign}{abs(value):g}{unit}"


def upgrade_report(raw, piece):
    """Compara o item copiado com a peça da build.

    Devolve {"gains": [...], "losses": [...], "missing": [...]}: ganhos e perdas em texto
    ("Vida +12") e os afixos da build cujo tipo não aparece no item copiado.
    None quando a peça não traz o texto do item (ex.: dica do Build Planner).
    """
    if not comparable(piece):
        return None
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
    return {"gains": gains, "losses": losses, "missing": missing}
