"""Local, forward-only reader of PoE2 campaign events."""
import os
from pathlib import Path
import re
import unicodedata

SYSTEM = re.compile(r"\[INFO Client \d+\] : (.+)$")
SCENE = re.compile(r"\[(?:DEBUG|INFO) Client \d+\] \[SCENE\] Set Source \[([^\]]+)\]")
# Só o texto em inglês: o formato da mensagem no cliente em português não foi confirmado.
# O nome não aceita espaço nem ":" para que uma fala no chat não se passe pelo aviso do jogo.
LEVEL = re.compile(r"([^\s:]+) \(([^()]+)\) is now level (\d+)")
AREA = re.compile(r'\[DEBUG Client \d+\] Generating level \d+ area "(G[1-4](?:_[\w]+)?)"')
ACT_AREAS = (
    "Riverbank|Clearfell|Clearfell Encampment|Mud Burrow|Grelwood|Red Vale|Grim Tangle|Cemetery of the Eternals|Mausoleum of the Praetor|Tomb of the Consort|Hunting Grounds|Freythorn|Ogham Farmlands|Ogham Village|Manor Ramparts|Ogham Manor",
    "Vastiri Outskirts|Ardura Caravan|Mawdun Quarry|Mawdun Mine|Traitor's Passage|Halani Gates|Keth|Bone Pits|Mastodon Badlands|Buried Shrines|Valley of the Titans|Titan Grotto|Deshar|Spires of Deshar|Dreadnought|Dreadnought Vanguard",
    "Sandswept Marsh|Jungle Ruins|Ziggurat Encampment|Venom Crypts|Azak Bog|Chimeral Wetlands|Jiquani's Machinarium|Jiquani's Sanctum|Aggorat|Black Chambers|Matlan Waterways",
    "Kingsmarch|Isle of Kin|Kedge Bay|Journey's End|Abandoned Prison|Eye of Hinekora|Halls of the Dead|Arastas|Ngakanu|Heart of the Tribe|Volcanic Warrens|Whakapanu Island",
    "Refuge|Scorched Farmlands|Stones of Serle|Blackwood|Holten|Holten Estate|Wolvenhold",
    "Khari Bazaar|Khari Crossing|Pools of Khatal|Sel Khari Sanctuary|Galai Gates|Qimah|Qimah Reservoir",
    "Glade|Ashen Forest|Kriar Village|Glacial Tarn|Howling Caves|Kriar Peaks|Etched Ravine|Cuachic Vault",
)

# Exact reward text is paired with the zone so identical bonuses in another act
# cannot mark the wrong step. Town turn-ins with ambiguous text stay manual.
REWARDS = {
    ("Clearfell", "+10% to Cold Resistance"): (0, 0),
    ("Hunting Grounds", "2 Passive Skill Points"): (0, 1),
    ("Freythorn", "+30 to Spirit"): (0, 2),
    ("Ogham Manor", "+20 to maximum Life"): (0, 5),
    ("Keth", "2 Passive Skill Points"): (1, 1),
    ("Spires of Deshar", "+10% to Lightning Resistance"): (1, 4),
    ("Jungle Ruins", "2 Passive Skill Points"): (2, 0),
    ("Azak Bog", "+30 to Spirit"): (2, 2),
    ("Jiquani's Machinarium", "+10% to Fire Resistance"): (2, 3),
    ("Aggorat", "2 Passive Skill Points"): (2, 5),
    ("Isle of Kin", "+10% to Lightning Resistance"): (3, 0),
    ("Journey's End", "2 Passive Skill Points"): (3, 1),
    ("Eye of Hinekora", "5% increased maximum Mana"): (3, 3),
    ("Halls of the Dead", "2 Passive Skill Points"): (3, 4),
    ("Wolvenhold", "2 Passive Skill Points"): (4, 0),
    ("Khari Crossing", "2 Passive Skill Points"): (5, 0),
    ("Khari Crossing", "5% increased maximum Life"): (5, 1),
    ("Kriar Village", "+40 to Spirit"): (6, 0),
}


def normalized(text):
    text = re.sub(r"\[(?:[^\[\]|]+\|)?([^\[\]]+)\]", r"\1", text)
    text = unicodedata.normalize("NFKD", text.replace("’", "'").casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"^the ", "", " ".join(text.strip(" .+").split()))


ACT_BY_NAME = {normalized(zone): act for act, zones in enumerate(ACT_AREAS) for zone in zones.split("|")}
REWARD_BY_TEXT = {(normalized(zone), normalized(text)): step for (zone, text), step in REWARDS.items()}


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
    candidates = {root / "Grinding Gear Games" / "Path of Exile 2" / "logs" / "Client.txt" for root in roots}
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
    def __init__(self, path):
        self.path = Path(path)
        self.zone = ""
        self.character = ""
        self.backlog = []
        with self.path.open("rb") as source:
            state = os.fstat(source.fileno())
            self.identity = state.st_dev, state.st_ino
            self.offset = max(0, state.st_size - 128_000)
            source.seek(self.offset)
            if self.offset:
                source.readline()
            data = source.read(128_000)
            complete = data.rfind(b"\n") + 1
            self.offset = source.tell() - len(data) + complete
        for line in data[:complete].decode("utf-8", "replace").splitlines():
            if event := self.parse(line):
                self.backlog.append(event)

    def parse(self, line):
        if scene := SCENE.search(line):
            self.zone = scene[1]
            if self.zone.startswith("("):
                self.character = ""
                return None
            return "zone", self.zone, ACT_BY_NAME.get(normalized(self.zone)), self.character
        if area := AREA.search(line):
            self.zone = ""
            return "act", int(area[1][1]) - 1
        if re.search(r"\[INFO Client \d+\] login:", line):
            self.character = self.zone = ""
            return None
        if not (system := SYSTEM.search(line)):
            return None
        msg = system[1]
        if match := re.fullmatch(r"Character name is (.+?) in league .+", msg, re.I):
            self.character = match[1]
        elif match := re.fullmatch(r"(?:You have entered|Você entrou em) (.+?)\.?$", msg, re.I):
            self.zone = match[1]
            return "zone", self.zone, ACT_BY_NAME.get(normalized(self.zone)), self.character
        elif match := LEVEL.fullmatch(msg):
            return "level", match[1], int(match[3])
        elif match := re.fullmatch(r"(?:(.+?) has received |You have received )(.+)", msg, re.I):
            reward = REWARD_BY_TEXT.get((normalized(self.zone), normalized(match[2])))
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
                self.zone = self.character = ""
            source.seek(self.offset)
            data = source.read(256_000)
            complete = data.rfind(b"\n") + 1
            self.offset += complete
        for line in data[:complete].decode("utf-8", "replace").splitlines():
            if event := self.parse(line):
                events.append(event)
        return events
