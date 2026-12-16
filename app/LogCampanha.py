"""Local, forward-only reader of PoE2 campaign events.

Os nomes das áreas e os textos de recompensa vêm do Atos.json (campos "zones", título dos
"steps" e "log"), então um ato novo só precisa ser acrescentado lá.
"""
import json
import os
from pathlib import Path
import re
import unicodedata

from Configuracao import resource

SYSTEM = re.compile(r"\[INFO Client \d+\] : (.+)$")
SCENE = re.compile(r"\[(?:DEBUG|INFO) Client \d+\] \[SCENE\] Set Source \[([^\]]+)\]")
# Inglês e português ("gagasw (Templário) chegou no nível 2": linha real, mas do PoE 1 — conferir no PoE 2).
# O nome não aceita espaço nem ":" para que uma fala no chat não se passe pelo aviso do jogo.
LEVEL = re.compile(r"([^\s:]+) \(([^()]+)\) (?:is now level|chegou (?:no|ao) nível) (\d+)")
MARKUP = re.compile(r"^(?:<<set:\w+>>)+")  # gênero das palavras, no começo das mensagens em português
AREA = re.compile(r'\[DEBUG Client \d+\] Generating level \d+ area "(G\d+)(?:_\w+)?"')
# Início de uma execução do jogo. Linha conhecida do Path of Exile, ainda não confirmada no PoE2 1.0.
GAME_START = re.compile(r"\d{4}/\d\d/\d\d \d\d:\d\d:\d\d \*{5} LOG FILE OPENING \*{5}")
# Cenas provisórias da tela de carregamento, a cada troca de área: não são áreas nem saída do personagem.
LOADING_SCENE = re.compile(r"\(null\)|(?:Act|Ato) \d+")
# Prefixo interno da área gerada → nome do ato no Atos.json. G1–G4 vêm da campanha atual;
# G5 e G6 são a suposição para os Atos 5 e 6 da 1.0 — conferir no Client.txt da 1.0.
# Prefixo desconhecido não gera evento.
ACT_CODES = {"G1": "Ato 1", "G2": "Ato 2", "G3": "Ato 3", "G4": "Ato 4", "G5": "Ato 5", "G6": "Ato 6"}


def normalized(text):
    text = re.sub(r"\[(?:[^\[\]|]+\|)?([^\[\]]+)\]", r"\1", text)
    text = unicodedata.normalize("NFKD", text.replace("’", "'").casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"^the ", "", " ".join(text.strip(" .+").split()))


def step_text(step):
    """Texto de uma etapa do guia: string simples ou objeto {"text", "reward", "log"}."""
    return step.get("text", "") if isinstance(step, dict) else str(step)


def step_zones(step):
    """Áreas do título da etapa ("Kedge Bay / Journey's End · ...")."""
    title = step_text(step).partition(" · ")[0]
    return [normalized(label) for label in title.split(" / ") if label.strip()]


def guide_indexes(guide):
    """(área → nome do ato, (área, texto do log) → (nome do ato, posição da etapa)).

    As áreas vêm de "zones" e, como reserva para atos sem "zones", do título das etapas.
    """
    act_by_name, rewards = {}, {}
    for act in guide.get("acts", []):
        for zone in act.get("zones", []):
            act_by_name.setdefault(normalized(zone["name"]), act["name"])
        for index, step in enumerate(act.get("steps", [])):
            for zone in step_zones(step):
                act_by_name.setdefault(zone, act["name"])
                if isinstance(step, dict) and step.get("log"):
                    rewards[(zone, normalized(step["log"]))] = (act["name"], index)
    return act_by_name, rewards


def zone_aliases(guide):
    """Nome em português (campo "pt") → nome em inglês, usado no resto do programa."""
    return {normalized(zone["pt"]): zone["name"]
            for act in guide.get("acts", []) for zone in act.get("zones", []) if zone.get("pt")}


def _default_guide():
    try:
        return json.loads(resource("Atos.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"acts": []}


ACT_BY_NAME, REWARD_BY_TEXT = guide_indexes(_default_guide())
ZONE_ALIASES = zone_aliases(_default_guide())


# Pastas do cliente avulso da GGG (o instalador atual usa o sufixo "- poe2_production").
STANDALONE_FOLDERS = ("Path of Exile 2", "Path of Exile 2 - poe2_production")
GAME_WINDOW = "Path of Exile 2"


def running_game_folder():
    """Pasta do PoE2 aberto agora, achada pela janela do jogo (funciona em qualquer disco).

    Só consulta o caminho do executável do processo; não lê nem altera nada no jogo.
    """
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        user32.FindWindowW.restype = wintypes.HWND
        window = user32.FindWindowW(None, GAME_WINDOW)
        if not window:
            return None
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(window, ctypes.byref(pid))
        kernel32.OpenProcess.restype = wintypes.HANDLE
        process = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not process:
            return None
        try:
            buffer = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(len(buffer))
            if not kernel32.QueryFullProcessImageNameW(process, 0, buffer, ctypes.byref(size)):
                return None
            return Path(buffer.value).parent
        finally:
            kernel32.CloseHandle(process)
    except (AttributeError, OSError, ValueError):
        return None


def automatic_log():
    roots = {Path(value) for key in ("ProgramFiles", "ProgramFiles(x86)") if (value := os.environ.get(key))}
    steam = {root / "Steam" for root in roots}
    if os.name == "nt":
        import winreg
        for hive, key in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
                          (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam")):
            try:
                with winreg.OpenKey(hive, key) as registry:
                    for label in ("SteamPath", "InstallPath"):
                        try:
                            steam.add(Path(winreg.QueryValueEx(registry, label)[0]))
                        except OSError:
                            pass
            except OSError:
                pass
    candidates = {root / "Grinding Gear Games" / folder / "logs" / "Client.txt"
                  for root in roots for folder in STANDALONE_FOLDERS}
    if running := running_game_folder():
        candidates.add(running / "logs" / "Client.txt")
    for root in steam:
        libraries = {root}
        try:
            vdf = (root / "steamapps" / "libraryfolders.vdf").read_text(encoding="utf-8")
            libraries.update(Path(value.replace("\\\\", "\\")) for value in re.findall(r'"path"\s+"([^"]+)"', vdf))
        except (OSError, UnicodeError):
            pass
        candidates.update(lib / "steamapps" / "common" / "Path of Exile 2" / "logs" / "Client.txt" for lib in libraries)
    found = []
    for candidate in candidates:
        try:
            found.append((candidate.stat().st_mtime, candidate))
        except OSError:
            pass
    return max(found, default=(0, None))[1]


class CampaignLog:
    """Lê o Client.txt e devolve eventos.

    Eventos: ("zone", área, nome do ato ou None, dono), ("visit", área, dono), ("act", nome do ato),
    ("reward", personagem, (nome do ato, posição da etapa)) e ("level", personagem, nível).
    "visit" só sai com dono confirmado desde o último login: pela linha "Character name is …"
    ou por um aviso de nível com o mesmo nome do personagem escolhido na janela (expected), que
    também substitui um dono anterior.
    O dono vale até a abertura do jogo, o login, a cena "(unknown)" ou a troca do arquivo de log;
    áreas ainda sem dono são descartadas junto. "(null)" e "Act N"/"Ato N" são ignorados.
    Limite: ao trocar de personagem sem nenhum desses sinais, o anterior continua dono até a
    confirmação do novo.
    """
    act_by_name = ACT_BY_NAME
    reward_by_text = REWARD_BY_TEXT
    aliases = ZONE_ALIASES

    def __init__(self, path, guide=None, processed=None, expected=""):
        if guide is not None:
            self.act_by_name, self.reward_by_text = guide_indexes(guide)
            self.aliases = zone_aliases(guide)
        self.path = Path(path)
        self.expected = expected
        self.zone = ""
        self.portuguese = False  # o jogo está mostrando os nomes das áreas em português
        self.character = ""
        self.waiting = []
        self.released = []
        self.backlog = []
        with self.path.open("rb") as source:
            state = os.fstat(source.fileno())
            self.identity = state.st_dev, state.st_ino
            skip = 0
            if processed and list(processed.get("identity") or ()) == list(self.identity):
                saved = processed.get("offset")
                if isinstance(saved, int) and 0 <= saved <= state.st_size:
                    skip = saved
            self.offset = max(0, state.st_size - 128_000)
            source.seek(self.offset)
            if self.offset:
                source.readline()
            data = source.read(128_000)
            complete = data.rfind(b"\n") + 1
            position = source.tell() - len(data)
            self.offset = position + complete
        for raw in data[:complete].split(b"\n")[:-1]:
            line_start, position = position, position + len(raw) + 1
            events = self.parse_all(raw.decode("utf-8", "replace").rstrip("\r"))
            if line_start >= skip:
                self.backlog.extend(events)

    def processed(self):
        """Posição já lida, para salvar e não reaplicar o mesmo trecho na próxima abertura."""
        return {"identity": list(self.identity), "offset": self.offset}

    def forget_character(self):
        self.character = ""
        self.waiting = []

    def confirm(self, name):
        self.character = name
        self.released.extend(("visit", zone, name) for zone in self.waiting)
        self.waiting = []

    def entered(self, zone):
        if english := self.aliases.get(normalized(zone)):
            zone, self.portuguese = english, True
        elif zone in self.aliases.values():
            self.portuguese = False
        self.zone = zone
        if self.character:
            self.released.append(("visit", zone, self.character))
        else:
            self.waiting.append(zone)
        return "zone", zone, self.act_by_name.get(normalized(zone)), self.character

    def parse_all(self, line):
        event = self.parse(line)
        events = ([event] if event else []) + self.released
        self.released = []
        return events

    def parse(self, line):
        if GAME_START.match(line):
            self.zone = ""
            self.forget_character()
            return None
        if scene := SCENE.search(line):
            if LOADING_SCENE.fullmatch(scene[1]):
                return None
            if scene[1].startswith("("):
                self.zone = scene[1]
                self.forget_character()
                return None
            return self.entered(scene[1])
        if area := AREA.search(line):
            self.zone = ""
            act = ACT_CODES.get(area[1])
            return ("act", act) if act else None
        if re.search(r"\[INFO Client \d+\] login:", line):
            self.zone = ""
            self.forget_character()
            return None
        if not (system := SYSTEM.search(line)):
            return None
        msg = MARKUP.sub("", system[1])
        if match := re.fullmatch(r"Character name is (.+?) in league .+", msg, re.I):
            self.confirm(match[1])
        elif match := re.fullmatch(r"(?:You have entered|Você entrou em:?) (.+?)\.?$", msg, re.I):
            return self.entered(match[1])
        elif match := LEVEL.fullmatch(msg):
            name = match[1]
            chosen = self.expected.strip().casefold()
            if name.casefold() == chosen and self.character.casefold() != chosen:
                self.confirm(name)
            return "level", name, int(match[3])
        elif match := re.fullmatch(r"(?:(.+?) has received |You have received )(.+)", msg, re.I):
            reward = self.reward_by_text.get((normalized(self.zone), normalized(match[2])))
            recipient = match[1] or self.character
            if reward and recipient:
                return "reward", recipient, reward
        return None

    def poll(self):
        events = []
        with self.path.open("rb") as source:
            state = os.fstat(source.fileno())
            identity = state.st_dev, state.st_ino
            if identity != self.identity or state.st_size < self.offset:
                self.identity = identity
                self.offset = 0
                self.zone = ""
                self.forget_character()
            source.seek(self.offset)
            data = source.read(256_000)
            complete = data.rfind(b"\n") + 1
            self.offset += complete
        for line in data[:complete].decode("utf-8", "replace").splitlines():
            events.extend(self.parse_all(line))
        return events
