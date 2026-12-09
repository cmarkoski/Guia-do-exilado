"""Afixos em português reconhecidos como os mesmos em inglês (builds do PoB2 são sempre em inglês).

Textos conferidos no poe2db.tw/pt em 12/2026. Só entram afixos com texto confirmado: os demais
continuam comparados pelo próprio texto.
"""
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
