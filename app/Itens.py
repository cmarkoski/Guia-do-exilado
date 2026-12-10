"""Leitura do item copiado no jogo e recomendação da próxima etapa de craft.

Funções puras, sem interface gráfica, para poderem ser testadas isoladamente.
"""
import re
import unicodedata

from Idioma import affix_key
from ImportarBuild import mod_signature
from PlanejarCraft import tier_label


def normalize(text):
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(re.findall(r"\w+", plain))


def slot_targets(profile, category):
    category = normalize(category)
    for aliases, targets in profile.get("slots", {}).items():
        if category in [normalize(alias) for alias in aliases.split("|")]:
            return targets
    return []


def is_unrevealed(line):
    words = normalize(line)
    return ("unrevealed" in words or "nao revelad" in words) and any(
        tag in words for tag in ("desecrat", "profanad", "abissal", "abyssal"))


ABYSS_OMENS = {
    "Prefixo": "Omen of Sinistral Necromancy",
    "Sufixo": "Omen of Dextral Necromancy",
}

ABYSS_BONES = {
    "Preserved Jawbone": ("bows", "crossbows", "quivers", "wands", "staves", "sceptres",
                          "quarterstaves", "spears", "one handed maces", "two handed maces",
                          "one handed swords", "two handed swords", "daggers", "arcos",
                          "bestas", "aljavas", "varinhas", "cajados", "cetros", "lanças",
                          "maças de uma mão", "maças de duas mãos", "adagas"),
    "Preserved Rib": ("body armours", "boots", "gloves", "helmets", "shields",
                      "armaduras corporais", "peitorais", "botas", "luvas", "elmos",
                      "capacetes", "escudos"),
    "Preserved Collarbone": ("amulets", "rings", "belts", "amuletos", "anéis", "cintos"),
    "Preserved Cranium": ("jewels", "joias"),
}


def abyss_advice(item, targets, goal_side="", goal_mod="", raw=""):
    category, rarity, blocked, mods = item
    if blocked or rarity not in {"rare", "raro"}:
        return None
    goal = normalize(goal_mod)
    abyss = [(side, text) for side, text in mods if "Abissal" in side]
    if any(is_unrevealed(text) for _, text in abyss):
        looking = f' Procure “{goal_mod}” nas opções.' if goal else " Compare as opções com os afixos-alvo."
        observed = next((side.split(" · ", 1)[0] for side, text in abyss
                         if is_unrevealed(text) and side.startswith(("Prefixo", "Sufixo"))), "")
        if goal_side and observed and observed != goal_side:
            looking = f" A vaga é de {observed.lower()}, diferente da meta de {goal_side.lower()}. Revele e reavalie a peça."
        return ("Abissal pendente · Revele no Well of Souls." + looking +
                " Omen of Abyssal Echoes permite rerrolar as opções uma vez.")
    if goal and any((not goal_side or side.startswith(goal_side)) and matches(text, [goal])
                    for side, text in abyss):
        return f'Abissal atingido · Preserve “{goal_mod}”. A peça já tem o afixo desecrado desejado.'
    comparison = [goal] if goal else targets
    if len(abyss) == 1 and comparison and "Fraturado" not in abyss[0][0] and (
        not matches(abyss[0][1], comparison) or goal_side and not abyss[0][0].startswith(goal_side)
    ):
        return ("Abissal fora das metas · Se quiser removê-lo, confira se é o único afixo abissal removível. "
                "Ative Omen of Light e use Orb of Annulment para restringir a remoção ao abissal.")
    if goal_side not in ABYSS_OMENS or not goal:
        return None
    if abyss:
        return "Já existe um abissal neste item. Confira os afixos desecrados antes de tentar adicionar outro."
    if not mods or any(not side.startswith(("Prefixo", "Sufixo")) for side, _ in mods):
        return "Copie o item raro com os detalhes avançados para conferir as vagas antes de aplicar o osso."
    if re.search(r"-\d+\s+(?:prefix|suffix)\s+modifier[s]?\s+allowed|menos\s+\d+\s+(?:prefixo|sufixo)", raw, re.IGNORECASE):
        return "A base tem restrição de afixos. Confira as vagas no jogo antes de aplicar o osso."
    if len(mods) >= 6 or sum(side.startswith(goal_side) for side, _ in mods) >= 3:
        return (f'Abissal “{goal_mod}” · Sem vaga confirmada de {goal_side.lower()}. '
                "Abra uma vaga desse lado antes de usar o osso para evitar perder um afixo.")
    bone = next((bone for bone, classes in ABYSS_BONES.items()
                 if normalize(category) in map(normalize, classes)), None)
    if not bone:
        return f'Abissal “{goal_mod}” · Confira se a base aceita desecration e qual osso é compatível antes de aplicar.'
    missing = [target for target in targets if target != goal
               and not any(matches(text, [target]) for _, text in mods)]
    if missing:
        if len(mods) == 5 or sum(side.startswith(goal_side) for side, _ in mods) == 2:
            return (f"Antes do abissal, faltam metas normais: {', '.join(missing)}. "
                    f"Reserve a última vaga de {goal_side.lower()} para o osso.")
        return None
    return (f'Próximo passo · Adicione o abissal de {goal_side.lower()}. Ative {ABYSS_OMENS[goal_side]} '
            f'e use {bone}. No Well of Souls, procure “{goal_mod}”. '
            "Confirme se o afixo pode aparecer nessa base e nesse nível. O Omen garante o lado do afixo.")

def read_item(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    fields = {}
    groups = {"Prefixo": [], "Sufixo": []}
    side = None
    pending = False
    for line in lines:
        if line.startswith("{"):
            header = normalize(line.split('"')[0]).split()
            side = next((label for names, label in (
                ({"prefix", "prefixo"}, "Prefixo"), ({"suffix", "sufixo"}, "Sufixo")
            ) if names.intersection(header)), None)
            pending = is_unrevealed(line)
            if side:
                if any(word.startswith(("desecrat", "profanad", "abissal", "abyssal")) for word in header):
                    side += " · Abissal"
                if any(word.startswith(("fractur", "fratur")) for word in header):
                    side += " · Fraturado"
                if any(word.startswith(("crafted", "craftado")) for word in header):
                    side += " · Craftado"
                side += tier_label(line)
                groups.setdefault(side, []).append([line.strip("{} ")] if pending else [])
        elif re.fullmatch(r"-{4,}", line):
            side = None
            pending = False
        elif is_unrevealed(line):
            if not pending:
                if side and "Abissal" in side:
                    groups[side][-1].append(line)
                else:
                    groups.setdefault("Afixo · Abissal", []).append([line])
                pending = True
        elif side and (re.search(r"\d", line) or "Abissal" in side):
            groups[side][-1].append(line)
        elif ":" in line:
            key, value = line.split(":", 1)
            fields[normalize(key)] = value.strip()
    category = next((fields[key] for key in ("item class", "classe do item", "classe de item")
                     if key in fields), "")
    rarity = normalize(fields.get("rarity", fields.get("raridade", "")))
    blocked = any(normalize(line) in {"corrupted", "corrompido", "corrompida",
                                     "unidentified", "nao identificado", "sanctified", "santificado", "santificada", "mirrored", "espelhado", "espelhada"} for line in lines)
    if not category or not rarity:
        return None
    mods = tuple((label, " / ".join(parts)) for label, entries in groups.items()
                 for parts in entries if parts)
    return category, rarity, blocked, mods


def craft_identity(raw, item):
    """O que identifica a mesma peça durante o craft.

    Raro e único: classe + nome + base. Normal e mágico: classe + nível do item, porque o nome do
    mágico muda a cada Augment/Transmute ("Sleek Jacket of the Fox") e não pode zerar o histórico.
    """
    category, rarity = item[0], normalize(item[1])
    if rarity in {"rare", "raro", "unique", "unico"}:
        lines = raw.splitlines()
        for index, line in enumerate(lines[:-1]):
            if line.strip().lower().startswith(("rarity:", "raridade:")):
                name = lines[index + 1].strip()
                base = lines[index + 2].strip() if index + 2 < len(lines) else ""
                return category, "raro", name, base.strip("-") and base
        return category, "raro", "", ""
    level = re.search(r"(?:item level|n[ií]vel do item)\s*:\s*(\d+)", raw, re.IGNORECASE)
    return category, "magico", level[1] if level else ""


RARITY_RANK = {"normal": 0, "magic": 1, "magico": 1, "rare": 2, "raro": 2}


def same_craft(old_item, old_identity, item, identity):
    """A peça copiada é a mesma que está sendo craftada?

    Mesma classe e mesma identidade; subir a raridade (Transmute, Regal) continua o craft. Descer a
    raridade ou virar único é outra peça.
    """
    if old_item[0] != item[0]:
        return False
    old_rank = RARITY_RANK.get(normalize(old_item[1]))
    rank = RARITY_RANK.get(normalize(item[1]))
    if old_rank is None or rank is None:
        return identity == old_identity
    if rank > old_rank:
        return True
    return rank == old_rank and identity == old_identity


def recommendation(item, targets, attempts, limit, abyss_side="", abyss_mod="", raw=""):
    _, rarity, blocked, mods = item
    if blocked or rarity not in {"normal", "magic", "magico", "rare", "raro"}:
        return "Confira as regras deste item antes de usar uma moeda."
    if rarity != "normal" and not mods:
        return "Detalhes dos afixos ausentes. Copie o item identificado com Ctrl + Alt + C."
    if attempts >= limit:
        return "Limite de tentativas atingido. Pare e avalie a peça."
    abyss = abyss_advice(item, targets, abyss_side, abyss_mod, raw)
    if abyss:
        return abyss
    if not targets:
        return "Cadastre os afixos que você busca para receber uma recomendação."
    if rarity == "normal":
        return "Opção inicial: Orb of Transmutation. Adiciona um afixo aleatório."
    if not any(matches(text, targets) for _, text in mods):
        return "Considere outra base. Nenhum afixo prioritário foi reconhecido."
    if rarity in {"magic", "magico"}:
        if len(mods) == 1:
            return "Opção: Orb of Augmentation. Adiciona um afixo e preserva o atual."
        return "Opção: Regal Orb. Torna o item raro, preserva os afixos e adiciona um."
    if all(any(matches(text, [target]) for _, text in mods) for target in targets):
        return "As metas cadastradas já aparecem na peça. Compare os rolls antes de investir em outra etapa."
    if len(mods) >= 6:
        return "Espaços ocupados. Avalie os riscos de remover ou substituir um afixo."
    return "Opção: Exalted Orb. Adiciona um afixo aleatório e preserva os atuais." + open_sides(mods, targets)


def open_sides(mods, targets):
    """Explica para qual lado um Exalted Orb ainda pode adicionar afixo."""
    prefixes = sum(side.startswith("Prefixo") for side, _ in mods)
    suffixes = sum(side.startswith("Sufixo") for side, _ in mods)
    missing = sum(not any(matches(text, [target]) for _, text in mods) for target in targets)
    note = f" Faltam {missing} meta(s)." if missing else ""
    if prefixes >= 3:
        return (note + " Prefixos completos: o próximo afixo só entra como sufixo. "
                "Se a meta que falta for prefixo, libere uma vaga antes.")
    if suffixes >= 3:
        return (note + " Sufixos completos: o próximo afixo só entra como prefixo. "
                "Se a meta que falta for sufixo, libere uma vaga antes.")
    return note + f" Vagas livres: {3 - prefixes} prefixo(s) e {3 - suffixes} sufixo(s)."


def matches(text, targets):
    haystack = " " + normalize(text) + " "
    signature = " " + normalize(mod_signature(text)) + " "
    english = " " + normalize(affix_key(text)) + " "
    return any(" " + target + " " in place for target in targets for place in (haystack, signature, english))


def compare_affixes(mods, target_affixes):
    """Match complete stat lines, while keeping the captured and target rolls separate."""
    current = {}
    for _, mod in mods:
        for line in mod.split(" / "):
            if signature := affix_key(line):
                current.setdefault(signature, line)
    return [(target, current.get(affix_key(target))) for target in target_affixes]


def roll_gap(current, goal):
    def roll(line):
        # Only compare a single explicit value in the same unit.
        clean = re.sub(r"\([+-]?\d+(?:[.,]\d+)?\s*[-–—]\s*[+-]?\d+(?:[.,]\d+)?\)", "", line)
        if re.search(r"[-–—]\s*\d", clean):
            return None
        values = re.findall(r"\d+(?:[.,]\d+)?\s*(%?)", clean)
        if len(values) != 1:
            return None
        match = re.search(r"(\d+(?:[.,]\d+)?)\s*(%?)", clean)
        return float(match[1].replace(",", ".")), match[2]
    actual, target = roll(current), roll(goal)
    if actual is None or target is None or actual[1] != target[1]:
        return None
    return actual[0], target[0], actual[1]
