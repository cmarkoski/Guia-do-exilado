"""Progresso da campanha por personagem: recompensas, áreas visitadas e último nível.

Formato salvo em Progresso_atos.json (personagem em minúsculas). As recompensas ficam exatamente
como no formato antigo, para que versões anteriores do programa continuem lendo o arquivo;
áreas e nível vão numa chave reservada (o PoE não aceita "#" em nomes de personagem):
    {"markoski": ["<versão>|Ato 1|1", ...],
     "#campanha": {"markoski": {"areas": ["<versão>|Ato 1|area:clearfell", ...], "level": 12}}}
"""
from datetime import datetime
import copy
import json
import re

from LogCampanha import guide_indexes, normalized, step_text, step_zones

DEFAULT_CHARACTER = "meu personagem"
CAMPAIGN_KEY = "#campanha"

REWARD_TYPES = ("resist_fire", "resist_cold", "resist_lightning", "resist_chaos", "spirit", "life",
                "life_pct", "mana_pct", "passive", "choice")
ELEMENTS = {"fogo": "resist_fire", "gelo": "resist_cold", "raio": "resist_lightning", "caos": "resist_chaos"}
LABELS = {"resist_fire": "+{}% res. fogo", "resist_cold": "+{}% res. gelo", "resist_lightning": "+{}% res. raio",
          "resist_chaos": "+{}% res. caos", "spirit": "+{} de espírito", "life": "+{} de vida",
          "life_pct": "+{}% de vida", "mana_pct": "+{}% de mana", "passive": "{} pontos de passiva"}
# Texto que precisa aparecer na etapa para cada tipo (confere a coerência do Atos.json).
EXPECTED_TEXT = {"resist_fire": "+{}% de resistência a fogo", "resist_cold": "+{}% de resistência a gelo",
                 "resist_lightning": "+{}% de resistência a raio", "resist_chaos": "+{}% de resistência a caos",
                 "spirit": "+{} de espírito", "life": "+{} de vida máxima", "life_pct": "+{}% de vida máxima",
                 "mana_pct": "+{}% de mana máxima"}

# Plano B: reconhece o bônus pelo texto quando a etapa ainda é uma string simples.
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


def step_parts(step):
    title, separator, instruction = step_text(step).partition(" · ")
    return title, (instruction if separator else title)


def step_reward(step):
    """{"type", "value"} da recompensa da etapa, ou None."""
    if isinstance(step, dict):
        reward = step.get("reward")
        return reward if isinstance(reward, dict) and reward.get("type") in REWARD_TYPES else None
    for kind, pattern in PERMANENT:
        if match := pattern.search(step):
            if kind == "passive":
                return {"type": "passive", "value": 2}
            if kind == "resist":
                return {"type": ELEMENTS[match[2].lower()], "value": int(match[1])}
            return {"type": kind, "value": int(match[1])}
    return None


def reward_kind(step):
    """Tipo da recompensa permanente (sem contar as de escolha), ou None."""
    reward = step_reward(step)
    return reward["type"] if reward and reward["type"] != "choice" else None


def _strings(value):
    return [str(item) for item in value if isinstance(item, str)] if isinstance(value, list) else []


def character_state(progress, character):
    rewards = progress.get(character)
    extra = progress.get(CAMPAIGN_KEY)
    extra = extra.get(character) if isinstance(extra, dict) else None
    extra = extra if isinstance(extra, dict) else {}
    level = extra.get("level")
    return {"rewards": _strings(rewards), "areas": _strings(extra.get("areas")),
            "level": level if isinstance(level, int) and not isinstance(level, bool) else None}


def load_progress(text):
    """Progresso salvo. Texto vazio vira {}; JSON inválido levanta ValueError."""
    data = json.loads(text) if text and text.strip() else {}
    if not isinstance(data, dict):
        raise ValueError("progresso salvo não é um objeto JSON")
    return data


def dump_progress(progress):
    return json.dumps(progress, ensure_ascii=False, indent=2)


def quarantine(path, now=None):
    """Renomeia um progresso corrompido para não perdê-lo e devolve o caminho da cópia."""
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    target = path.with_name(f"{path.stem}.corrompido-{stamp}{path.suffix}")
    path.replace(target)
    return target


def update_state(progress, character, rewards_add=(), areas_add=(), toggle_reward=None,
                 toggle_area=None, level=None):
    """Devolve um progresso novo com as mudanças aplicadas ao personagem."""
    state = character_state(progress, character)
    rewards, areas = set(state["rewards"]), set(state["areas"])
    rewards.update(rewards_add)
    areas.update(areas_add)
    if toggle_reward:
        rewards.symmetric_difference_update({toggle_reward})
    if toggle_area:
        areas.symmetric_difference_update({toggle_area})
    result = dict(progress)
    result[character] = sorted(rewards)
    extra = progress.get(CAMPAIGN_KEY)
    extra = dict(extra) if isinstance(extra, dict) else {}
    extra[character] = {"areas": sorted(areas), "level": level if level is not None else state["level"]}
    result[CAMPAIGN_KEY] = extra
    return result


def act_index_by_name(guide, name):
    return next((index for index, act in enumerate(guide["acts"]) if act["name"] == name), None)


def act_index_of(guide, zone):
    act_by_name, _ = guide_indexes(guide)
    return act_index_by_name(guide, act_by_name.get(normalized(zone or "")))


def log_changes(guide, character, events):
    """(recompensas, áreas, nível, índice do ato detectado) dos eventos do log para o personagem.

    Eventos de outro personagem, sem dono ou que não existem neste guia são ignorados.
    """
    rewards, areas, level, detected = set(), set(), None, None
    for event in events:
        kind = event[0]
        if kind in ("zone", "act"):
            found = act_index_by_name(guide, event[2] if kind == "zone" else event[1])
            detected = detected if found is None else found
        elif kind == "visit" and event[2].casefold() == character:
            if key := visited_zone_key(guide, event[1]):
                areas.add(key)
        elif kind == "reward" and event[1].casefold() == character:
            name, index = event[2]
            found = act_index_by_name(guide, name)
            if found is not None and 0 <= index < len(guide["acts"][found]["steps"]):
                rewards.add(step_key(guide["version"], guide["acts"][found], index))
        elif kind == "level" and event[1].casefold() == character:
            level = event[2]
    return rewards, areas, level, detected


def find_zone(guide, zone):
    """(índice do ato, item da rota) da área, ou None se não estiver em nenhum "zones"."""
    key = normalized(zone or "")
    if not key:
        return None
    for index, act in enumerate(guide["acts"]):
        for item in act.get("zones", []):
            if normalized(item["name"]) == key:
                return index, item
    return None


def visited_zone_key(guide, zone):
    found = find_zone(guide, zone)
    if not found:
        return None
    index, item = found
    return zone_key(guide["version"], guide["acts"][index], item["name"])


def act_status(guide, act_index, state):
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
            "visited_any": any(zone_key(version, act, z["name"]) in areas for z in zones) or done_rewards > 0}


def current_act(guide, state, detected=None):
    reached = [index for index in range(len(guide["acts"])) if act_status(guide, index, state)["visited_any"]]
    candidates = reached + ([detected] if detected is not None else [])
    return max(candidates, default=0)


def missing_summary(guide, state):
    """Texto do topo: bônus permanentes que faltam em toda a campanha."""
    totals, count, choices = {}, 0, 0
    for index in range(len(guide["acts"])):
        for _, step in act_status(guide, index, state)["missing_rewards"]:
            reward = step_reward(step)
            if not reward:
                continue
            if reward["type"] == "choice":
                choices += 1
                continue
            count += 1
            totals[reward["type"]] = totals.get(reward["type"], 0) + int(reward.get("value") or 0)
    if not count and not choices:
        return "Nenhuma recompensa permanente pendente. Tudo coletado!"
    parts = [LABELS[kind].format(totals[kind]) for kind in LABELS if totals.get(kind)]
    text = ""
    if count:
        plural = "recompensa permanente" if count == 1 else "recompensas permanentes"
        text = f"{'Falta' if count == 1 else 'Faltam'} {count} {plural}: " + ", ".join(parts) + "."
    if choices:
        extra = "1 bônus de escolha pendente" if choices == 1 else f"{choices} bônus de escolha pendentes"
        text += (" " if text else "") + f"Também há {extra}."
    return text


def missing_report(guide, state, detected=None):
    """Lista por ato do que falta; recompensas de atos anteriores ao atual ficam em "behind"."""
    current = current_act(guide, state, detected)
    report = []
    for index in range(len(guide["acts"])):
        status = act_status(guide, index, state)
        status["behind"] = [(n, step) for n, step in status["missing_rewards"] if index < current]
        report.append(status)
    return current, report


def local_names(guide):
    """Nome normalizado em inglês → nome em português, só das áreas em que ele é diferente."""
    return {normalized(zone["name"]): zone["pt"]
            for act in guide.get("acts", []) for zone in act.get("zones", []) if zone.get("pt")}


def next_zone(guide, act_index, zone, state):
    """Posição da próxima área da rota: a primeira pendente depois da atual (ou do começo do ato)."""
    act = guide["acts"][act_index]
    zones = act.get("zones", [])
    position = next((n for n, z in enumerate(zones) if normalized(z["name"]) == normalized(zone)), -1)
    version, areas = guide["version"], set(state["areas"])
    pending = {name for _, step in act_status(guide, act_index, state)["missing_rewards"] for name in step_zones(step)}
    later = [(n, z) for n, z in enumerate(zones) if n > position]
    candidates = [n for n, z in later if zone_key(version, act, z["name"]) not in areas
                  and (not z.get("optional") or normalized(z["name"]) in pending)]
    if position >= 0:
        candidates = candidates or [n for n, z in later if not z.get("optional")]
    return candidates[0] if candidates else None


def compact_info(guide, zone, state):
    """(objetivo da área, próxima área, recompensas que faltam no ato) para o modo compacto.

    Funciona também em atos sem "zones": aí o ato vem do título das etapas e não há "próxima".
    """
    act_index = act_index_of(guide, zone)
    if act_index is None:
        return "Entre em uma área reconhecida para ver o objetivo.", "", None
    act = guide["acts"][act_index]
    status = act_status(guide, act_index, state)
    key = normalized(zone)
    zones = act.get("zones", [])
    position = next((n for n, z in enumerate(zones) if normalized(z["name"]) == key), None)
    objective = zones[position].get("objective", "") if position is not None else ""
    for _, step in status["missing_rewards"]:
        if key in step_zones(step):
            objective = step_parts(step)[1]
            break
    objective = objective or "Sem recompensa pendente reconhecida nesta área. Consulte a rota no guia."
    following = ""
    if position is not None:
        index = next_zone(guide, act_index, zone, state)
        following = zones[index]["name"] if index is not None else ""
    return objective, following, len(status["missing_rewards"])


def validate_guide(guide):
    """Problemas de formato do Atos.json (lista vazia = tudo certo)."""
    problems = []
    names = [act.get("name") for act in guide.get("acts", [])]
    if len(names) != len(set(names)):
        problems.append("nomes de ato repetidos")
    seen, logs = {}, set()
    for act in guide.get("acts", []):
        for zone in act.get("zones", []):
            key = normalized(zone.get("name", ""))
            if not key or not isinstance(zone.get("objective"), str) or not isinstance(zone.get("optional"), bool):
                problems.append(f"{act['name']}: área mal formada {zone}")
            if key in seen:
                problems.append(f"área repetida: {zone.get('name')} ({seen[key]} e {act['name']})")
            seen[key] = act["name"]
            if "pt" in zone:
                alias = normalized(zone["pt"]) if isinstance(zone["pt"], str) else ""
                if not alias or (alias != key and alias in seen):
                    problems.append(f"{act['name']}: nome em português vazio ou repetido {zone}")
                seen[alias] = act["name"]
        route = {normalized(zone.get("name", "")) for zone in act.get("zones", [])}
        for index, step in enumerate(act.get("steps", [])):
            where = f"{act['name']} etapa {index + 1}"
            text = step_text(step)
            if isinstance(step, dict) and isinstance(step.get("log"), str):
                for zone in step_zones(step):
                    if route and zone not in route:
                        problems.append(f"{where}: a área '{zone}' do 'log' não está em 'zones'")
                    if (zone, normalized(step["log"])) in logs:
                        problems.append(f"{where}: mesma área e mesmo 'log' de outra etapa")
                    logs.add((zone, normalized(step["log"])))
            if not text or " · " not in text:
                problems.append(f"{where}: texto sem 'Área · instrução'")
            if isinstance(step, str):
                if any(pattern.search(step) for _, pattern in PERMANENT):
                    problems.append(f"{where}: fala de bônus permanente mas não tem 'reward'")
                continue
            reward = step.get("reward")
            if not isinstance(reward, dict) or reward.get("type") not in REWARD_TYPES:
                problems.append(f"{where}: 'reward' ausente ou com tipo inválido")
                continue
            value = reward.get("value", 0)
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                problems.append(f"{where}: 'value' precisa ser inteiro")
                continue
            kind, folded = reward["type"], text.casefold()
            if kind in EXPECTED_TEXT and EXPECTED_TEXT[kind].format(value).casefold() not in folded:
                problems.append(f"{where}: texto não bate com {kind} {value}")
            if kind == "passive" and (value <= 0 or not re.search(r"passiva|pontos", folded)):
                problems.append(f"{where}: passiva sem pontos ou sem menção no texto")
            if kind == "choice" and "escolh" not in folded:
                problems.append(f"{where}: bônus de escolha sem 'escolha' no texto")
            if "log" in step and not isinstance(step["log"], str):
                problems.append(f"{where}: 'log' precisa ser texto")
    return problems


def localized_guide(guide, language):
    """Cópia do guia com rota, dicas, etapas e objetivos no idioma escolhido ("pt" é o original).

    As chaves do progresso não mudam: dependem só de versão, nome do ato e posição.
    """
    if language != "en":
        return guide
    guide = copy.deepcopy(guide)
    guide["notice"] = guide.get("notice_en", guide.get("notice", ""))
    for act in guide.get("acts", []):
        english = act.get("en") or {}
        for field in ("route", "tip", "route_steps"):
            if field in english:
                act[field] = english[field]
        texts = english.get("steps") or []
        for index, text in enumerate(texts[:len(act.get("steps", []))]):
            step = act["steps"][index]
            if isinstance(step, dict):
                step["text"] = text
            else:
                act["steps"][index] = text
        for zone in act.get("zones", []):
            zone["objective"] = zone.get("objective_en", zone.get("objective", ""))
    return guide
