"""Builds do usuário (renomear, apagar, importar) e o resumo mostrado no painel da build.

Funções puras: recebem e devolvem dicionários, sem interface e sem gravar arquivo.
"""

RESIST_CAP = 75
RESISTS = (("fire", "Fogo"), ("cold", "Gelo"), ("lightning", "Raio"))


def free_name(title, taken):
    candidate, suffix = title, 2
    while candidate in taken:
        candidate = f"{title} ({suffix})"
        suffix += 1
    return candidate


def add_imported(custom, builds, reserved):
    """Acrescenta as builds importadas sem sobrescrever nenhuma; devolve (perfis, primeira)."""
    updated = dict(custom)
    first = None
    for title, profile in builds.items():
        name = free_name(title, set(reserved) | set(updated))
        updated[name] = profile
        first = first or name
    return updated, first


def rename_profile(custom, old, new, reserved):
    """Renomeia uma build do usuário mantendo a ordem; devolve (perfis, nome novo normalizado).

    As builds embutidas (reserved) ficam intocadas.
    """
    new = " ".join((new or "").split())
    if old not in custom:
        raise ValueError("Só dá para renomear builds importadas ou salvas por você.")
    if not new:
        raise ValueError("Digite um nome.")
    if len(new) > 120:
        raise ValueError("Use um nome com até 120 caracteres.")
    if new != old and (new in custom or new in reserved):
        raise ValueError("Já existe uma build com esse nome.")
    return {new if name == old else name: profile for name, profile in custom.items()}, new


def delete_profile(custom, name):
    if name not in custom:
        raise ValueError("Só dá para apagar builds importadas ou salvas por você.")
    return {key: profile for key, profile in custom.items() if key != name}


def number(value):
    if value is None:
        return "—"
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.2f} mi".replace(".", ",")
    return f"{round(value):,}".replace(",", ".")


def headline(profile):
    """Linha 'Classe · Ascendência · Nível N · etapa' do cabeçalho; vazia sem resumo."""
    summary = profile.get("summary") or {}
    parts = [summary.get("class"), summary.get("ascendancy")]
    if summary.get("level"):
        parts.append(f"Nível {summary['level']}")
    if profile.get("stage"):
        parts.append(f"Etapa: {profile['stage']}")
    return " · ".join(filter(None, parts))


def summary_note(profile):
    """Aviso sobre de qual conjunto de itens vêm os números do resumo."""
    summary = profile.get("summary") or {}
    if summary.get("from_stage"):
        return f"Calculado pelo PoB2 para o conjunto {summary['from_stage']}."
    if not summary.get("stats") and profile.get("stage"):
        return ("O PoB2 calcula vida, resistências e DPS só para o conjunto ativo na exportação; "
                "veja o resumo no conjunto ativo ou exporte com este conjunto ativo.")
    return ""


def summary_cards(summary):
    """Cartões do resumo: [(título, [(rótulo, texto, alerta)])]. Lista vazia sem atributos."""
    stats = (summary or {}).get("stats") or {}
    if not stats:
        return []
    get = stats.get
    cards = []
    pool = [(label, number(get(key)), False) for key, label in
            (("life", "Vida"), ("es", "Escudo de energia"), ("mana", "Mana"), ("spirit", "Espírito"))
            if get(key) is not None]
    if pool:
        cards.append(("Vida e recursos", pool))
    resists = [(label, f"{get(key):.0f}%", get(key) < RESIST_CAP) for key, label in RESISTS
               if get(key) is not None]
    if get("chaos") is not None:
        resists.append(("Caos", f"{get('chaos'):.0f}%", False))
    if resists:
        cards.append(("Resistências", resists))
    defenses = [(label, number(get(key)), False) for key, label in (("armour", "Armadura"), ("evasion", "Evasão"))
                if get(key) is not None]
    if defenses:
        cards.append(("Defesas", defenses))
    damage = []
    if get("dps") is not None:
        source = {"CombinedDPS": "DPS combinado", "TotalDPS": "DPS total", "FullDPS": "DPS completo"}
        damage.append((source.get(summary.get("dps_source"), "DPS"), number(get("dps")), False))
    damage.extend((label, number(get(key)), False) for key, label in
                  (("str", "Força"), ("dex", "Destreza"), ("int", "Inteligência")) if get(key) is not None)
    if damage:
        cards.append(("Dano e atributos", damage))
    return cards


def price_total(prices):
    """Soma os preços de únicos [(valor, moeda)] que estão na mesma moeda.

    Devolve (total, moeda, cotados) ou None se não houver preço ou houver moedas diferentes.
    """
    valid = [(value, unit) for value, unit in prices if value is not None and value > 0]
    units = {unit for _, unit in valid}
    if not valid or len(units) != 1:
        return None
    return sum(value for value, _ in valid), units.pop(), len(valid)
