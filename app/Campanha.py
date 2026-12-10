"""Campaign route and per-character reward tracking."""
import ctypes
import json
import logging
import re
import sys
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser

from Configuracao import data_file, resource, write_atomic
from LogCampanha import CampaignLog, automatic_log, normalized
from Idioma import current_language
from Progresso import (DEFAULT_CHARACTER, act_index_of, act_status, character_state, compact_info, dump_progress,
                       load_progress, local_names, log_changes, missing_report, missing_summary, next_zone, quarantine,
                       localized_guide, reward_kind, step_key, step_parts, step_zones, update_state, zone_key)

log = logging.getLogger("campanha")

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


SW_SHOWNOACTIVATE = 4


def show_without_focus(window):
    """Mostra a janela sem tirar o foco do jogo.

    O deiconify do Tk ativa a janela; com o PoE2 em tela cheia isso minimiza o jogo.
    No Windows usamos ShowWindow(SW_SHOWNOACTIVATE), que só exibe.
    """
    if sys.platform == "win32":
        try:
            user32 = ctypes.windll.user32
            user32.GetAncestor.restype = ctypes.c_void_p
            user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            if window.state() == "withdrawn":
                window.wm_state("iconic")  # cria a janela sem mostrar; o ShowWindow abaixo exibe
            handle = user32.GetAncestor(ctypes.c_void_p(window.winfo_id()), GA_ROOT)
            if handle:
                user32.ShowWindow(ctypes.c_void_p(handle), SW_SHOWNOACTIVATE)
                window.update()  # deixa o Tk processar a mudança de estado vinda do Windows
                if window.state() == "normal":
                    return
        except (AttributeError, OSError, tk.TclError):
            pass
    window.deiconify()


def show_on_top(window):
    pin_on_top(window)
    if window.state() in ("iconic", "withdrawn"):
        show_without_focus(window)
    reassert_topmost()


def fit_window(window, width, height, x=None, y=None):
    """Abre a janela no tamanho pedido, sem passar da barra de tarefas em telas baixas (ex.: 1366x768)."""
    scale = max(1.0, window.winfo_fpixels("1i") / 96)  # em telas com zoom, a barra também é maior
    free_height = window.winfo_screenheight() - int(84 * scale)  # barra de tarefas + barra de título
    height = min(height, free_height)
    place = "" if x is None else f"+{x}+{max(0, min(y, free_height - height))}"
    window.geometry(f"{min(width, window.winfo_screenwidth())}x{height}{place}")


def desktop_area(window):
    """(esquerda, topo, direita, base) de todos os monitores juntos."""
    if sys.platform == "win32":
        metric = ctypes.windll.user32.GetSystemMetrics
        left, top, width, height = (metric(index) for index in (76, 77, 78, 79))
        if width and height:
            return left, top, left + width, top + height
    return 0, 0, window.winfo_screenwidth(), window.winfo_screenheight()


def saved_position(value, area, width, height):
    """Posição salva, se ainda couber nos monitores ligados; senão None."""
    if not (isinstance(value, list) and len(value) == 2 and all(type(number) is int for number in value)):
        return None
    left, top, right, bottom = area
    x, y = value
    return (x, y) if left - 10 <= x <= right - width and top - 10 <= y <= bottom - height else None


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
    return banner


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


def read_progress(fallback):
    """(progresso salvo, None); se o arquivo estiver corrompido, (fallback, caminho da cópia guardada)."""
    if not PROGRESS.exists():
        return {}, None
    try:
        return load_progress(PROGRESS.read_text(encoding="utf-8")), None
    except ValueError:
        copy = quarantine(PROGRESS)
        log.exception("Progresso corrompido; cópia guardada em %s", copy)
        return fallback, copy


def next_pending(items, marked):
    return next(((a, s) for a, s, key in items if key not in marked), None)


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
        self.view = "rota"
        try:
            settings = json.loads(LOG_SETTINGS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            settings = {}
        self.processed = settings.get("processed")  # trecho do log já aplicado
        self.compact_at = settings.get("compact")  # onde o usuário deixou o modo compacto
        self.compact_timer = None
        self.last_zone = ""
        self.portuguese_names = local_names(guide)
        self.language = current_language()
        self.route_text = None
        self.route_shown = None
        self.unsaved = []  # eventos do log que ainda não foram gravados no progresso
        self.save_failed = False
        self.window = tk.Toplevel(root)
        self.window.title("Guia do Exilado · Campanha")
        fit_window(self.window, 1040, 800)
        self.window.minsize(880, 640)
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
        self.level_label = tk.Label(top, text="", bg=BG, fg=ACCENT, font=("Segoe UI", 10, "bold"))
        self.level_label.pack(side="right", padx=(0, 4))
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
        banner = show_illustration(illustration, "Arte_Campanha.png")
        body = tk.Frame(self.window, bg=BG, padx=20)
        body.pack(fill="both", expand=True)
        self.sidebar = tk.Frame(body, bg=PANEL, width=212)
        self.sidebar.pack(side="left", fill="y", padx=(0, 13))
        self.sidebar.pack_propagate(False)
        self.card = tk.Frame(body, bg=PANEL, padx=18, pady=15)
        self.card.pack(side="left", fill="both", expand=True)
        if banner:
            # Em janela baixa, a arte dá lugar às recompensas e aos botões.
            def toggle_art(event):
                if event.widget is self.window:
                    if event.height < 780 and illustration.winfo_manager():
                        illustration.pack_forget()
                    elif event.height >= 780 and not illustration.winfo_manager():
                        illustration.pack(fill="x", before=body)
            self.window.bind("<Configure>", toggle_art, add="+")
        self.character.trace_add("write", self.character_changed)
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
            place = saved_position(self.compact_at, desktop_area(self.mini), 350, 175)
            # À direita, abaixo do minimapa, e sem cobrir o painel principal (que abre à esquerda).
            x, y = place or (max(0, self.mini.winfo_screenwidth() - 374), int(self.mini.winfo_screenheight() * 0.42))
            self.mini.geometry(f"350x175+{x}+{y}")
            self.mini.bind("<Configure>", self.compact_moved)
            self.mini.configure(bg=BG)
            pin_on_top(self.mini)
            self.mini.protocol("WM_DELETE_WINDOW", self.restore_full)
            row = tk.Frame(self.mini, bg=PANEL, padx=9, pady=5)
            row.pack(fill="x")
            full = self.button(row, "⤢", self.restore_full)
            full.configure(padx=7, pady=1, font=("Segoe UI", 11))
            full.pack(side="right")
            self.mini_zone = tk.Label(row, bg=PANEL, fg=ACCENT, font=("Segoe UI", 10, "bold"),
                                      justify="left", anchor="w", wraplength=275)
            self.mini_zone.pack(side="left")
            self.mini_next = tk.Label(self.mini, bg=BG, fg=MUTED, justify="left", anchor="w", wraplength=330)
            self.mini_next.pack(side="bottom", fill="x", padx=10, pady=(0, 6))
            self.mini_task = tk.Label(self.mini, bg=BG, fg=TEXT, justify="left", anchor="nw", wraplength=330,
                                      font=("Segoe UI", 11))
            self.mini_task.pack(fill="both", expand=True, padx=10, pady=5)
        self.window.withdraw()
        self.root.withdraw()  # durante o jogo fica só o compacto; ⤢ ou fechar traz tudo de volta
        show_on_top(self.mini)
        self.mini.after_idle(self.refresh_compact)

    def compact_moved(self, event):
        if event.widget is self.mini and self.mini.winfo_viewable():
            if self.compact_timer:
                self.mini.after_cancel(self.compact_timer)
            self.compact_timer = self.mini.after(600, self.remember_compact)

    def remember_compact(self):
        self.compact_timer = None
        place = re.search(r"\+(-?\d+)\+(-?\d+)$", self.mini.geometry())
        if place and self.mini.state() == "normal" and [int(place[1]), int(place[2])] != self.compact_at:
            self.compact_at = [int(place[1]), int(place[2])]
            self.save_log_settings()

    def zone_label(self, name):
        """Nome da área com o nome em português ao lado, quando o jogo usa outro."""
        local = self.portuguese_names.get(normalized(name))
        return f"{name} ({local})" if local and self.language == "pt" else name

    def game_name(self, name):
        """Nome da área no idioma em que o jogo está."""
        if self.reader and self.reader.portuguese:
            return self.portuguese_names.get(normalized(name), name)
        return name

    def current_zone(self):
        """Área atual; durante o carregamento, a última conhecida."""
        zone = self.reader.zone if self.reader else ""
        if zone and not zone.startswith("("):
            self.last_zone = zone
        return self.last_zone

    def restore_full(self):
        if self.mini:
            self.mini.withdraw()
        show_on_top(self.root)
        show_on_top(self.window)

    def refresh_compact(self):
        if not self.mini or not self.mini.winfo_viewable():
            return
        zone = self.current_zone()
        act_index = act_index_of(self.guide, zone)
        act = f"{self.acts[act_index]['name']} · " if act_index is not None else ""
        self.mini_zone.configure(text=act + self.game_name(zone) if zone else "Aguardando área")
        objective, following, left = compact_info(self.guide, zone, self.state())
        self.mini_task.configure(text=objective)
        parts = [f"Próxima: {self.game_name(following)}"] if following else []
        if left is not None:
            parts.append("Recompensas do ato completas" if not left else
                         f"Falta{'' if left == 1 else 'm'} {left} recompensa{'' if left == 1 else 's'} no ato")
        self.mini_next.configure(text="  ·  ".join(parts))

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
            # A posição do compacto vai junto: é o mesmo arquivo de preferências da campanha.
            # O ponto de leitura só avança com tudo gravado e com personagem definido; senão o
            # trecho é relido na próxima abertura.
            if not self.unsaved and self.key() != DEFAULT_CHARACTER:
                self.processed = self.reader.processed()
            try:
                write_atomic(LOG_SETTINGS, json.dumps({"path": str(self.reader.path),
                                                      "character": self.character.get(),
                                                      "processed": self.processed,
                                                      "compact": self.compact_at}, ensure_ascii=False))
            except OSError:
                log.exception("Não foi possível salvar %s", LOG_SETTINGS)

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
            self.reader = CampaignLog(path, self.guide, self.processed, self.character.get())
        except OSError:
            self.track_label.configure(text="Não foi possível ler o Client.txt.")
            return
        self.fill_character()
        backlog, self.reader.backlog = self.reader.backlog, []
        self.handle_events(backlog, follow=False)
        self.detected_act = act_index_of(self.guide, self.reader.zone)
        self.follow_current_zone()
        self.update_tracking()
        self.save_log_settings()

    def fill_character(self):
        """Sem nome escolhido na janela, usa o personagem confirmado pelo log."""
        if self.key() == DEFAULT_CHARACTER and self.reader.character:
            self.character.set(self.reader.character)

    def character_changed(self, *_):
        if self.reader:
            self.reader.expected = self.character.get()
        self.resume()

    def update_tracking(self):
        if self.save_failed:
            self.track_label.configure(text="Não foi possível salvar o progresso · tentando de novo")
        elif self.reader:
            zone = self.reader.zone
            if zone.startswith("("):
                zone = ""
            text = f"Área atual: {self.zone_label(zone)}" if zone else "Acompanhando o log · aguardando área"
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
                      if zone and zone in step_zones(step)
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
                self.fill_character()
                if events or self.unsaved:
                    self.handle_events(events)
                    self.save_log_settings()
                self.update_tracking()
                self.refresh_compact()
        self.timer = self.window.after(850, self.poll_log)

    def handle_events(self, events, follow=True):
        """Aplica os eventos do log ao personagem escolhido: área visitada, recompensa e nível."""
        rewards, areas, level, detected = log_changes(self.guide, self.key(), self.unsaved + events)
        state = self.state()
        saved = True
        if rewards - set(state["rewards"]) or areas - set(state["areas"]) or (level and level != state["level"]):
            saved = self.save_marks(additions=rewards, areas=areas, level=level, automatic=True)
        # Se a gravação falhou, os eventos deste personagem voltam na próxima leitura.
        self.unsaved = [] if saved else [event for event in self.unsaved + events
                                         if event[0] in ("visit", "reward", "level")]
        self.save_failed = not saved
        if detected is not None:
            self.detected_act = detected
            if follow:
                self.follow_current_zone()

    def button(self, parent, text, command, active=False):
        return tk.Button(parent, text=text, command=command, bg=ACCENT if active else EDGE,
                         fg=BG if active else TEXT, activebackground=ACCENT, activeforeground=BG,
                         relief="flat", bd=0, padx=10, pady=6, cursor="hand2")

    def key(self):
        return self.character.get().strip().casefold() or DEFAULT_CHARACTER

    def state(self):
        return character_state(self.progress, self.key())

    def marked(self):
        return set(self.state()["rewards"])

    def resume(self, *_):
        self.position = next_pending(self.items, self.marked()) or self.items[-1][:2]
        self.render()

    def select(self, a, s):
        self.position = (a, s)
        self.view = "rota"
        self.render()

    def show_missing(self):
        self.view = "falta"
        self.render()

    def go_to_pending(self):
        pending = next_pending(self.items, self.marked())
        if pending:
            self.select(*pending)

    def toggle(self):
        a, s = self.position
        reward = step_key(self.guide["version"], self.acts[a], s)
        self.save_marks(toggle=reward)

    def save_marks(self, additions=(), toggle=None, areas=(), toggle_area=None, level=None, automatic=False):
        """Grava as marcações. Nas automáticas (do log) a falha não abre janela por cima do jogo."""
        try:
            current, _ = read_progress(self.progress)
            current = update_state(current, self.key(), rewards_add=additions, areas_add=areas,
                                   toggle_reward=toggle, toggle_area=toggle_area, level=level)
            write_atomic(PROGRESS, dump_progress(current))
        except OSError:
            if not automatic:
                log.exception("Não foi possível salvar %s", PROGRESS)
                messagebox.showwarning("Campanha", "Não foi possível salvar a marcação.", parent=self.window)
            elif not self.save_failed:  # uma vez só: a gravação é repetida a cada leitura do log
                log.exception("Não foi possível salvar %s", PROGRESS)
            return False
        self.progress = current
        self.render()
        self.refresh_compact()
        return True

    def set_language(self, language):
        """Troca o idioma do guia sem fechar a janela (progresso e log continuam)."""
        try:
            original = json.loads(GUIDE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            log.exception("Não foi possível recarregar o guia")
            return
        self.guide = localized_guide(original, language)
        self.acts = self.guide["acts"]
        self.language = language
        if self.window.winfo_exists():
            self.render()
        if self.mini and self.mini.winfo_exists():
            self.refresh_compact()

    def render(self):
        scrolled = self.route_text.index("@0,0") if self.route_text else None
        self.route_text = None
        for frame in (self.sidebar, self.card):
            for child in frame.winfo_children():
                child.destroy()
        state = self.state()
        level = state["level"]
        self.level_label.configure(text=f"Nível {level}" if level else "")
        statuses = [act_status(self.guide, index, state) for index in range(len(self.acts))]
        done = sum(status["done"] for status in statuses)
        total = sum(status["total"] for status in statuses)
        tk.Label(self.sidebar, text=f"Progresso  {done}/{total}", bg=PANEL, fg=ACCENT,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=12, pady=(15, 8))
        ttk.Progressbar(self.sidebar, maximum=max(1, total), value=done).pack(fill="x", padx=12, pady=(0, 10))
        self.button(self.sidebar, "O que falta", self.show_missing,
                    self.view == "falta").pack(fill="x", padx=12, pady=(0, 8))
        marked = set(state["rewards"])
        for index, (chapter, status) in enumerate(zip(self.acts, statuses)):
            first = next((n for n in range(len(chapter["steps"]))
                          if step_key(self.guide["version"], chapter, n) not in marked), 0)
            chapter_button = self.button(self.sidebar, f"{chapter['name']}    {status['done']}/{status['total']}",
                                         lambda i=index, n=first: self.select(i, n),
                                         self.view == "rota" and index == self.position[0])
            chapter_button.configure(pady=4)
            chapter_button.pack(fill="x", padx=12, pady=2)
        if self.view == "falta":
            self.render_missing(state)
        else:
            self.render_route(state, scrolled)

    def clickable(self, text_widget, tag, command):
        text_widget.tag_bind(tag, "<Button-1>", lambda _event: command())
        text_widget.tag_bind(tag, "<Enter>", lambda _event: text_widget.configure(cursor="hand2"))
        text_widget.tag_bind(tag, "<Leave>", lambda _event: text_widget.configure(cursor=""))

    def scrolled_text(self, parent, height=8):
        scroll = ttk.Scrollbar(parent)
        scroll.pack(side="right", fill="y")
        text = tk.Text(parent, width=1, height=height, bg=BG, fg=TEXT, wrap="word", cursor="",
                       relief="flat", highlightthickness=0, yscrollcommand=scroll.set,
                       font=("Segoe UI", 10), padx=2)
        scroll.configure(command=text.yview)
        text.pack(side="left", fill="both", expand=True)
        text.tag_configure("done", foreground=MUTED)
        text.tag_configure("muted", foreground=MUTED)
        text.tag_configure("indent", lmargin1=22, lmargin2=22)
        text.tag_configure("title", foreground=ACCENT, font=("Segoe UI", 10, "bold"))
        text.tag_configure("head", foreground=TEXT, font=("Georgia", 13, "bold"))
        text.tag_configure("permanent", foreground=ACCENT, font=("Segoe UI", 10, "bold"))
        text.tag_configure("behind", foreground=BG, background=ACCENT, font=("Segoe UI", 10, "bold"))
        return text

    def render_route(self, state, scrolled=None):
        a, s = self.position
        act = self.acts[a]
        marked = set(state["rewards"])
        visited = set(state["areas"])
        version = self.guide["version"]
        tk.Label(self.card, text=act["name"], bg=PANEL, fg=TEXT,
                 font=("Georgia", 22, "bold")).pack(anchor="w", pady=(0, 7))
        # O bloco da recompensa escolhida reserva o espaço primeiro: os botões nunca ficam cortados.
        stop = tk.Frame(self.card, bg=PANEL)
        stop.pack(side="bottom", fill="x", pady=(9, 0))
        sections = tk.Frame(self.card, bg=PANEL)
        sections.pack(fill="both", expand=True)
        sections.columnconfigure(0, weight=1, uniform="section")
        sections.columnconfigure(1, weight=1, uniform="section")
        sections.rowconfigure(0, weight=1)

        route = tk.Frame(sections, bg=BG, padx=11, pady=9)
        route.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        zones = act.get("zones", [])
        required = [zone for zone in zones if not zone.get("optional")]
        seen = sum(zone_key(version, act, zone["name"]) in visited for zone in required)
        heading = f"Rota principal · áreas {seen}/{len(required)}" if zones else "Rota principal"
        tk.Label(route, text=heading, bg=BG, fg=ACCENT,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 5))
        path = self.scrolled_text(route, height=5)
        current = normalized(self.current_zone())
        here = next((n for n, zone in enumerate(zones) if normalized(zone["name"]) == current), None)
        following = next_zone(self.guide, a, current, state) if zones else None
        for number, zone in enumerate(zones):
            path.mark_set(f"area{number}", "end-1c")
            path.mark_gravity(f"area{number}", "left")
            key = zone_key(version, act, zone["name"])
            tag = f"zone{number}"
            been = key in visited
            optional = "  (opcional)" if zone.get("optional") else ""
            place = "  ◄ você está aqui" if number == here else "  ◄ próxima" if number == following else ""
            path.insert("end", f"{'✓' if been else '○'}  {self.zone_label(zone['name'])}{optional}{place}\n",
                        (tag, "title" if place or not been else "done"))
            path.insert("end", f"{zone.get('objective', '')}\n", (tag, "done" if been else "muted", "indent"))
            self.clickable(path, tag, lambda item=key: self.save_marks(toggle_area=item))
        if zones:
            path.insert("end", "Clique numa área para marcar ou desmarcar a visita.\n\n", "muted")
        for index, line in enumerate(act.get("route_steps", [act["route"]]), 1):
            path.insert("end", f"{index}. {line}\n\n")
        path.insert("end", act["tip"])
        path.configure(state="disabled")
        # A rota abre na área atual (ou na próxima); as visitadas ficam acima, na rolagem.
        # Marcar um item não mexe na rolagem.
        shown = (a, current)
        start = here if here is not None else following
        if shown == self.route_shown and scrolled is not None:
            top = scrolled
        else:
            top = f"area{start}" if start is not None else "1.0"
        path.yview(top)

        def settle(_event):  # só depois de receber a largura real as linhas quebram no lugar certo
            path.unbind("<Configure>")
            path.after_idle(lambda: path.winfo_exists() and path.yview(top))
        path.bind("<Configure>", settle)
        self.route_text, self.route_shown = path, shown

        checklist = tk.Frame(sections, bg=BG, padx=11, pady=9)
        checklist.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        act_done = sum(step_key(version, act, index) in marked for index in range(len(act["steps"])))
        tk.Label(checklist, text=f"Recompensas do ato · {act_done}/{len(act['steps'])}",
                 bg=BG, fg=ACCENT, font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 5))
        for index, line in enumerate(act["steps"]):
            label, instruction = step_parts(line)
            repeated = label
            label = self.zone_label(label)
            if sum(step_parts(other)[0] == repeated for other in act["steps"]) > 1:
                label += " · " + instruction.split(".", 1)[0]
            collected = step_key(version, act, index) in marked
            prefix = "✓" if collected else "○"
            button = self.button(checklist, f"{prefix}  {label}", lambda n=index: self.select(a, n), index == s)
            button.configure(anchor="w", justify="left", wraplength=300, pady=3)
            button.pack(fill="x", pady=1)

        completed = step_key(version, act, s) in marked
        title, instruction = step_parts(act["steps"][s])
        tk.Label(stop, text=self.zone_label(title) + ("  ·  Coletada" if completed else "  ·  Pendente"),
                 bg=PANEL, fg=ACCENT, font=("Segoe UI", 11, "bold")).pack(anchor="w")
        detail = tk.Label(stop, text=instruction, wraplength=615, justify="left", bg=PANEL, fg=TEXT)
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

    def render_missing(self, state):
        version = self.guide["version"]
        current, report = missing_report(self.guide, state, self.detected_act)
        tk.Label(self.card, text="O que falta", bg=PANEL, fg=TEXT,
                 font=("Georgia", 22, "bold")).pack(anchor="w", pady=(0, 4))
        summary = tk.Label(self.card, text=missing_summary(self.guide, state), bg=PANEL, fg=ACCENT,
                           font=("Segoe UI", 11, "bold"), justify="left", anchor="w", wraplength=615)
        summary.pack(fill="x", pady=(0, 2))
        summary.bind("<Configure>", lambda event: summary.configure(wraplength=max(200, event.width - 4)))
        tk.Label(self.card, text=f"Você está em: {self.acts[current]['name']}  ·  "
                                 "clique num item para marcá-lo como feito.",
                 bg=PANEL, fg=MUTED, anchor="w").pack(fill="x", pady=(0, 7))
        frame = tk.Frame(self.card, bg=BG, padx=11, pady=9)
        frame.pack(fill="both", expand=True)
        text = self.scrolled_text(frame, height=6)

        def reward_line(act_index, number, step, tags, prefix=""):
            act = self.acts[act_index]
            key = step_key(version, act, number)
            tag = f"r{act_index}_{number}"
            title, instruction = step_parts(step)
            text.insert("end", f"{prefix}◆ {self.zone_label(title)}", (tag, *tags))
            text.insert("end", f" · {instruction}\n", (tag,))
            self.clickable(text, tag, lambda item=key: self.save_marks(toggle=item))

        behind = [(index, number, step) for index, status in enumerate(report) for number, step in status["behind"]]
        if behind:
            text.insert("end", "Ficou para trás\n", "head")
            for act_index, number, step in behind:
                reward_line(act_index, number, step, ("behind",), f"{self.acts[act_index]['name']} · ")
            text.insert("end", "\n")
        for act_index, status in enumerate(report):
            text.insert("end", f"{status['name']}  ", "head")
            bar = ttk.Progressbar(text, maximum=max(1, status["total"]), value=status["done"], length=180)
            text.window_create("end", window=bar)
            text.insert("end", f"  {status['done']}/{status['total']}\n", "muted")
            if not status["missing_rewards"] and not [z for z in status["missing_zones"] if not z.get("optional")]:
                text.insert("end", "✓ Tudo feito neste ato.\n\n", "done")
                continue
            for number, step in status["missing_rewards"]:
                late = act_index < current
                kind = ("behind",) if late else (("permanent",) if reward_kind(step) else ())
                reward_line(act_index, number, step, kind)
            for number, zone in enumerate(status["missing_zones"]):
                key = zone_key(version, self.acts[act_index], zone["name"])
                tag = f"z{act_index}_{number}"
                optional = " (opcional)" if zone.get("optional") else ""
                text.insert("end", f"○ {self.zone_label(zone['name'])}{optional}", (tag, "title"))
                text.insert("end", f" · {zone.get('objective', '')}\n", (tag, "muted"))
                self.clickable(text, tag, lambda item=key: self.save_marks(toggle_area=item))
            text.insert("end", "\n")
        text.configure(state="disabled")


def open_campaign(root, navigation=()):
    existing = getattr(root, "campaign", None)
    if existing and existing.window.winfo_exists():
        existing.restore_full()
        return
    try:
        guide = localized_guide(json.loads(GUIDE.read_text(encoding="utf-8")), current_language())
        progress, damaged = read_progress({})
    except (OSError, ValueError):
        log.exception("Não foi possível abrir a campanha")
        messagebox.showerror("Guia de atos", "Não consegui abrir o guia ou o progresso salvo.", parent=root)
        return
    if damaged:
        messagebox.showwarning("Guia de atos", "O progresso salvo estava corrompido e não pôde ser lido. "
                               f"Guardei uma cópia em {damaged.name} e abri um progresso vazio.", parent=root)
    root.campaign = Campaign(root, guide, progress, navigation)
