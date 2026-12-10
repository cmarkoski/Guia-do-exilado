"""Painel "Guia da build": resumo, equipamentos com preço e Trade, habilidades e textos do guia."""
import logging
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk

from Campanha import ACCENT, BG, EDGE, MUTED, PANEL, TEXT, fit_window
from Comparar import piece_lines
from Idioma import show_affix
from Mercado import DEFAULT_MARGIN, piece_trade_link
from Preferencias import load_preference, save_preference
from Perfis import headline, price_total, summary_cards, summary_note

log = logging.getLogger("overlay")
WARN = "#f1bb75"
RARITY = {"unique": "Único", "rare": "Raro", "magic": "Mágico", "normal": "Normal"}


class BuildPanel:
    def __init__(self, root, name, profile, worker, market, league, league_choices, request_leagues,
                 trade_catalog=lambda: {}, load_trade_catalog=lambda: None):
        self.trade_catalog = trade_catalog
        self.margin = tk.StringVar(master=root, value=f"{load_preference('margem_trade', DEFAULT_MARGIN):g}")
        self.load_trade_catalog = load_trade_catalog
        self.root = root
        self.profile = profile
        self.worker = worker
        self.market = market
        self.league = league
        self.league_choices = league_choices
        self.price_labels = {}
        self.future = None
        self.future_league = None
        self.wrapped = []
        self.scrolled = 0
        request_leagues()
        window = self.window = tk.Toplevel(root)
        window.title(name)
        fit_window(window, 640, 720)
        window.minsize(520, 420)
        window.transient(root)
        window.configure(bg=BG)
        self.canvas = tk.Canvas(window, bg=BG, highlightthickness=0, yscrollincrement=24)
        scroll = ttk.Scrollbar(window, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body = tk.Frame(self.canvas, bg=BG, padx=16, pady=14)
        body_window = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.resize(body_window, e.width))
        self.body.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.header(name)
        self.cards()
        self.equipment()
        self.slot_targets()
        self.skills()
        self.guide_texts()
        self.bind_scroll(self.canvas)
        self.load_prices()

    # ---- blocos visuais -------------------------------------------------------------
    def section(self, title, note=""):
        tk.Label(self.body, text=title, bg=BG, fg=ACCENT, font=("Georgia", 14, "bold"),
                 anchor="w").pack(fill="x", pady=(16, 2))
        if note:
            self.muted(self.body, note).pack(fill="x", pady=(0, 4))

    def wrap(self, label, inset=0):
        """Registra um rótulo para acompanhar a largura da janela (inset = espaço ao lado)."""
        self.wrapped.append((label, inset))
        return label

    def resize(self, body_window, width):
        self.canvas.itemconfigure(body_window, width=width)
        for label, inset in self.wrapped:
            label.configure(wraplength=max(180, width - 60 - inset))

    def muted(self, parent, text, background=BG, inset=0):
        return self.wrap(tk.Label(parent, text=text, bg=background, fg=MUTED, font=("Segoe UI", 9),
                                  justify="left", anchor="w", wraplength=560), inset)

    @staticmethod
    def card(parent):
        return tk.Frame(parent, bg=PANEL, highlightbackground=EDGE, highlightthickness=1, padx=11, pady=8)

    def header(self, name):
        self.wrap(tk.Label(self.body, text=name, bg=BG, fg=TEXT, font=("Georgia", 19, "bold"), justify="left",
                           anchor="w", wraplength=560)).pack(fill="x")
        line = headline(self.profile)
        if line:
            self.wrap(tk.Label(self.body, text=line, bg=BG, fg=ACCENT, font=("Segoe UI", 11, "bold"),
                               anchor="w", justify="left", wraplength=560)).pack(fill="x", pady=(2, 0))
        if self.profile.get("source"):
            ttk.Button(self.body, text="Abrir referência",
                       command=lambda: webbrowser.open(self.profile["source"])).pack(anchor="w", pady=(8, 0))

    def cards(self):
        cards = summary_cards(self.profile.get("summary"))
        note = summary_note(self.profile)
        if note:
            self.muted(self.body, note).pack(fill="x", pady=(10, 0))
        if not cards:
            if not note and (self.profile.get("pieces") or self.profile.get("skills")):
                self.muted(self.body, "Sem resumo de atributos. Reimporte a build pelo código ou link do PoB2 "
                                      "para ver vida, resistências e DPS.").pack(fill="x", pady=(12, 0))
            return
        grid = tk.Frame(self.body, bg=BG)
        grid.pack(fill="x", pady=(14, 0))
        grid.columnconfigure((0, 1), weight=1, uniform="cards")
        for index, (title, rows) in enumerate(cards):
            box = self.card(grid)
            box.grid(row=index // 2, column=index % 2, sticky="nsew",
                     padx=(0, 4) if index % 2 == 0 else (4, 0), pady=4)
            tk.Label(box, text=title, bg=PANEL, fg=ACCENT, font=("Georgia", 11, "bold"),
                     anchor="w").pack(fill="x", pady=(0, 4))
            for label, value, warn in rows:
                row = tk.Frame(box, bg=PANEL)
                row.pack(fill="x")
                tk.Label(row, text=label, bg=PANEL, fg=MUTED, font=("Segoe UI", 10)).pack(side="left")
                tk.Label(row, text=value, bg=PANEL, fg=WARN if warn else TEXT,
                         font=("Segoe UI", 11, "bold")).pack(side="right")
            if title == "Resistências" and any(warn for _, _, warn in rows):
                tk.Label(box, text="Em laranja: abaixo de 75%.", bg=PANEL, fg=MUTED, font=("Segoe UI", 9),
                         anchor="w").pack(fill="x", pady=(4, 0))

    def equipment(self):
        pieces = self.profile.get("pieces") or []
        if not pieces:
            return
        self.section("Equipamentos", "Preço de únicos pelo poe.ninja (referência, não anúncio). "
                                     "Procurar no Trade abre o site oficial na liga escolhida.")
        bar = tk.Frame(self.body, bg=BG)
        bar.pack(fill="x", pady=(2, 6))
        tk.Label(bar, text="Liga", bg=BG, fg=TEXT, font=("Segoe UI", 10)).pack(side="left")
        picker = ttk.Combobox(bar, textvariable=self.league, state="readonly", width=20,
                              values=self.league_choices(),
                              postcommand=lambda: picker.configure(values=self.league_choices()))
        picker.pack(side="left", padx=6)
        picker.bind("<<ComboboxSelected>>", lambda _event: self.load_prices())
        ttk.Button(bar, text="Atualizar preços", command=self.load_prices).pack(side="left")
        margin_bar = tk.Frame(self.body, bg=BG)
        margin_bar.pack(fill="x", pady=(0, 6))
        tk.Label(margin_bar, text="No Trade, aceitar rolls até", bg=BG, fg=TEXT,
                 font=("Segoe UI", 10)).pack(side="left")
        ttk.Spinbox(margin_bar, from_=0, to=50, increment=5, width=4, textvariable=self.margin,
                    command=self.save_margin).pack(side="left", padx=6)
        tk.Label(margin_bar, text="% abaixo da build (ex.: 10% em +45 de fogo aceita de 40 para cima)",
                 bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(side="left")
        self.total = self.wrap(tk.Label(self.body, text="", bg=BG, fg=TEXT, font=("Segoe UI", 10, "bold"),
                                        anchor="w", justify="left", wraplength=560))
        self.total.pack(fill="x", pady=(0, 6))
        for piece in pieces:
            box = self.card(self.body)
            box.pack(fill="x", pady=3)
            right = tk.Frame(box, bg=PANEL)
            right.pack(side="right", anchor="n", padx=(8, 0))
            ttk.Button(right, text="Procurar no Trade",
                       command=lambda chosen=piece: self.open_trade(chosen)).pack(anchor="e")
            left = tk.Frame(box, bg=PANEL)
            left.pack(side="left", fill="x", expand=True)
            rarity = RARITY.get(piece.get("rarity"), "")
            tk.Label(left, text=" · ".join(filter(None, (piece.get("slot"), rarity))), bg=PANEL, fg=MUTED,
                     font=("Segoe UI", 9), anchor="w").pack(fill="x")
            self.wrap(tk.Label(left, text=piece.get("name", ""), bg=PANEL,
                               fg=WARN if piece.get("rarity") == "unique" else TEXT,
                               font=("Segoe UI", 11, "bold"), anchor="w", justify="left", wraplength=360),
                      200).pack(fill="x")
            if piece.get("base") and piece.get("base") != piece.get("name"):
                tk.Label(left, text=piece["base"], bg=PANEL, fg=TEXT, font=("Segoe UI", 10),
                         anchor="w").pack(fill="x")
            for affix in (piece.get("affixes") or [])[:6]:
                self.muted(left, "• " + show_affix(affix), PANEL, 200).pack(fill="x")
            if piece.get("rarity") == "unique":
                price = tk.Label(right, text="", bg=PANEL, fg=ACCENT, font=("Segoe UI", 10, "bold"))
                price.pack(anchor="e", pady=(6, 0))
                self.price_labels.setdefault(piece.get("name", ""), []).append(price)

    def slot_targets(self):
        slots = self.profile.get("slots") or {}
        if not slots:
            return
        self.section("Metas por tipo de item")
        for category, targets in slots.items():
            box = self.card(self.body)
            box.pack(fill="x", pady=3)
            tk.Label(box, text=category.replace("|", " / "), bg=PANEL, fg=TEXT,
                     font=("Segoe UI", 10, "bold"), anchor="w").pack(fill="x")
            self.muted(box, " · ".join(targets), PANEL, 24).pack(fill="x")

    def skills(self):
        for skill_set in self.profile.get("skills") or []:
            self.section("Habilidades · " + skill_set["name"])
            for group in skill_set["groups"]:
                box = self.card(self.body)
                box.pack(fill="x", pady=3)
                actives = [gem["name"] for gem in group.get("active", [])] or [group["name"]]
                self.wrap(tk.Label(box, text=" + ".join(actives), bg=PANEL, fg=TEXT, font=("Segoe UI", 11, "bold"),
                                   anchor="w", justify="left", wraplength=540), 24).pack(fill="x")
                supports = [gem["name"] for gem in group.get("supports", [])] if "active" in group \
                    else group.get("gems", [])[1:]
                if supports:
                    self.muted(box, "Suportes: " + ", ".join(supports), PANEL, 24).pack(fill="x")

    def guide_texts(self):
        guide = self.profile.get("guide") or []
        if not guide:
            return
        self.section("Guia")
        for paragraph in guide:
            self.wrap(tk.Label(self.body, text=paragraph, bg=BG, fg=TEXT, font=("Segoe UI", 10), justify="left",
                               anchor="w", wraplength=560)).pack(fill="x", pady=(0, 6))

    def bind_scroll(self, widget):
        widget.bind("<MouseWheel>", self.scroll)
        for child in widget.winfo_children():
            self.bind_scroll(child)

    def scroll(self, event):
        # Touchpads mandam muitos deltas menores que 120: acumula e rola uma linha a cada 40.
        self.scrolled += event.delta
        steps = int(self.scrolled / 40)
        self.scrolled -= steps * 40
        if steps:
            self.canvas.yview_scroll(-steps, "units")
        return "break"

    # ---- preço e Trade ---------------------------------------------------------------
    def open_trade(self, piece):
        league = self.league.get().strip()
        if not league:
            messagebox.showinfo("Procurar no Trade", "Escolha a liga antes de pesquisar.", parent=self.window)
            return
        self.save_margin()
        catalog = self.trade_catalog()
        if catalog is None:  # catálogo de afixos do Trade ainda não baixado: pede e espera um pouco
            self.load_trade_catalog()
            self.wait_catalog(piece, league, tries=25)
            return
        webbrowser.open(piece_trade_link(piece, league, piece_lines(piece), catalog, self.margin_value()))

    def wait_catalog(self, piece, league, tries):
        if not self.window.winfo_exists():
            return
        catalog = self.trade_catalog()
        if catalog is None and tries > 0:
            self.window.after(400, self.wait_catalog, piece, league, tries - 1)
            return
        webbrowser.open(piece_trade_link(piece, league, piece_lines(piece), catalog or {}, self.margin_value()))

    def margin_value(self):
        try:
            return min(max(float(str(self.margin.get()).replace(",", ".")), 0), 50)
        except (ValueError, tk.TclError):
            return DEFAULT_MARGIN

    def save_margin(self):
        save_preference("margem_trade", self.margin_value())

    def set_prices(self, text):
        for labels in self.price_labels.values():
            for label in labels:
                label.configure(text=text)

    def load_prices(self):
        if not self.price_labels or self.future is not None:
            return
        league = self.league.get().strip()
        if not league:
            self.set_prices("")
            self.total.configure(text="Escolha a liga para ver o preço dos únicos.")
            return
        self.set_prices("consultando…")
        self.total.configure(text="Consultando poe.ninja…")
        self.future_league = league
        self.future = self.worker.submit(self.market.unique_prices, self.profile.get("pieces") or [], league)
        self.root.after(250, self.poll_prices)

    def poll_prices(self):
        if not self.window.winfo_exists():
            return
        if not self.future.done():
            self.root.after(250, self.poll_prices)
            return
        future, self.future = self.future, None
        if self.future_league != self.league.get().strip():
            self.load_prices()  # a liga mudou durante a consulta: o resultado é de outra liga
            return
        try:
            prices = future.result()
        except ValueError as error:
            self.set_prices("—")
            self.total.configure(text=str(error))
            return
        except Exception:
            log.exception("Falha ao consultar preços da build")
            self.set_prices("—")
            self.total.configure(text="Mercado indisponível. Confira a liga e a conexão.")
            return
        for name, labels in self.price_labels.items():
            value, unit = prices.get(name, (None, ""))
            for label in labels:
                label.configure(text=f"~{value:.3g} {unit}" if value else "sem cotação")
        total = price_total(list(prices.values()))
        missing = sum(value is None for value, _ in prices.values())
        if total:
            amount, unit, count = total
            text = f"Total aproximado dos únicos: ~{amount:.3g} {unit} ({count} cotado(s))"
            if missing:
                text += f" · {missing} sem cotação"
            self.total.configure(text=text + ". Raros dependem dos afixos: confira no Trade.")
        else:
            self.total.configure(text="Sem cotação dos únicos nesta liga.")
