"""Afixos em português reconhecidos como os mesmos em inglês (builds do PoB2 são sempre em inglês).

Textos conferidos no poe2db.tw/pt em 12/2026. Só entram afixos com texto confirmado: os demais
continuam comparados pelo próprio texto.
"""
import re
import unicodedata

from ImportarBuild import mod_signature

AFFIXES = {
    "de vida máxima": "to maximum Life",
    "de mana máximo": "to maximum Mana",
    "de mana máxima": "to maximum Mana",
    "de escudo de energia máximo": "to maximum Energy Shield",
    "de armadura": "to Armour",
    "de evasão": "to Evasion Rating",
    "de espírito": "to Spirit",
    "à Força": "to Strength",
    "à Destreza": "to Dexterity",
    "à Inteligência": "to Intelligence",
    "a todos os atributos": "to all Attributes",
    "a todas as resistências elementais": "to all Elemental Resistances",
    "à resistência a dano de fogo": "to Fire Resistance",
    "à resistência a dano de frio": "to Cold Resistance",
    "à resistência a dano elétrico": "to Lightning Resistance",
    "à resistência a dano de caos": "to Chaos Resistance",
    "Velocidade de movimento aumentada em": "increased Movement Speed",
    "Velocidade de ataque aumentada em": "increased Attack Speed",
    "Velocidade de conjuração aumentada em": "increased Cast Speed",
    "Dano físico aumentado em": "increased Physical Damage",
    "Armadura aumentada em": "increased Armour",
    "Evasão aumentada em": "increased Evasion Rating",
    "Escudo de energia aumentado em": "increased Energy Shield",
    "Espírito aumentado em": "increased Spirit",
    "Raridade de itens encontrados aumentada em": "increased Rarity of Items found",
    "Adiciona de a de dano físico": "Adds to Physical Damage",
    "Adiciona de a de dano de fogo": "Adds to Fire Damage",
    "Adiciona de a de dano de frio": "Adds to Cold Damage",
    "Adiciona de a de dano elétrico": "Adds to Lightning Damage",
    "de regeneração de vida por segundo": "Life Regeneration per second",
}


def _plain(text):
    text = unicodedata.normalize("NFKD", text)
    return "".join(char for char in text if not unicodedata.combining(char))


_ENGLISH = {_plain(mod_signature(local)): mod_signature(english) for local, english in AFFIXES.items()}


def affix_key(line):
    """Assinatura do afixo sem números, igual para o texto em português e em inglês."""
    signature = mod_signature(line)
    return _ENGLISH.get(_plain(signature), signature)


def is_portuguese(raw):
    """O item foi copiado do cliente em português?"""
    return raw.lstrip().casefold().startswith(("classe do item", "classe de item"))


# ---------------------------------------------------------------------------
# Idioma de exibição (atos e afixos): "pt" ou "en", escolhido na barra lateral.

LANGUAGES = {"pt": "Português", "en": "English"}

# Modelos de afixo para mostrar a linha no idioma escolhido. "#" é o número (com sinal ou faixa do PoB).
TEMPLATES = [
    ("# to maximum Life", "# de vida máxima"),
    ("# to maximum Mana", "# de mana máximo"),
    ("# to maximum Energy Shield", "# de escudo de energia máximo"),
    ("# to Armour", "# de armadura"),
    ("# to Evasion Rating", "# de evasão"),
    ("# to Spirit", "# de espírito"),
    ("# to Strength", "# à Força"),
    ("# to Dexterity", "# à Destreza"),
    ("# to Intelligence", "# à Inteligência"),
    ("# to all Attributes", "# a todos os atributos"),
    ("#% to all Elemental Resistances", "#% a todas as resistências elementais"),
    ("#% to Fire Resistance", "#% à resistência a dano de fogo"),
    ("#% to Cold Resistance", "#% à resistência a dano de frio"),
    ("#% to Lightning Resistance", "#% à resistência a dano elétrico"),
    ("#% to Chaos Resistance", "#% à resistência a dano de caos"),
    ("#% increased Movement Speed", "Velocidade de movimento aumentada em #%"),
    ("#% increased Attack Speed", "Velocidade de ataque aumentada em #%"),
    ("#% increased Cast Speed", "Velocidade de conjuração aumentada em #%"),
    ("#% increased Physical Damage", "Dano físico aumentado em #%"),
    ("#% increased Armour", "Armadura aumentada em #%"),
    ("#% increased Evasion Rating", "Evasão aumentada em #%"),
    ("#% increased Energy Shield", "Escudo de energia aumentado em #%"),
    ("#% increased Spirit", "Espírito aumentado em #%"),
    ("#% increased Rarity of Items found", "Raridade de itens encontrados aumentada em #%"),
    ("Adds # to # Physical Damage", "Adiciona de # a # de dano físico"),
    ("Adds # to # Fire Damage", "Adiciona de # a # de dano de fogo"),
    ("Adds # to # Cold Damage", "Adiciona de # a # de dano de frio"),
    ("Adds # to # Lightning Damage", "Adiciona de # a # de dano elétrico"),
    ("# Life Regeneration per second", "# de regeneração de vida por segundo"),
]
_NUMBER = r"([+-]?\(?[+-]?\d+(?:[.,]\d+)?(?:\s*[-–]\s*[+-]?\d+(?:[.,]\d+)?)?\)?)"


def _pattern(template):
    parts = [re.escape(_plain(part)) for part in template.split("#")]
    return re.compile(r"\s*" + _NUMBER.join(parts) + r"\s*", re.IGNORECASE)


_TO_PT = [(_pattern(en), pt) for en, pt in TEMPLATES]
_TO_EN = [(_pattern(pt), en) for en, pt in TEMPLATES]


def translate_affix(line, language):
    """Linha de afixo no idioma pedido; o que não estiver na tabela fica como veio."""
    rules = _TO_PT if language == "pt" else _TO_EN
    plain = _plain(line)
    for pattern, template in rules:
        if match := pattern.fullmatch(plain):
            numbers = iter(match.groups())
            return "".join(part + (next(numbers) if index < len(match.groups()) else "")
                           for index, part in enumerate(template.split("#")))
    return line


def current_language():
    from Preferencias import load_preference
    language = load_preference("idioma", "pt")
    return language if language in LANGUAGES else "pt"


def show_affix(line):
    return translate_affix(line, current_language())
