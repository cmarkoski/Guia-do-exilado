"""Campaign route and per-character reward tracking."""
import ctypes
import json
import sys
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser

from Configuracao import data_file, resource, write_atomic
from LogCampanha import ACT_BY_NAME, CampaignLog, automatic_log, normalized

GUIDE = resource("Atos.json")
PROGRESS = data_file("Progresso_atos.json", "Craft_Guiado_Atos.json")
LOG_SETTINGS = data_file("Log_do_jogo.json", "Craft_Guiado_Log.json")

BG = "#171310"
PANEL = "#241c17"
EDGE = "#49382a"
TEXT = "#f1e5d0"
MUTED = "#c1ac96"
ACCENT = "#e1ae61"


HWND_TOPMOST = ctypes.c_void_p(-1)
SWP_KEEP = 0x0001 | 0x0002 | 0x0010  # SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE
GA_ROOT = 2
_pinned = []


def pin_on_top(window):
    """Registra uma janela que deve voltar para cima do jogo sempre que ele estiver em foco."""
    window.attributes("-topmost", True)
    if window not in _pinned:
        _pinned.append(window)


def reassert_topmost():
    """Recoloca as janelas registradas por cima do jogo, sem roubar o foco dele.

    O Tk marca a janela como "sempre visível" só uma vez. Quando o PoE2 em janela sem
    bordas recebe o foco, o Windows pode reordenar as janelas e o overlay some atrás.
    """
    if sys.platform != "win32":
        return
    user32 = ctypes.windll.user32
    user32.GetAncestor.restype = ctypes.c_void_p
    user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, ctypes.c_uint]
    for window in list(_pinned):
        try:
            if not window.winfo_exists():
                _pinned.remove(window)
                continue
            if window.state() != "normal":
                continue
            handle = user32.GetAncestor(ctypes.c_void_p(window.winfo_id()), GA_ROOT)
            if handle:
                user32.SetWindowPos(handle, HWND_TOPMOST, 0, 0, 0, 0, SWP_KEEP)
        except tk.TclError:
            _pinned.remove(window)


def show_on_top(window):
    pin_on_top(window)
    if window.state() in ("iconic", "withdrawn"):
        window.deiconify()
    window.lift()


def show_illustration(parent, filename):
    """Faixa ilustrada de ponta a ponta: a arte larga fica centralizada e cortada nas laterais."""
    wide = filename.replace(".png", "_larga.png")
    try:
        artwork = tk.PhotoImage(master=parent, file=str(resource(wide)))
    except tk.TclError:
        try:
            artwork = tk.PhotoImage(master=parent, file=str(resource(filename)))
        except tk.TclError:
            return
    banner = tk.Canvas(parent, height=artwork.height(), width=1, bg=PANEL, borderwidth=0, highlightthickness=0)
    picture = banner.create_image(0, 0, image=artwork, anchor="n")
    banner.artwork = artwork
    banner.bind("<Configure>", lambda event: banner.coords(picture, event.width // 2, 0))
    banner.pack(fill="x", pady=(0, 8))


def dark_titlebar(window):
    """Barra de título escura nas cores do programa (Windows 11; no 10, só o modo escuro)."""
    if sys.platform != "win32":
        return
    try:
        window.update_idletasks()
        dwm = ctypes.windll.dwmapi
        user32 = ctypes.windll.user32
        user32.GetAncestor.restype = ctypes.c_void_p
        user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        handle = ctypes.c_void_p(user32.GetAncestor(ctypes.c_void_p(window.winfo_id()), GA_ROOT))

        def colorref(hex_color):
            red, green, blue = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
            return ctypes.c_uint(red | green << 8 | blue << 16)

        for attribute, value in ((20, ctypes.c_int(1)), (19, ctypes.c_int(1)),  # modo escuro
                                 (35, colorref(PANEL)), (36, colorref(ACCENT)), (34, colorref(EDGE))):
            dwm.DwmSetWindowAttribute(handle, attribute, ctypes.byref(value), ctypes.sizeof(value))
    except (AttributeError, OSError, tk.TclError):
        pass


def step_key(version, act, index):
    return f"{version}|{act['name']}|{index + 1}"


def next_pending(items, marked):
    return next(((a, s) for a, s, key in items if key not in marked), None)


def compact_objective(acts, version, zone, marked):
    key = normalized(zone)
    act_index = ACT_BY_NAME.get(key)
    if act_index is None:
        return "Entre em uma área reconhecida para ver o objetivo."
    act = acts[act_index]
    for index, step in enumerate(act["steps"]):
        title, _, instruction = step.partition(" · ")
        if key in [normalized(label) for label in title.split(" / ")] and step_key(version, act, index) not in marked:
            return instruction or step
    if key == "freythorn":
        return "Recompensa coletada. Volte para Hunting Grounds."
    return f"{act['name']} · Sem recompensa pendente reconhecida nesta área. Consulte a rota no guia."


class Campaign:
    def __init__(self, root, guide, progress, navigation):
        self.root = root
        self.guide = guide
        self.acts = guide["acts"]
        self.progress = progress
        self.items = [(a, s, step_key(guide["version"], act, s))
                      for a, act in enumerate(self.acts) for s in range(len(act["steps"]))]
        self.position = (0, 0)
        self.reader = None
        self.detected_act = None
        self.timer = None
        self.mini = None
        try:
            settings = json.loads(LOG_SETTINGS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            settings = {}
        self.window = tk.Toplevel(root)
        self.window.title("Guia do Exilado · Campanha")
        self.window.geometry("1040x690")
        self.window.minsize(880, 570)
        self.window.configure(bg=BG)
        self.window.transient(root)
        pin_on_top(self.window)
        menu = tk.Frame(self.window, bg=PANEL, padx=15, pady=7)
        menu.pack(fill="x")
        self.button(menu, "‹ Voltar ao painel", self.return_to_panel).pack(side="left", padx=(0, 10))
        self.button(menu, "Modo compacto", self.show_compact).pack(side="right")
        for name, action in navigation:
            if name == "Guia de atos":
                self.button(menu, name, self.window.lift, True).pack(side="left", padx=2)
            else:
                self.button(menu, name, lambda callback=action: self.return_to_panel(callback)).pack(side="left", padx=2)
        top = tk.Frame(self.window, bg=BG, padx=20, pady=15)
        top.pack(fill="x")
        tk.Label(top, text="Campanha", font=("Georgia", 24, "bold"), bg=BG, fg=TEXT).pack(side="left")
        self.character = tk.StringVar(value=settings.get("character", "Meu personagem"))
        entry = tk.Entry(top, textvariable=self.character, width=23, bg=PANEL, fg=TEXT,
                         insertbackground=TEXT, relief="flat", highlightthickness=1,
                         highlightbackground=EDGE, highlightcolor=ACCENT)
        entry.pack(side="right", ipady=6)
        tk.Label(top, text="Personagem", bg=BG, fg=MUTED).pack(side="right", padx=10)
        tracking = tk.Frame(self.window, bg=BG, padx=20)
        tracking.pack(fill="x", pady=(0, 10))
        self.track_label = tk.Label(tracking, text="Procurando Client.txt…", bg=BG, fg=MUTED)
        self.track_label.pack(side="left")
        self.button(tracking, "Escolher Client.txt", self.choose_log).pack(side="right")
        self.follow = tk.BooleanVar(value=True)
        ttk.Checkbutton(tracking, text="Seguir área", variable=self.follow,
                        command=self.follow_current_zone).pack(side="right", padx=8)
        footer = tk.Frame(self.window, bg=BG, padx=20, pady=10)
        footer.pack(side="bottom", fill="x")
        tk.Label(footer, text=guide["version"], bg=BG, fg=MUTED).pack(side="left")
        for name, url in reversed(guide["sources"]):
            self.button(footer, name, lambda link=url: webbrowser.open(link)).pack(side="right", padx=3)
        illustration = tk.Frame(self.window, bg=BG, padx=20)
        illustration.pack(fill="x")
        show_illustration(illustration, "Arte_Campanha.png")
        body = tk.Frame(self.window, bg=BG, padx=20)
        body.pack(fill="both", expand=True)
        self.sidebar = tk.Frame(body, bg=PANEL, width=212)
        self.sidebar.pack(side="left", fill="y", padx=(0, 13))
        self.sidebar.pack_propagate(False)
        self.card = tk.Frame(body, bg=PANEL, padx=18, pady=15)
        self.card.pack(side="left", fill="both", expand=True)
        self.character.trace_add("write", self.resume)
        self.resume()
        self.window.protocol("WM_DELETE_WINDOW", self.return_to_panel)
        self.window.bind("<Escape>", lambda _event: self.return_to_panel())
        saved_log = Path(settings["path"]) if settings.get("path") else None
        self.start_log(saved_log if saved_log and saved_log.is_file() else automatic_log())
        self.timer = self.window.after(850, self.poll_log)

    def show_compact(self):
        if self.mini is None:
            self.mini = tk.Toplevel(self.root)
            self.mini.title("Guia do Exilado · Rota")
            self.mini.geometry(f"350x145+{max(0, self.window.winfo_screenwidth() - 390)}+65")
            self.mini.configure(bg=BG)
            pin_on_top(self.mini)
            self.mini.protocol("WM_DELETE_WINDOW", self.restore_full)
            row = tk.Frame(self.mini, bg=PANEL, padx=9, pady=5)
            row.pack(fill="x")
            self.mini_zone = tk.Label(row, bg=PANEL, fg=ACCENT, font=("Segoe UI", 10, "bold"))
            self.mini_zone.pack(side="left")
            full = self.button(row, "⤢", self.restore_full)
            full.configure(padx=7, pady=1, font=("Segoe UI", 11))
            full.pack(side="right")
            self.mini.attributes("-alpha", 0.92)
            self.mini_task = tk.Label(self.mini, bg=BG, fg=TEXT, justify="left", anchor="w", wraplength=319)
            self.mini_task.pack(fill="both", expand=True, padx=10, pady=5)
        self.window.withdraw()
        show_on_top(self.mini)
        self.mini.after_idle(self.refresh_compact)

    def restore_full(self):
        if self.mini:
            self.mini.withdraw()
        show_on_top(self.root)
        show_on_top(self.window)

    def refresh_compact(self):
        if not self.mini or not self.mini.winfo_viewable():
            return
        zone = self.reader.zone if self.reader else ""
        self.mini_zone.configure(text=zone or "Aguardando área")
        self.mini_task.configure(text=compact_objective(self.acts, self.guide["version"], zone, self.marked()))

    def return_to_panel(self, action=None):
        self.save_log_settings()
        if self.mini:
            self.mini.withdraw()
        self.window.withdraw()
        show_on_top(self.root)
        if action:
            action()

    def save_log_settings(self):
        if self.reader:
            try:
                write_atomic(LOG_SETTINGS, json.dumps({"path": str(self.reader.path),
                                                      "character": self.character.get()}, ensure_ascii=False))
            except OSError:
                pass

    def choose_log(self):
        path = filedialog.askopenfilename(parent=self.window, title="Escolher Client.txt do Path of Exile 2",
                                          filetypes=[("Log do jogo", "Client.txt"), ("Texto", "*.txt")])
        if path:
            self.start_log(Path(path))

    def start_log(self, path):
        if path is None:
            self.track_label.configure(text="Client.txt não encontrado. Escolha o arquivo do PoE2.")
            return
        try:
            self.reader = CampaignLog(path)
        except OSError:
            self.track_label.configure(text="Não foi possível ler o Client.txt.")
            return
        self.detected_act = ACT_BY_NAME.get(normalized(self.reader.zone))
        self.follow_current_zone()
        self.update_tracking()
        self.save_log_settings()

    def update_tracking(self):
        if self.reader:
            zone = self.reader.zone
            if zone.startswith("("):
                zone = ""
            text = f"Área atual: {zone}" if zone else "Acompanhando o log · aguardando área"
            self.track_label.configure(text=text)

    def follow_current_zone(self):
        if not self.reader or not self.follow.get() or self.detected_act is None:
            return
        act_index = self.detected_act
        if not 0 <= act_index < len(self.acts):
            return
        act = self.acts[act_index]
        marked = self.marked()
        zone = normalized(self.reader.zone)
        local = next((index for index, step in enumerate(act["steps"])
                      if zone and zone in [normalized(label) for label in step.partition(" · ")[0].split(" / ")]
                      and step_key(self.guide["version"], act, index) not in marked), None)
        missing = next((index for index in range(len(act["steps"]))
                        if step_key(self.guide["version"], act, index) not in marked), 0)
        self.select(act_index, local if local is not None else missing)

    def poll_log(self):
        if self.reader:
            try:
                events = self.reader.poll()
            except OSError:
                self.track_label.configure(text="Log indisponível · tentando reconectar")
            else:
                if self.key() == "meu personagem" and self.reader.character:
                    self.character.set(self.reader.character)
                additions = set()
                follow = False
                for event in events:
                    if event[0] == "zone":
                        if event[2] is not None:
                            self.detected_act, follow = event[2], True
                    elif event[0] == "act":
                        self.detected_act, follow = event[1], True
                    elif event[0] == "reward" and event[1].casefold() == self.key():
                        a, s = event[2]
                        additions.add(step_key(self.guide["version"], self.acts[a], s))
                if additions - self.marked():
                    self.save_marks(additions=additions)
                if follow:
                    self.follow_current_zone()
                self.update_tracking()
                self.refresh_compact()
        self.timer = self.window.after(850, self.poll_log)

    def button(self, parent, text, command, active=False):
        return tk.Button(parent, text=text, command=command, bg=ACCENT if active else EDGE,
                         fg=BG if active else TEXT, activebackground=ACCENT, activeforeground=BG,
                         relief="flat", bd=0, padx=10, pady=6, cursor="hand2")

    def key(self):
        return self.character.get().strip().casefold() or "meu personagem"

    def marked(self):
        return set(self.progress.get(self.key(), []))

    def resume(self, *_):
        self.position = next_pending(self.items, self.marked()) or self.items[-1][:2]
        self.render()

    def select(self, a, s):
        self.position = (a, s)
        self.render()

    def go_to_pending(self):
        pending = next_pending(self.items, self.marked())
        if pending:
            self.select(*pending)

    def toggle(self):
        a, s = self.position
        reward = step_key(self.guide["version"], self.acts[a], s)
        self.save_marks(toggle=reward)

    def save_marks(self, additions=(), toggle=None):
        try:
            current = json.loads(PROGRESS.read_text(encoding="utf-8")) if PROGRESS.exists() else {}
            marked = set(current.get(self.key(), []))
            marked.update(additions)
            if toggle:
                marked.symmetric_difference_update({toggle})
            current[self.key()] = sorted(marked)
            write_atomic(PROGRESS, json.dumps(current, ensure_ascii=False, indent=2))
        except (OSError, ValueError):
            messagebox.showwarning("Campanha", "Não foi possível salvar a marcação.", parent=self.window)
            return
        self.progress = current
        self.render()
        self.refresh_compact()

    def render(self):
        for frame in (self.sidebar, self.card):
            for child in frame.winfo_children():
                child.destroy()
        a, s = self.position
        act = self.acts[a]
        marked = self.marked()
        done = sum(key in marked for _, _, key in self.items)
        tk.Label(self.sidebar, text=f"Recompensas  {done}/{len(self.items)}", bg=PANEL, fg=ACCENT,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=12, pady=(15, 8))
        ttk.Progressbar(self.sidebar, maximum=len(self.items), value=done).pack(fill="x", padx=12, pady=(0, 10))
        for index, chapter in enumerate(self.acts):
            count = sum(step_key(self.guide["version"], chapter, n) in marked for n in range(len(chapter["steps"])))
            first = next((n for n in range(len(chapter["steps"]))
                          if step_key(self.guide["version"], chapter, n) not in marked), 0)
            self.button(self.sidebar, f"{chapter['name']}    {count}/{len(chapter['steps'])}",
                        lambda i=index, n=first: self.select(i, n), index == a).pack(fill="x", padx=12, pady=3)

        tk.Label(self.card, text=act["name"], bg=PANEL, fg=TEXT,
                 font=("Georgia", 22, "bold")).pack(anchor="w", pady=(0, 7))
        sections = tk.Frame(self.card, bg=PANEL)
        sections.pack(fill="both", expand=True)
        sections.columnconfigure(0, weight=1, uniform="section")
        sections.columnconfigure(1, weight=1, uniform="section")
        sections.rowconfigure(0, weight=1)

        route = tk.Frame(sections, bg=BG, padx=11, pady=9)
        route.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        tk.Label(route, text="Rota principal", bg=BG, fg=ACCENT,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 5))
        scroll = ttk.Scrollbar(route)
        scroll.pack(side="right", fill="y")
        path = tk.Text(route, width=1, height=8, bg=BG, fg=TEXT, wrap="word",
                       relief="flat", highlightthickness=0, yscrollcommand=scroll.set,
                       font=("Segoe UI", 10), padx=2)
        scroll.configure(command=path.yview)
        path.pack(side="left", fill="both", expand=True)
        for index, line in enumerate(act.get("route_steps", [act["route"]]), 1):
            path.insert("end", f"{index}. {line}\n\n")
        path.insert("end", act["tip"])
        path.configure(state="disabled")

        checklist = tk.Frame(sections, bg=BG, padx=11, pady=9)
        checklist.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        act_done = sum(step_key(self.guide["version"], act, index) in marked for index in range(len(act["steps"])))
        tk.Label(checklist, text=f"Recompensas do ato · {act_done}/{len(act['steps'])}",
                 bg=BG, fg=ACCENT, font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 5))
        for index, line in enumerate(act["steps"]):
            label, _, instruction = line.partition(" · ")
            if sum(other.startswith(label + " · ") for other in act["steps"]) > 1:
                label += " · " + instruction.split(".", 1)[0]
            collected = step_key(self.guide["version"], act, index) in marked
            prefix = "✓" if collected else "○"
            button = self.button(checklist, f"{prefix}  {label}", lambda n=index: self.select(a, n), index == s)
            button.configure(anchor="w", justify="left", wraplength=210, pady=4)
            button.pack(fill="x", pady=2)

        stop = tk.Frame(self.card, bg=PANEL)
        stop.pack(fill="x", pady=(9, 0))
        completed = step_key(self.guide["version"], act, s) in marked
        title, separator, instruction = act["steps"][s].partition(" · ")
        tk.Label(stop, text=title + ("  ·  Coletada" if completed else "  ·  Pendente"),
                 bg=PANEL, fg=ACCENT, font=("Segoe UI", 11, "bold")).pack(anchor="w")
        detail = tk.Label(stop, text=instruction if separator else title, wraplength=615, justify="left",
                          bg=PANEL, fg=TEXT)
        detail.pack(fill="x", anchor="w", pady=(2, 6))
        detail.configure(anchor="w")
        detail.bind("<Configure>", lambda event: detail.configure(wraplength=max(200, event.width - 4)))
        actions = tk.Frame(stop, bg=PANEL)
        actions.pack(fill="x")
        self.button(actions, "Desmarcar" if completed else "Marcar como coletada",
                    self.toggle, not completed).pack(side="left")
        pending_button = self.button(actions, "Ir à próxima pendente", self.go_to_pending)
        pending_button.pack(side="left", padx=6)
        if next_pending(self.items, marked) is None:
            pending_button.configure(state="disabled")


def open_campaign(root, navigation=()):
    existing = getattr(root, "campaign", None)
    if existing and existing.window.winfo_exists():
        existing.restore_full()
        return
    try:
        guide = json.loads(GUIDE.read_text(encoding="utf-8"))
        progress = json.loads(PROGRESS.read_text(encoding="utf-8")) if PROGRESS.exists() else {}
    except (OSError, ValueError):
        messagebox.showerror("Guia de atos", "Não consegui abrir o guia ou o progresso salvo.", parent=root)
        return
    root.campaign = Campaign(root, guide, progress, navigation)
