"""Progresso da campanha por personagem: áreas visitadas, recompensas e último nível.

Formato salvo em Progresso_atos.json (uma entrada por personagem, chave em minúsculas):
    {"markoski": {"rewards": ["<versão>|Ato 1|1", ...],
                  "areas": ["<versão>|Ato 1|area:clearfell", ...],
                  "level": 12}}
O formato antigo ({"markoski": ["<versão>|Ato 1|1", ...]}) é lido como só recompensas.
"""
import json
import re

from LogCampanha import normalized

DEFAULT_CHARACTER = "meu personagem"

# Recompensas permanentes reconhecidas no texto (português) das etapas do guia.
PERMANENT = (
    ("resist", re.compile(r"\+(\d+)% de resistência a (fogo|gelo|raio|caos)", re.I)),
    ("spirit", re.compile(r"\+(\d+) de espírito", re.I)),
    ("life_pct", re.compile(r"\+(\d+)% de vida máxima", re.I)),
    ("life", re.compile(r"\+(\d+) de vida máxima", re.I)),
    ("mana_pct", re.compile(r"\+(\d+)% de mana máxima", re.I)),
    ("passive", re.compile(r"pontos de passiva|livro de passivas|(?:recolha|resgate) os pontos", re.I)),
)


def step_key(version, act, index):
    return f"{version}|{act['name']}|{index + 1}"


def zone_key(version, act, name):
    return f"{version}|{act['name']}|area:{normalized(name)}"


def empty_state():
    return {"rewards": [], "areas": [], "level": None}


def character_state(progress, character):
    """Estado de um personagem, aceitando o formato antigo (lista de recompensas)."""
    value = progress.get(character)
    if isinstance(value, list):
        return {"rewards": [str(item) for item in value], "areas": [], "level": None}
    if not isinstance(value, dict):
        return empty_state()
    level = value.get("level")
    return {"rewards": [str(item) for item in value.get("rewards", []) if isinstance(item, str)],
            "areas": [str(item) for item in value.get("areas", []) if isinstance(item, str)],
            "level": level if isinstance(level, int) and not isinstance(level, bool) else None}


def load_progress(text):
    """Lê o JSON salvo e devolve tudo no formato novo. Texto vazio vira {}.

    JSON inválido levanta ValueError, para que o arquivo do jogador não seja sobrescrito.
    """
    data = json.loads(text) if text and text.strip() else {}
    if not isinstance(data, dict):
        raise ValueError("progresso salvo não é um objeto JSON")
    return {str(name): character_state(data, name) for name in data}


def dump_progress(progress):
    clean = {}
    for name, state in progress.items():
        state = character_state(progress, name)
        clean[name] = {"rewards": sorted(set(state["rewards"])), "areas": sorted(set(state["areas"])),
                       "level": state["level"]}
    return json.dumps(clean, ensure_ascii=False, indent=2)


def update_state(progress, character, rewards_add=(), areas_add=(), toggle_reward=None,
                 toggle_area=None, level=None):
    """Devolve um progresso novo com as mudanças aplicadas ao personagem."""
    result = {name: character_state(progress, name) for name in progress}
    state = character_state(progress, character)
    rewards, areas = set(state["rewards"]), set(state["areas"])
    rewards.update(rewards_add)
    areas.update(areas_add)
    if toggle_reward:
        rewards.symmetric_difference_update({toggle_reward})
    if toggle_area:
        areas.symmetric_difference_update({toggle_area})
    result[character] = {"rewards": sorted(rewards), "areas": sorted(areas),
                         "level": level if level is not None else state["level"]}
    return result


def find_zone(guide, zone):
    """(índice do ato, item da rota) da área com esse nome, ou None."""
    key = normalized(zone or "")
    if not key:
        return None
    for index, act in enumerate(guide["acts"]):
        for item in act.get("zones", []):
            if normalized(item["name"]) == key:
                return index, item
    return None


def visited_zone_key(guide, zone):
    """Chave da área para marcar ao entrar nela; None se a área não estiver na rota."""
    found = find_zone(guide, zone)
    if not found:
        return None
    index, item = found
    return zone_key(guide["version"], guide["acts"][index], item["name"])


def reward_kind(step):
    """(tipo, valor, elemento) de uma recompensa permanente, ou None."""
    for kind, pattern in PERMANENT:
        if match := pattern.search(step):
            if kind == "passive":
                return kind, 0, ""
            return kind, int(match[1]), (match[2].lower() if kind == "resist" else "")
    return None


def step_parts(step):
    title, separator, instruction = step.partition(" · ")
    return title, (instruction if separator else step)


def act_status(guide, act_index, state):
    """Situação de um ato: contagens e listas do que falta."""
    version = guide["version"]
    act = guide["acts"][act_index]
    rewards, areas = set(state["rewards"]), set(state["areas"])
    zones = act.get("zones", [])
    required = [z for z in zones if not z.get("optional")]
    missing_zones = [z for z in zones if zone_key(version, act, z["name"]) not in areas]
    missing_rewards = [(index, step) for index, step in enumerate(act["steps"])
                       if step_key(version, act, index) not in rewards]
    done_zones = sum(zone_key(version, act, z["name"]) in areas for z in required)
    done_rewards = len(act["steps"]) - len(missing_rewards)
    return {"name": act["name"],
            "done": done_zones + done_rewards,
            "total": len(required) + len(act["steps"]),
            "missing_zones": missing_zones,
            "missing_rewards": missing_rewards,
            "visited_any": any(zone_key(version, act, z["name"]) in areas for z in zones)
            or done_rewards > 0}


def current_act(guide, state, detected=None):
    """Ato mais adiantado em que o personagem já esteve (ou o detectado pelo log)."""
    reached = [index for index in range(len(guide["acts"])) if act_status(guide, index, state)["visited_any"]]
    candidates = reached + ([detected] if detected is not None else [])
    return max(candidates, default=0)


def missing_summary(guide, state):
    """Texto do topo: recompensas permanentes que faltam em toda a campanha."""
    totals = {}
    passive = count = 0
    for index in range(len(guide["acts"])):
        for _, step in act_status(guide, index, state)["missing_rewards"]:
            kind = reward_kind(step)
            if not kind:
                continue
            count += 1
            name, value, element = kind
            if name == "passive":
                passive += 1
            else:
                totals[(name, element)] = totals.get((name, element), 0) + value
    if not count:
        return "Nenhuma recompensa permanente pendente. Tudo coletado!"
    labels = {"spirit": "+{} de espírito", "life": "+{} de vida", "life_pct": "+{}% de vida",
              "mana_pct": "+{}% de mana"}
    parts = []
    for element in ("fogo", "gelo", "raio", "caos"):
        if ("resist", element) in totals:
            parts.append(f"+{totals[('resist', element)]}% {element}")
    for name in ("spirit", "life", "life_pct", "mana_pct"):
        if (name, "") in totals:
            parts.append(labels[name].format(totals[(name, "")]))
    if passive:
        parts.append(f"{passive}× pontos de passiva")
    plural = "recompensa permanente" if count == 1 else "recompensas permanentes"
    return f"Faltam {count} {plural}: " + ", ".join(parts) + "."


def missing_report(guide, state, detected=None):
    """Lista por ato do que falta. Recompensas de atos anteriores ao atual ficam marcadas como atrasadas."""
    current = current_act(guide, state, detected)
    report = []
    for index in range(len(guide["acts"])):
        status = act_status(guide, index, state)
        status["behind"] = [(n, step) for n, step in status["missing_rewards"] if index < current]
        status["permanent"] = [(n, step) for n, step in status["missing_rewards"] if reward_kind(step)]
        report.append(status)
    return current, report


def compact_info(guide, zone, state):
    """(objetivo da área, próxima área da rota, recompensas que faltam no ato) para o modo compacto."""
    found = find_zone(guide, zone)
    if not found:
        return "Entre em uma área reconhecida para ver o objetivo.", "", None
    act_index, item = found
    act = guide["acts"][act_index]
    status = act_status(guide, act_index, state)
    key = normalized(item["name"])
    objective = item.get("objective", "")
    for _, step in status["missing_rewards"]:
        title, instruction = step_parts(step)
        if key in [normalized(label) for label in title.split(" / ")]:
            objective = instruction
            break
    zones = act.get("zones", [])
    position = next(n for n, z in enumerate(zones) if normalized(z["name"]) == key)
    areas = set(state["areas"])
    following = [z for z in zones[position + 1:]
                 if zone_key(guide["version"], act, z["name"]) not in areas and not z.get("optional")]
    following = following or [z for z in zones[position + 1:] if not z.get("optional")]
    return objective, (following[0]["name"] if following else ""), len(status["missing_rewards"])
