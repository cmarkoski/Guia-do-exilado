"""Explain PoE2 1.0 equipment crafting candidates without applying currency."""
from decimal import Decimal, InvalidOperation
import re

OPERATIONS = (
    "Annulment", "Chaos", "Chaos + Whittling", "Exalted",
    "Essência ou Alloy", "Fracturing", "Divine", "Encaixes e acabamento", "Corrupção",
)

OMENS = {
    "Annulment": "Annulment", "Chaos": "Erasure", "Exalted": "Exaltation",
    "Essência ou Alloy": "Crystallisation",
}


def metadata(raw):
    result = {}
    labels = {
        "item level": "Nível do item", "nível do item": "Nível do item",
        "quality": "Qualidade", "qualidade": "Qualidade", "sockets": "Encaixes",
        "encaixes": "Encaixes",
    }
    for line in raw.splitlines():
        label, boundary, value = line.partition(":")
        if boundary and label.strip().casefold() in labels:
            result[labels[label.strip().casefold()]] = value.strip()
    return result


def tier_label(header):
    match = re.search(r"\b(?:tier|nível|grau)\s*:\s*(\d+)\b", header, re.IGNORECASE)
    return f" · T{match[1]}" if match else ""


def evaluate(item, raw, operation, side, wanted, protect):
    _, rarity, blocked, mods = item
    rare = rarity in {"rare", "raro"}
    if blocked:
        return "Item bloqueado, corrompido ou não identificado. Confira a regra específica no jogo."
    if operation != "Encaixes e acabamento" and rarity not in {"normal", "magic", "magico", "rare", "raro"}:
        if operation not in {"Divine", "Corrupção"} or rarity not in {"unique", "unico"}:
            return "Operação fora do escopo para esta raridade."
    if operation == "Chaos + Whittling":
        return ("Use Omen of Whittling com Chaos Orb somente no raro. O alvo é o afixo elegível de menor "
                "nível de modificador. O valor T exibido na cópia não identifica esse nível entre famílias "
                "diferentes. A remoção fica indeterminada até conferir o catálogo da base.") if rare else "Chaos requer item raro."
    if operation == "Encaixes e acabamento":
        return ("Confira os encaixes e a qualidade na ficha acima. Compare Artificer’s Orb, runas, Soul Cores, "
                "catalisadores e Verisium conforme a classe da base. Este painel não valida limites de encaixe, "
                "afinidade do catalisador ou receita de Runeforging.")
    if operation == "Divine":
        return ("Divine Orb pode mudar os valores dos afixos elegíveis sem trocar suas famílias. "
                "Compare o roll atual com a faixa do tier antes de gastar. O overlay ainda não calcula os intervalos completos.")
    if operation == "Corrupção":
        return ("Vaal Orb é uma etapa de acabamento com resultado aleatório. Pode mudar a peça e bloquear o "
                "craft normal. Compare o valor do item antes da corrupção e avalie a peça pronta antes de seguir.")
    if operation in {"Chaos", "Exalted", "Fracturing"} and not rare:
        return f"{operation} exige item raro."
    if rarity != "normal" and not mods:
        return "Copie o item identificado com a descrição avançada para conhecer os afixos."
    if any(not label.startswith(("Prefixo", "Sufixo")) or "não revelad" in mod.casefold()
           or "unrevealed" in mod.casefold() for label, mod in mods):
        return "Há um afixo com lado desconhecido ou não revelado. Confira ou revele antes de simular."
    if re.search(r"-\d+\s+(?:prefix|suffix)\s+modifiers?\s+allowed|menos\s+\d+\s+(?:prefixo|sufixo)", raw, re.I):
        return "O item tem uma restrição de afixos. Confira as vagas e a regra da base no jogo."
    if operation == "Exalted":
        free = {group: 3 - sum(label.startswith(group) for label, _ in mods)
                for group in ("Prefixo", "Sufixo")}
        if side in free and free[side] < 1 or sum(free.values()) < 1:
            return "Sem vaga para adicionar o afixo nesse lado."
        if side in free:
            omen = "Sinistral" if side == "Prefixo" else "Dextral"
            return f"Exalted Orb + Omen of {omen} Exaltation adiciona apenas {side.lower()}. O roll depende do pool da base."
        return f"Exalted Orb adiciona em uma vaga livre. Prefixos livres: {free['Prefixo']}. Sufixos livres: {free['Sufixo']}."
    if operation == "Fracturing":
        if any("Fraturado" in label for label, _ in mods):
            return "Fracturing Orb requer um raro sem afixo fraturado."
        # 1.0: afixos abissais (Desecrated) não podem ser fraturados e não contam para o mínimo de quatro.
        abyssal = sum("Abissal" in label for label, _ in mods)
        if len(mods) - abyssal < 4:
            return ("Fracturing Orb exige um raro com pelo menos quatro afixos fraturáveis. "
                    "Afixos abissais (Desecrated) não contam: eles não podem ser fraturados.")
        lines = ["Fracturing Orb trava um modificador elegível ao acaso. Não trate o afixo selecionado como garantido."]
        if abyssal:
            lines.append("Os afixos abissais (Desecrated) ficam de fora: não podem ser fraturados.")
        lines.append("Confirme a elegibilidade de mods especiais antes de aplicar.")
        return " ".join(lines)
    if operation == "Essência ou Alloy":
        if rarity in {"magic", "magico"}:
            return ("Compare uma Lesser/regular/Greater Essence com Regal. A Essence compatível pode tornar a "
                    "peça rara e garantir seu mod. Confira o efeito para esta classe e os espaços.")
        if not rare:
            return "Para este fluxo, prepare um item mágico para Essence comum ou um raro para Perfect Essence/Alloy."
        if any("Craftado" in label for label, _ in mods):
            return "Já há um afixo de craft. Confira o limite de mods craftados antes de escolher Essence ou Alloy."
        if side == "Abissal":
            return "Confira o lado do mod garantido pela receita e onde há espaço antes de escolher o Omen."
    if operation == "Annulment" and not mods:
        return "O item não tem afixos explícitos para remover."
    if side == "Abissal" and operation != "Annulment":
        return "A remoção restrita a abissais usa Omen of Light com Annulment."
    candidates = [(index, label, mod) for index, (label, mod) in enumerate(mods)
                  if "Fraturado" not in label and (
                      side == "Qualquer" or side == "Abissal" and "Abissal" in label or label.startswith(side))]
    if not candidates:
        return "Nenhum afixo removível identificado para esse filtro."
    if side == "Abissal":
        action = "Orb of Annulment + Omen of Light"
    elif operation == "Annulment" and side in {"Prefixo", "Sufixo"} and not rare:
        return "Confira o requisito do Omen antes de usar Annulment direcionado em item não raro."
    elif side in {"Prefixo", "Sufixo"}:
        omen = "Sinistral" if side == "Prefixo" else "Dextral"
        action = f"{operation} + Omen of {omen} {OMENS[operation]}"
    else:
        action = operation
    risky = any(index in protect for index, _, _ in candidates)
    includes_wanted = any(index == wanted for index, _, _ in candidates)
    lines = [action]
    if wanted is not None and not includes_wanted:
        lines.append("O afixo escolhido para tirar não está entre os candidatos.")
    if risky:
        lines.append("RISCO: esta ação pode remover um afixo que você marcou para preservar.")
    elif includes_wanted and len(candidates) == 1:
        lines.append("A cópia mostra apenas o alvo como elegível segundo este filtro. Confira a descrição no jogo.")
    lines.append("Candidatos a sair:")
    lines.extend(f"• {label}: {mod}" + (" [preservar]" if i in protect else "")
                 for i, label, mod in candidates)
    if operation == "Chaos":
        lines.append("A etapa de adição ainda depende do pool e das vagas após a remoção.")
    if operation == "Essência ou Alloy":
        lines.append("Simulação de remoção. Confira a receita compatível, o mod garantido, o lado e o grupo antes de aplicar.")
    return "\n".join(lines)


def amount(text):
    try:
        value = Decimal(text.strip().replace(",", ".") or "0")
    except InvalidOperation as error:
        raise ValueError("Use valores numéricos na mesma unidade.") from error
    if not value.is_finite() or value < 0:
        raise ValueError("Use valores finitos e positivos.")
    return value


def budget_summary(spent, next_cost, buy, ceiling, unit):
    spent, next_cost, buy, ceiling = map(amount, (spent, next_cost, buy, ceiling))
    total = spent + next_cost
    lines = [f"Total após a próxima tentativa: {total} {unit}."]
    if ceiling and total > ceiling:
        lines.append("A próxima tentativa ultrapassa o teto definido.")
    if buy and next_cost >= buy:
        lines.append("Só a próxima tentativa já custa pelo menos o preço informado para comprar a peça.")
    elif buy:
        lines.append(f"Compra comparável: {buy} {unit}. Compare com o custo futuro e o risco do craft.")
    return "\n".join(lines)
