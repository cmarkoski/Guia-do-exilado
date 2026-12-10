import ctypes
import json
import logging
import os
import re
import tkinter as tk
import traceback
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from Atualizacao import can_update, download, latest_release, start_installer
from Campanha import (ACCENT, BG, EDGE, MUTED, PANEL, TEXT, dark_titlebar, desktop_area, fit_window, open_campaign, pin_on_top,
                      reassert_topmost, saved_position, show_illustration, show_on_top)
from Configuracao import (CONTACT, DISPLAY_NAME, THIRD_PARTY_NOTICE, VERSION, data_file, resource,
                          setup_logging, write_atomic)
from Comparar import upgrade_report
from ImportarBuild import MAX_BYTES, build_link, download_build, import_build, mod_signature
from Icones import CurrencyIcons
from Idioma import LANGUAGES, current_language, show_affix
from Itens import ABYSS_OMENS, compare_affixes, craft_identity, same_craft, matches, normalize, read_item, recommendation, roll_gap, slot_targets
from Mercado import Market, item_names, listing_summary, read_trade_catalog, stashsage_price, supported_filters, trade_bounds, trade_link, weapon_filters
from PainelBuild import BuildPanel
from Preferencias import load_preference, save_preference
from Perfis import add_imported, delete_profile, rename_profile
from PlanejarCraft import OPERATIONS, budget_summary, evaluate, metadata
from Skills import SkillCards

log = logging.getLogger("overlay")
PROFILE_PATH = resource("Builds.json")
CUSTOM_PATH = data_file("Builds_personalizadas.json", "Craft_Guiado_Builds.json")
MANUAL = "Manual"


def load_profiles():
    built_in = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    custom = json.loads(CUSTOM_PATH.read_text(encoding="utf-8")) if CUSTOM_PATH.exists() else {}
    return built_in, custom


def apply_theme(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=BG, foreground=TEXT, font=("Segoe UI", 10))
    style.configure("TFrame", background=BG)
    style.configure("Card.TFrame", background=PANEL)
    style.configure("TLabel", background=BG)
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("Nav.TLabel", background=PANEL, foreground=ACCENT, font=("Segoe UI", 10, "bold"))
    style.configure("Item.TLabel", background=PANEL, foreground=TEXT, font=("Segoe UI", 17, "bold"))
    style.configure("ItemDetail.TLabel", background=PANEL, foreground=MUTED)
    style.configure("Nav.TButton", background=PANEL, bordercolor=PANEL, lightcolor=PANEL,
                    darkcolor=PANEL, anchor="w", padding=(11, 8))
    style.configure("Selected.Nav.TButton", background=ACCENT, foreground=BG, bordercolor=ACCENT,
                    lightcolor=ACCENT, darkcolor=ACCENT)
    style.configure("Card.TLabel", background=PANEL, foreground=TEXT)
    style.configure("Section.TLabel", background=PANEL, foreground=ACCENT,
                    font=("Segoe UI", 10, "bold"))
    style.configure("TButton", background=EDGE, foreground=TEXT, bordercolor=EDGE,
                    lightcolor=EDGE, darkcolor=EDGE, padding=(9, 5))
    style.map("TButton", background=[("active", ACCENT)], foreground=[("active", BG)])
    style.configure("Accent.TButton", background=ACCENT, foreground=BG,
                    bordercolor=ACCENT, lightcolor=ACCENT, darkcolor=ACCENT)
    style.configure("TEntry", fieldbackground=PANEL, insertcolor=TEXT, bordercolor=EDGE,
                    lightcolor=PANEL, darkcolor=PANEL, padding=3)
    style.map("TEntry", bordercolor=[("focus", ACCENT)], lightcolor=[("focus", PANEL)])
    for name in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
        style.configure(name, background=EDGE, troughcolor=BG, bordercolor=BG, lightcolor=EDGE,
                        darkcolor=EDGE, arrowcolor=MUTED, gripcount=0)
        style.map(name, background=[("disabled", BG), ("active", ACCENT)],
                  lightcolor=[("disabled", BG)], darkcolor=[("disabled", BG)],
                  arrowcolor=[("disabled", EDGE), ("active", BG)])
    style.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=BG, bordercolor=EDGE,
                    lightcolor=ACCENT, darkcolor=ACCENT, thickness=10)
    style.configure("TCheckbutton", background=BG, foreground=TEXT, indicatorbackground=PANEL,
                    indicatorforeground=ACCENT, upperbordercolor=EDGE, lowerbordercolor=EDGE)
    style.map("TCheckbutton", background=[("active", BG)], foreground=[("active", ACCENT)],
              indicatorbackground=[("active", EDGE)])
    for name in ("TCombobox", "TSpinbox"):
        style.configure(name, fieldbackground=PANEL, background=EDGE, bordercolor=EDGE,
                        arrowcolor=TEXT, insertcolor=TEXT, lightcolor=PANEL, darkcolor=PANEL, padding=3)
        style.map(name, bordercolor=[("focus", ACCENT)], lightcolor=[("focus", PANEL)],
                  fieldbackground=[("readonly", PANEL), ("disabled", BG)],
                  foreground=[("disabled", MUTED), ("readonly", TEXT)])
    root.option_add("*TCombobox*Listbox.background", PANEL)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
    root.option_add("*TCombobox*Listbox.selectForeground", BG)
    root.option_add("*Text.background", PANEL)
    root.option_add("*Text.foreground", TEXT)
    root.option_add("*Text.insertBackground", ACCENT)
    root.option_add("*Text.selectBackground", EDGE)
    root.option_add("*Text.highlightBackground", EDGE)
    root.option_add("*Text.highlightColor", ACCENT)
    root.option_add("*Text.borderWidth", 0)
    root.option_add("*Text.highlightThickness", 1)
    root.option_add("*Toplevel.background", BG)


class Overlay:
    def __init__(self, root):
        self.root = root
        self.user32 = ctypes.windll.user32
        self.user32.GetForegroundWindow.restype = ctypes.c_void_p
        self.user32.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
        self.user32.GetClipboardSequenceNumber.restype = ctypes.c_uint
        self.sequence = self.user32.GetClipboardSequenceNumber()
        self.item = None
        self.attempts = 0
        self.sessions = {}  # crafts guardados ao copiar outra peça: identidade → (item, texto, mudanças)
        root.title(f"{DISPLAY_NAME} · PoE2")
        place = saved_position(load_preference("painel_posicao", None), desktop_area(root), 640, 300)
        fit_window(root, 720, 700, *(place or (24, 90)))
        root.minsize(640, 600)
        self.place_timer = None
        root.bind("<Configure>", self.panel_moved, add="+")
        pin_on_top(root)
        self.ticks = 0
        root.bind_class("Toplevel", "<Map>", lambda event: dark_titlebar(event.widget), add="+")
        root.after(50, lambda: dark_titlebar(root))
        root.configure(bg=BG)
        apply_theme(root)
        shell = ttk.Frame(root)
        shell.pack(fill="both", expand=True)
        sidebar = ttk.Frame(shell, style="Card.TFrame", padding=(9, 14))
        sidebar.pack(side="left", fill="y")
        content = ttk.Frame(shell)
        content.pack(side="left", fill="both", expand=True)
        panel = ttk.Frame(content, padding=14)
        self.craft_page = panel
        self.price_page = ttk.Frame(content, padding=14)
        self.skills_page = ttk.Frame(content, padding=14)
        self.page = None
        self.page_buttons = {}
        ttk.Label(sidebar, text="GUIA DO EXILADO", style="Nav.TLabel").pack(anchor="w", padx=8, pady=(0, 16))
        self.navigation = (
            ("Craft", lambda: self.show_page("Craft")),
            ("Preço", lambda: self.show_page("Preço")),
            ("Habilidades", lambda: self.show_page("Habilidades")),
            ("Guia de atos", self.show_campaign),
            ("Guia da build", self.open_guide),
            ("Como usar", self.open_help),
        )
        for name, action in self.navigation:
            button = ttk.Button(sidebar, text=name, command=action, width=13, style="Nav.TButton")
            button.pack(fill="x", pady=(0, 6))
            self.page_buttons[name] = button
        footer = ttk.Frame(sidebar, style="Card.TFrame")
        footer.pack(side="bottom", fill="x", padx=8)
        self.update_button = ttk.Button(footer, style="Accent.TButton", command=self.install_update)
        self.update_info = None
        self.update_future = None
        self.update_progress = 0.0
        language = ttk.Frame(footer, style="Card.TFrame")
        language.pack(anchor="w", fill="x", pady=(0, 8))
        ttk.Label(language, text="Idioma dos atos e afixos", style="Card.TLabel", foreground=MUTED,
                  font=("Segoe UI", 8)).pack(anchor="w")
        self.language = tk.StringVar(value=LANGUAGES[current_language()])
        chooser = ttk.Combobox(language, textvariable=self.language, values=list(LANGUAGES.values()),
                               state="readonly", width=11)
        chooser.pack(anchor="w", pady=(2, 0))
        chooser.bind("<<ComboboxSelected>>", self.change_language)
        self.version_label = ttk.Label(footer, text=f"Versão {VERSION}", style="Card.TLabel", foreground=MUTED)
        self.version_label.pack(anchor="w")
        ttk.Label(footer, text=THIRD_PARTY_NOTICE, style="Card.TLabel", foreground=MUTED,
                  wraplength=120, font=("Segoe UI", 8)).pack(anchor="w", pady=(2, 0))
        header = ttk.Frame(panel)
        header.pack(fill="x")
        ttk.Label(header, text="Craft", font=("Georgia", 23, "bold")).pack(side="left")
        self.settings_toggle = ttk.Button(header, text="Configurar metas", command=self.toggle_craft_settings)
        self.settings_toggle.pack(side="right")
        ttk.Label(panel, text="Passe o mouse sobre o item no jogo e pressione Ctrl + Alt + C.",
                  wraplength=430, style="Muted.TLabel").pack(anchor="w", pady=(4, 12))
        self.first_use = ttk.Frame(panel, style="Card.TFrame", padding=13)
        ttk.Label(self.first_use, text="Primeiro passo: importe sua build", style="Section.TLabel").pack(anchor="w")
        ttk.Label(self.first_use, text="Cole o link do pobb.in / poe.ninja ou o código do Path of Building 2. "
                  "Depois escolha a peça que quer craftar e copie o item no jogo.", style="Card.TLabel",
                  wraplength=430, justify="left").pack(anchor="w", pady=(4, 8))
        first_buttons = ttk.Frame(self.first_use, style="Card.TFrame")
        first_buttons.pack(anchor="w")
        ttk.Button(first_buttons, text="Importar build", style="Accent.TButton",
                   command=self.open_import).pack(side="left")
        ttk.Label(first_buttons, text="ou só copie um item para ver os afixos", style="Card.TLabel",
                  foreground=MUTED).pack(side="left", padx=10)
        self.first_use_anchor = show_illustration(panel, "Arte_Craft.png")
        item_card = self.item_card = ttk.Frame(panel, style="Card.TFrame", padding=13)
        item_card.pack(fill="x", pady=(0, 8))
        self.item_title = ttk.Label(item_card, text="Aguardando item", style="Item.TLabel", wraplength=420)
        self.item_title.pack(anchor="w")
        self.status = ttk.Label(item_card, text="", wraplength=420, style="ItemDetail.TLabel")
        self.status.pack(anchor="w", pady=(3, 0))
        self.settings_panel = ttk.Frame(panel)
        self.settings_visible = False
        settings = self.settings_panel
        try:
            self.built_in, self.custom = load_profiles()
        except (OSError, ValueError):
            self.built_in, self.custom = {}, {}
            messagebox.showwarning("Guia de build", "Não foi possível carregar os perfis.", parent=root)
        self.profile = tk.StringVar(value=MANUAL)
        self.guide_slot = None
        self.piece_index = None
        build_row = ttk.Frame(settings)
        build_row.pack(fill="x", pady=5)
        self.profile_picker = ttk.Combobox(build_row, textvariable=self.profile, state="readonly",
                                           values=[MANUAL, *self.built_in, *self.custom], width=17)
        self.profile_picker.pack(side="left", fill="x", expand=True)
        self.profile_picker.bind("<<ComboboxSelected>>", self.change_profile)
        ttk.Button(build_row, text="Salvar metas", command=self.save_profile).pack(side="left")
        ttk.Button(build_row, text="Gerenciar", command=self.open_manage).pack(side="left")
        ttk.Button(build_row, text="Importar build", style="Accent.TButton", command=self.open_import).pack(side="left")
        self.piece_picker = ttk.Combobox(settings, state="readonly")
        self.piece_picker.pack(fill="x", pady=4)
        self.piece_picker.bind("<<ComboboxSelected>>", self.select_piece)
        self.refresh_pieces()
        self.refresh_first_use()
        ttk.Label(settings, text="Afixos prioritários no idioma do jogo, um por linha").pack(anchor="w")
        self.target_entry = tk.Text(settings, height=3, padx=9, pady=6, font=("Segoe UI", 10))
        self.target_entry.pack(fill="x")
        abyss_row = ttk.Frame(settings)
        abyss_row.pack(fill="x", pady=(7, 0))
        ttk.Label(abyss_row, text="Meta abissal").pack(side="left")
        self.abyss_side = tk.StringVar(value="Sem meta")
        ttk.Combobox(abyss_row, textvariable=self.abyss_side, state="readonly", width=12,
                     values=["Sem meta", "Prefixo", "Sufixo"]).pack(side="left", padx=6)
        self.abyss_mod = tk.StringVar()
        ttk.Entry(abyss_row, textvariable=self.abyss_mod).pack(side="left", fill="x", expand=True)
        ttk.Label(settings, text="Digite um trecho do afixo que você quer encontrar.", style="Muted.TLabel").pack(anchor="w", pady=(3, 0))

        options = ttk.Frame(settings)
        options.pack(fill="x", pady=(4, 8))
        ttk.Label(options, text="Limite de tentativas").pack(side="left")
        self.limit = tk.StringVar(value="6")
        ttk.Spinbox(options, from_=1, to=999, textvariable=self.limit, width=4).pack(side="left", padx=4)
        ttk.Label(options, text="Liga").pack(side="left", padx=(8, 0))
        self.league = tk.StringVar()
        self.craft_league = ttk.Combobox(options, textvariable=self.league, width=14, state="readonly")
        self.craft_league.pack(side="left", padx=4, fill="x", expand=True)
        self.craft_league.bind("<Button-1>", lambda _event: self.request_leagues())
        ttk.Button(options, text="Aplicar metas", command=self.apply_craft_settings).pack(side="right")
        self.craft_action_card = ttk.Frame(panel, style="Card.TFrame", padding=13)
        self.craft_action_card.pack(fill="x", pady=(0, 8))
        ttk.Label(self.craft_action_card, text="Próxima ação", style="Section.TLabel").pack(anchor="w")
        self.orb_label = ttk.Label(self.craft_action_card, style="Card.TLabel")
        self.orb_label.pack(side="left", anchor="n", padx=(0, 8), pady=(4, 0))
        self.orb_image = None
        self.orb_text = None
        self.orb_future = None
        self.currency_icons = CurrencyIcons()
        self.action = ttk.Label(self.craft_action_card, text="Copie um item para começar.", style="Card.TLabel",
                                wraplength=440, justify="left")
        self.action.pack(fill="x", pady=(4, 0))
        self.action.bind("<Configure>", lambda event: self.action.configure(wraplength=max(100, event.width - 4)))
        controls = ttk.Frame(panel)
        controls.pack(fill="x", pady=(0, 8))
        ttk.Button(controls, text="Planejar etapa", style="Accent.TButton", command=self.open_craft_plan).pack(side="left")
        ttk.Button(controls, text="Ver preço", command=self.show_craft_price).pack(side="left", padx=6)
        ttk.Button(controls, text="Nova base", command=self.reset).pack(side="right")
        self.market_label = ttk.Label(panel, text="", wraplength=420, style="Muted.TLabel", justify="left")
        self.market_label.pack(anchor="w", pady=(0, 6))
        self.market = Market()
        self.worker = ThreadPoolExecutor(max_workers=3, thread_name_prefix="rede")
        self.future = None
        self.market_key = None
        self.raw = ""
        root.protocol("WM_DELETE_WINDOW", self.close)
        comparison = ttk.Frame(panel)
        comparison.pack(fill="both", expand=True)
        comparison.columnconfigure((0, 1), weight=1, uniform="items")
        comparison.rowconfigure(0, weight=1)
        self.result = self.make_item_column(comparison, "Seu item", 0)
        self.target_result = self.make_item_column(comparison, "Meta da build", 1)
        self.comparison_status = ttk.Label(panel, text="", style="Muted.TLabel", wraplength=475)
        self.comparison_status.pack(fill="x", pady=(6, 0))
        self.price_future = None
        self.rare_future = None
        self.stashsage_key = os.getenv("STASHSAGE_API_KEY", "").strip()
        if can_update():
            self.update_future = self.worker.submit(latest_release)
        self.catalog_future = None
        self.league_future = None
        self.leagues_loaded = False
        self.trade_catalog = None
        self.last_capture = None
        self.setup_price()
        self.skill_cards = SkillCards(self.skills_page, self.profile, self.profile_picker["values"],
                                      self.selected_profile, self.change_skills_profile, self.open_import)
        self.show_page("Craft")
        self.render()
        self.root.after(180, self.poll)

    def make_item_column(self, parent, title, column):
        card = ttk.Frame(parent, style="Card.TFrame", padding=9)
        card.grid(row=0, column=column, sticky="nsew", padx=(0, 4) if column == 0 else (4, 0))
        ttk.Label(card, text=title, style="Section.TLabel").pack(anchor="w", pady=(0, 4))
        scroll = ttk.Scrollbar(card)
        scroll.pack(side="right", fill="y")
        body = tk.Text(card, width=1, height=5, font=("Segoe UI", 10), wrap="word", state="disabled",
                       padx=3, pady=4, highlightthickness=0, yscrollcommand=scroll.set)
        body.tag_configure("title", foreground=TEXT, font=("Segoe UI", 11, "bold"))
        body.tag_configure("detail", foreground=MUTED)
        body.tag_configure("added", foreground=ACCENT)
        body.tag_configure("removed", foreground="#ec9b85")
        body.tag_configure("below", foreground="#f1bb75")
        body.pack(fill="both", expand=True)
        scroll.configure(command=body.yview)
        return body

    @staticmethod
    def write_item_column(widget, rows):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        for line, tag in rows:
            widget.insert("end", line + "\n", tag)
        widget.configure(state="disabled")

    def render_target(self, piece, mods):
        if piece is None:
            self.write_item_column(self.target_result, [
                ("Em Configurar metas, selecione um equipamento da build para comparar.", "detail")])
            self.comparison_status.configure(text="")
            return
        rows = [(piece["name"], "title")]
        details = [piece.get("base"), piece.get("slot")]
        if detail := piece.get("detail"):
            details.extend(f"{key}: {value}" for key, value in metadata(detail).items())
        rows.append((" · ".join(filter(None, details)), "detail"))
        rows.append(("", ""))
        report = upgrade_report(self.raw, piece) if self.item else None
        if report and not report["slot_ok"]:
            rows.append(("Isso é upgrade?", "title"))
            rows.append((f"Slot diferente: escolha a peça certa (item copiado: {report['category']}; "
                         f"peça-alvo: {piece.get('slot', '')}).", "below"))
            rows.append(("", ""))
        elif report:
            rows.append(("Isso é upgrade?", "title"))
            if report["gains"]:
                rows.append(("Ganha: " + ", ".join(report["gains"]), "added"))
            if report["losses"]:
                rows.append(("Perde: " + ", ".join(report["losses"]), "removed"))
            if not report["gains"] and not report["losses"]:
                rows.append(("Mesmos valores de vida, ES, mana, resistências, atributos e armadura/evasão.", "detail"))
            if report["missing"]:
                rows.append(("Afixos da build que faltam no seu item:", "detail"))
                rows.extend(("• " + show_affix(affix), "below") for affix in report["missing"])
                if report["portuguese"]:
                    rows.append(("Item em português: um afixo menos comum pode aparecer como faltando mesmo "
                                 "estando no item. Confira pelo texto.", "detail"))
            rows.append(("Soma só valores fixos dos afixos; não calcula DPS nem bônus em %.", "detail"))
            rows.append(("", ""))
        affixes = compare_affixes(mods, piece.get("affixes", []))
        if affixes:
            below = 0
            for goal, current in affixes:
                status = ("Presente no seu item" if current else "Falta no seu item") if self.item else ""
                rows.append((show_affix(goal), ""))
                values = roll_gap(current, goal) if current else None
                if values and values[0] < values[1]:
                    actual, target, unit = values
                    gap = f"{target-actual:g} p.p." if unit else f"{target-actual:g}"
                    rows.append((f"Abaixo da meta: {actual:g}{unit} de {target:g}{unit} · faltam {gap}", "below"))
                    below += 1
                elif status:
                    rows.append((status, "added" if current else "detail"))
                rows.append(("", ""))
            count = sum(current is not None for _, current in affixes)
            summary = f"{count}/{len(affixes)} tipos presentes · {below} abaixo do valor da meta" if self.item else ""
        else:
            summary = ""
            if piece.get("detail"):
                rows.extend((line, "") for line in piece["detail"].splitlines())
            else:
                rows.append(("O guia fornece uma referência sem lista de afixos.", "detail"))
        self.write_item_column(self.target_result, rows)
        self.comparison_status.configure(text=summary)

    def refresh_first_use(self):
        """Cartão de primeiro uso no topo do Craft, só enquanto nenhuma build foi importada ou salva."""
        if self.custom:
            self.first_use.pack_forget()
        elif not self.first_use.winfo_ismapped():
            self.first_use.pack(fill="x", pady=(0, 8), before=self.first_use_anchor or self.item_card)

    def panel_moved(self, event):
        """Lembra onde o jogador deixou o painel (salva um pouco depois de parar de arrastar)."""
        if event.widget is self.root and self.root.state() == "normal":
            if self.place_timer:
                self.root.after_cancel(self.place_timer)
            self.place_timer = self.root.after(700, self.remember_place)

    def remember_place(self):
        self.place_timer = None
        place = re.search(r"\+(-?\d+)\+(-?\d+)$", self.root.geometry())
        if place and self.root.state() == "normal":
            value = [int(place[1]), int(place[2])]
            if value != load_preference("painel_posicao", None):
                save_preference("painel_posicao", value)

    def change_language(self, _event=None):
        code = next((key for key, name in LANGUAGES.items() if name == self.language.get()), "pt")
        save_preference("idioma", code)
        campaign = getattr(self.root, "campaign", None)
        if campaign and campaign.window.winfo_exists():
            campaign.set_language(code)
        self.render()

    def show_campaign(self):
        open_campaign(self.root, self.navigation)

    def show_page(self, name):
        if self.page == name:
            return
        pages = {"Craft": self.craft_page, "Preço": self.price_page, "Habilidades": self.skills_page}
        for page in pages.values():
            page.pack_forget()
        page = pages[name]
        page.pack(fill="both", expand=True)
        self.page = name
        for label in pages:
            self.page_buttons[label].configure(style="Selected.Nav.TButton" if label == name else "Nav.TButton")
        if name == "Preço":
            self.request_leagues()
            self.refresh_price()
        elif name == "Habilidades":
            self.skill_cards.update_profile(self.profile_picker["values"])

    def toggle_craft_settings(self):
        self.settings_visible = not self.settings_visible
        if self.settings_visible:
            self.settings_panel.pack(fill="x", before=self.craft_action_card)
        else:
            self.settings_panel.pack_forget()
        self.settings_toggle.configure(text="Fechar metas" if self.settings_visible else "Configurar metas")

    def apply_craft_settings(self):
        self.toggle_craft_settings()
        self.render()

    def show_craft_price(self):
        if self.item:
            self.last_capture = self.raw, self.item
        self.show_page("Preço")

    def change_skills_profile(self, event):
        self.change_profile(event)
        self.skill_cards.update_profile(self.profile_picker["values"])

    def setup_price(self):
        panel = self.price_page
        ttk.Label(panel, text="Preço", font=("Georgia", 22, "bold")).pack(anchor="w")
        ttk.Label(panel, text="Ctrl + Alt + C sobre o item no jogo", style="Muted.TLabel").pack(anchor="w", pady=(2, 9))
        item_card = ttk.Frame(panel, padding=10, style="Card.TFrame")
        item_card.pack(fill="x")
        self.price_title = ttk.Label(item_card, text="Aguardando item", style="Section.TLabel")
        self.price_title.pack(anchor="w")
        self.price_status = ttk.Label(item_card, wraplength=395, justify="left", style="Card.TLabel")
        self.price_status.pack(anchor="w", pady=(4, 0))
        options = ttk.Frame(panel)
        options.pack(fill="x", pady=(8, 6))
        ttk.Label(options, text="Liga").pack(side="left")
        self.price_league = ttk.Combobox(options, textvariable=self.league, width=17, state="readonly")
        self.price_league.bind("<<ComboboxSelected>>", lambda _event: self.refresh_price())
        self.price_league.pack(side="left", padx=6, fill="x", expand=True)
        ttk.Button(options, text="Atualizar", command=self.refresh_market_page).pack(side="right")
        self.league_status = ttk.Label(panel, text="", style="Muted.TLabel")
        self.league_status.pack(anchor="w")
        bar = ttk.Frame(panel)
        bar.pack(fill="x", pady=(0, 5))
        self.price_same_base = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text="Mesma base", variable=self.price_same_base).pack(side="left")
        self.filter_count = ttk.Label(bar, text="0 selecionados", style="Muted.TLabel")
        self.filter_count.pack(side="right")
        ttk.Button(bar, text="Limpar", command=self.clear_price_filters).pack(side="right", padx=8)
        frame = ttk.Frame(panel, style="Card.TFrame")
        frame.pack(fill="both", expand=True)
        heading = ttk.Frame(frame, padding=(8, 4), style="Card.TFrame")
        heading.pack(fill="x")
        ttk.Label(heading, text="Afixos da busca", style="Section.TLabel").pack(side="left")
        for label in ("Máx.", "Mín."):
            ttk.Label(heading, text=label, width=8, anchor="center", style="Card.TLabel").pack(side="right")
        self.filter_canvas = tk.Canvas(frame, bg=PANEL, highlightthickness=0, height=90)
        scrollbar = ttk.Scrollbar(frame, command=self.filter_canvas.yview)
        scrollbar.pack(side="right", fill="y")
        self.filter_canvas.configure(yscrollcommand=scrollbar.set)
        self.filter_canvas.pack(side="left", fill="both", expand=True)
        self.filter_body = ttk.Frame(self.filter_canvas, padding=(8, 0), style="Card.TFrame")
        window_id = self.filter_canvas.create_window(0, 0, window=self.filter_body, anchor="nw")
        self.filter_canvas.bind("<Configure>", lambda event: self.filter_canvas.itemconfigure(window_id, width=event.width))
        self.filter_body.bind("<Configure>", lambda _event: self.filter_canvas.configure(scrollregion=self.filter_canvas.bbox("all")))
        self.filter_rows = []
        self.price_capture = None
        self.rare_search = ttk.Button(panel, text="Consultar raro no painel", style="Accent.TButton",
                                     command=self.open_rare_price, state="disabled")
        self.rare_search.pack(fill="x", pady=(8, 0))
        self.trade_search = ttk.Button(panel, text="Pesquisar comparáveis no Trade →",
                                       command=self.launch_trade_search, state="disabled")
        self.trade_search.pack(fill="x", pady=(8, 3))
        self.base_search = ttk.Button(panel, text="Ver apenas a base", command=self.launch_base_search,
                                      state="disabled")
        self.base_search.pack(anchor="w", pady=(0, 8))
        ttk.Label(panel, text="Preços de anúncios na mesma moeda, separados por espaço",
                  style="Muted.TLabel", wraplength=395).pack(anchor="w")
        comp = ttk.Frame(panel)
        comp.pack(fill="x", pady=4)
        self.listing_prices = ttk.Entry(comp)
        self.listing_prices.pack(side="left", fill="x", expand=True)
        ttk.Button(comp, text="Calcular faixa", command=self.compare_listings).pack(side="left", padx=5)
        self.listing_result = ttk.Label(panel, wraplength=395, style="Muted.TLabel")
        self.listing_result.pack(anchor="w")

    def open_rare_price(self):
        if not self.last_capture or self.rare_future:
            return
        raw, item = self.last_capture
        if item[1] not in {"rare", "raro"}:
            return
        league = self.league.get().strip()
        if not league:
            messagebox.showinfo("Cotação de raro", "Selecione a liga.", parent=self.root)
            return
        if not self.stashsage_key:
            key = simpledialog.askstring("StashSage", "Cole a chave da API do StashSage. "
                                         "Esta consulta envia o texto do item e a liga ao serviço.",
                                         show="*", parent=self.root)
            if not key or not key.strip():
                return
            self.stashsage_key = key.strip()
        window = tk.Toplevel(self.root)
        window.title("Cotação de raro · " + (item_names(raw, item[1])[0] or item[0]))
        window.geometry("585x475")
        window.transient(self.root)
        ttk.Label(window, text="Estimativa do item completo na liga selecionada.", wraplength=540).pack(anchor="w", padx=12, pady=8)
        scroll = ttk.Scrollbar(window)
        scroll.pack(side="right", fill="y")
        result = tk.Text(window, wrap="word", padx=12, pady=9, yscrollcommand=scroll.set)
        result.pack(fill="both", expand=True, padx=(8, 0), pady=(0, 8))
        scroll.configure(command=result.yview)
        result.insert("1.0", "Consultando StashSage…")
        result.configure(state="disabled")
        self.rare_result = result
        self.rare_future = self.worker.submit(stashsage_price, raw, league, self.stashsage_key)

    def poll_rare_price(self):
        if self.rare_future is None or not self.rare_future.done():
            return
        try:
            valid, text = self.rare_future.result()
        except Exception:
            log.exception("Falha na consulta ao StashSage")
            valid, text = True, "Não foi possível consultar o StashSage. Confira a conexão."
        self.rare_future = None
        if not valid:
            self.stashsage_key = ""
        if self.rare_result.winfo_exists():
            self.rare_result.configure(state="normal")
            self.rare_result.delete("1.0", "end")
            self.rare_result.insert("1.0", text)
            self.rare_result.configure(state="disabled")

    def request_leagues(self, force=False):
        if self.league_future is None and (force or not self.leagues_loaded):
            self.league_status.configure(text="Carregando ligas…")
            self.league_future = self.worker.submit(self.market.league_names)

    def refresh_market_page(self):
        if not self.leagues_loaded:
            self.request_leagues()
        self.refresh_price()

    def apply_league_names(self, names):
        self.leagues_loaded = bool(names)
        choices = names or ["Standard", "Hardcore"]
        self.price_league.configure(values=choices)
        self.craft_league.configure(values=choices)
        self.league_status.configure(text="" if names else "Lista ao vivo indisponível · tente Atualizar.")
        if self.league.get() not in choices:
            self.league.set(choices[0])
            if self.page == "Preço":
                self.refresh_price()

    def compare_listings(self):
        try:
            result = listing_summary(self.listing_prices.get())
        except ValueError as error:
            result = str(error)
        self.listing_result.configure(text=result)

    def update_filter_count(self, *_):
        count = sum(selected.get() for _, selected, _, _ in self.filter_rows)
        self.filter_count.configure(text=f"{count} de {len(self.filter_rows)} filtrável(is)")
        if self.price_capture:
            self.trade_search.configure(text=f"Pesquisar com {count} filtro(s) no Trade →",
                                        state="normal" if count else "disabled")

    def clear_price_filters(self):
        for _, selected, _, _ in self.filter_rows:
            selected.set(False)

    def populate_price_filters(self, raw, item, preserve=False):
        previous = {key.rsplit(":", 1)[-1] if key.startswith("property:") else key:
                    (selected.get(), low.get(), high.get())
                    for key, selected, low, high in self.filter_rows} if preserve else {}
        for child in self.filter_body.winfo_children():
            child.destroy()
        self.filter_rows.clear()
        known = supported_filters(item, self.trade_catalog)
        properties = weapon_filters(raw, self.trade_catalog)
        for identifier, label, value in properties + known:
            row = ttk.Frame(self.filter_body, style="Card.TFrame")
            row.pack(fill="x", pady=2)
            key = identifier.rsplit(":", 1)[-1] if identifier.startswith("property:") else identifier
            selected_default = key in {"dps", "edps"} if properties else True
            if identifier.startswith("property:") and not any(row[0].endswith(":dps") for row in properties):
                selected_default = True
            selected_value, low, high = previous.get(key, (selected_default, f"{value * .9:g}", ""))
            selected = tk.BooleanVar(value=selected_value)
            minimum = tk.StringVar(value=low)
            maximum = tk.StringVar(value=high)
            for bound in (maximum, minimum):
                ttk.Entry(row, width=7, textvariable=bound).pack(side="right", padx=2)
            ttk.Checkbutton(row, text=label, variable=selected).pack(side="left", fill="x", expand=True)
            self.filter_rows.append((identifier, selected, minimum, maximum))
            selected.trace_add("write", self.update_filter_count)
        if not known and not properties:
            ttk.Label(self.filter_body, text="Sem filtros automáticos para este item. No jogo, use Shift + Alt + clique para abrir o mercado com os afixos.",
                      style="Card.TLabel", wraplength=370).pack(anchor="w", pady=4)
        included = {label.casefold() for _, label, _ in known}
        for _, text in item[3]:
            for line in text.split(" / "):
                cleaned = re.sub(r"\([^)]*\d[^)]*\)", "", line).strip()
                if cleaned.casefold() not in included:
                    tagged = ("incluído no DPS elemental" if any(row[0].endswith(":edps") for row in properties)
                              and re.fullmatch(r"Adds .* (?:Cold|Fire|Lightning) Damage", cleaned, re.I)
                              else "filtro manual")
                    ttk.Label(self.filter_body, text=f"{line} · {tagged}", style="Card.TLabel",
                              wraplength=375, justify="left").pack(anchor="w", pady=1)
        self.filter_canvas.yview_moveto(0)
        self.update_filter_count()

    def launch_base_search(self):
        self.launch_trade_search(base_only=True)

    def launch_trade_search(self, base_only=False):
        if not self.last_capture:
            return
        league = self.league.get().strip()
        if not league:
            messagebox.showinfo("Preço", "Selecione uma liga na lista antes de pesquisar.", parent=self.root)
            self.price_league.focus_set()
            return
        try:
            filters = [(identifier, trade_bounds(minimum.get(), maximum.get()))
                       for identifier, selected, minimum, maximum in self.filter_rows if selected.get() and not base_only]
        except ValueError as error:
            messagebox.showwarning("Preço", f"Confira os valores de Mín. e Máx. {error}", parent=self.root)
            return
        if not base_only and not filters:
            return
        raw, item = self.last_capture
        webbrowser.open(trade_link(raw, item, league, filters, base_only or self.price_same_base.get()))

    def open_craft_plan(self):
        if not self.item:
            messagebox.showinfo("Planejar etapa", "Copie um item identificado no jogo.", parent=self.root)
            return
        item, raw = self.item, self.raw
        window = tk.Toplevel(self.root)
        window.title("Planejar etapa · PoE2 0.5.5h")
        fit_window(window, 675, 710)
        window.transient(self.root)
        panel = ttk.Frame(window, padding=13)
        panel.pack(fill="both", expand=True)
        title, base = item_names(raw, item[1])
        ttk.Label(panel, text="Planejar etapa", font=("Georgia", 17, "bold")).pack(anchor="w")
        info = " · ".join([p for p in (title, base if base != title else "") if p] + [
            f"{k}: {v}" for k, v in metadata(raw).items()])
        ttk.Label(panel, text=info, wraplength=620, style="Muted.TLabel").pack(anchor="w", pady=5)
        options = ttk.Frame(panel)
        options.pack(fill="x")
        operation = tk.StringVar(value="Annulment")
        side = tk.StringVar(value="Qualquer")
        ttk.Combobox(options, textvariable=operation, values=OPERATIONS, state="readonly", width=25).pack(side="left")
        ttk.Combobox(options, textvariable=side, values=("Qualquer", "Prefixo", "Sufixo", "Abissal"),
                     state="readonly", width=12).pack(side="left", padx=5)
        ttk.Label(panel, text="Marque o alvo a remover e os afixos a preservar.").pack(anchor="w", pady=(7, 3))
        wanted = tk.IntVar(value=-1)
        protected = []
        for index, (label, affix) in enumerate(item[3]):
            row = ttk.Frame(panel)
            row.pack(fill="x", pady=1)
            ttk.Radiobutton(row, variable=wanted, value=index).pack(side="left")
            ttk.Label(row, text=f"{label}: {show_affix(affix)}", wraplength=440).pack(side="left")
            keep = tk.BooleanVar()
            ttk.Checkbutton(row, text="Preservar", variable=keep).pack(side="right")
            protected.append(keep)
        ttk.Button(panel, text="Limpar alvo", command=lambda: wanted.set(-1)).pack(anchor="w", pady=3)
        result = tk.Text(panel, wrap="word", height=8, padx=8, pady=6, state="disabled")
        result.pack(fill="both", expand=True, pady=5)

        def show_result(value):
            result.configure(state="normal")
            result.delete("1.0", "end")
            result.insert("1.0", value)
            result.configure(state="disabled")

        def preview():
            show_result(evaluate(item, raw, operation.get(), side.get(), None if wanted.get() < 0 else wanted.get(),
                                 {n for n, flag in enumerate(protected) if flag.get()}))

        ttk.Button(panel, text="Simular etapa", style="Accent.TButton", command=preview).pack(anchor="w", pady=3)
        prices = ttk.Frame(panel)
        prices.pack(fill="x", pady=7)
        fields = []
        for label in ("Gasto", "Próxima tentativa", "Comprar pronta", "Teto"):
            cell = ttk.Frame(prices)
            cell.pack(side="left", padx=(0, 6))
            ttk.Label(cell, text=label).pack(anchor="w")
            entry = ttk.Entry(cell, width=12)
            entry.pack()
            fields.append(entry)
        unit = ttk.Combobox(prices, values=("Exalted", "Divine", "Chaos"), state="readonly", width=9)
        unit.current(0)
        unit.pack(side="left", anchor="s")
        def budget():
            try:
                show_result(budget_summary(*(entry.get() for entry in fields), unit.get()))
            except ValueError as error:
                show_result(str(error))
        ttk.Button(panel, text="Comparar orçamento", command=budget).pack(anchor="w")
        preview()


    def refresh_price(self):
        if not self.last_capture:
            return
        raw, item = self.last_capture
        self.rare_search.configure(state="normal" if item[1] in {"rare", "raro"} else "disabled")
        title, base = item_names(raw, item[1])
        self.price_title.configure(text=" · ".join(filter(None, (title or item[0], base if base != title else ""))))
        if self.price_future:
            self.price_future.cancel()
            self.price_future = None
        if self.price_capture != raw:
            self.price_capture = raw
            self.listing_prices.delete(0, "end")
            self.listing_result.configure(text="")
            self.price_same_base.set(True)
            self.populate_price_filters(raw, item)
        if item[3] and self.trade_catalog is None and self.catalog_future is None:
            self.catalog_future = self.worker.submit(read_trade_catalog)
        self.base_search.configure(state="normal" if base or item[1] in {"unique", "unico"} else "disabled")
        if item[1] in {"unique", "unico", "currency", "moeda"}:
            self.price_status.configure(text="Consultando mercado…")
            self.price_future = self.worker.submit(self.market.check_price, raw, item, self.league.get().strip())
        else:
            self.price_status.configure(text="Selecione propriedades e afixos para comparar no Trade.")

    def selected_profile(self):
        name = self.profile.get()
        return self.custom.get(name, self.built_in.get(name, {}))

    def refresh_pieces(self):
        pieces = self.selected_profile().get("pieces", [])
        labels = ["Escolha o equipamento-alvo"]
        for piece in pieces:
            label = f"{piece['slot']} · {piece['name']}"
            if piece.get("base"):
                label += " · " + piece["base"]
            if piece.get("levels") is not None:
                label += f" · níveis {piece['levels']}"
            labels.append(label)
        self.piece_picker.configure(values=labels)
        self.piece_picker.current(0)
        self.piece_picker.configure(state="readonly" if pieces else "disabled")

    def select_piece(self, _event=None):
        index = self.piece_picker.current()
        self.piece_index = index - 1 if index > 0 else None
        pieces = self.selected_profile().get("pieces", [])
        piece = pieces[self.piece_index] if self.piece_index is not None else {}
        self.target_entry.delete("1.0", "end")
        if piece:
            self.target_entry.insert("1.0", "\n".join(
                dict.fromkeys(signature for mod in piece["affixes"] if (signature := mod_signature(mod)))))
        self.render()

    def open_import(self):
        window = tk.Toplevel(self.root)
        window.title("Importar build")
        window.geometry("580x380")
        window.transient(self.root)
        panel = ttk.Frame(window, padding=14)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Cole o link da build (pobb.in, poe.ninja PoB, maxroll, pob.codes, pastebin "
                  "ou poe2db), o código PoB2, ou abra um arquivo .build / XML.", wraplength=540).pack(anchor="w")
        ttk.Label(panel, text="Página de personagem do poe.ninja: use o botão \"Copy PoB code\" e cole o código.",
                  style="Muted.TLabel", wraplength=540).pack(anchor="w", pady=(2, 0))
        name = ttk.Entry(panel)
        name.pack(fill="x", pady=6)
        name.insert(0, "Build importada")
        text = tk.Text(panel, height=8, wrap="word")
        text.pack(fill="both", expand=True)

        def read_file():
            filename = filedialog.askopenfilename(parent=window, filetypes=[
                ("Exportações de build", "*.build *.xml *.txt *.json"), ("Todos os arquivos", "*.*")])
            if not filename:
                return
            try:
                with open(filename, "rb") as source:
                    raw = source.read(MAX_BYTES + 1)
                if len(raw) > MAX_BYTES:
                    raise ValueError("Arquivo grande demais.")
                contents = raw.decode("utf-8-sig")
            except (OSError, ValueError) as error:
                messagebox.showerror("Importar build", str(error), parent=window)
                return
            text.delete("1.0", "end")
            text.insert("1.0", contents)
            name.delete(0, "end")
            name.insert(0, Path(filename).stem)

        def finish(content, title):
            try:
                builds = import_build(content, title)
                updated, selected = add_imported(self.custom, builds, self.reserved_names())
                self.write_profiles(updated)
            except (OSError, ValueError) as error:
                messagebox.showerror("Importar build", str(error), parent=window)
                return
            self.profile.set(selected)
            self.change_profile()
            if self.page == "Habilidades":
                self.skill_cards.update_profile(self.profile_picker["values"])
            window.destroy()

        def wait(future, title):
            if not window.winfo_exists():
                return
            if not future.done():
                self.root.after(200, wait, future, title)
                return
            import_button.configure(state="normal")
            status.configure(text="")
            try:
                content = future.result()
            except ValueError as error:
                messagebox.showerror("Importar build", str(error), parent=window)
                return
            except Exception:
                log.exception("Falha ao baixar a build do link")
                messagebox.showerror("Importar build", "Não foi possível baixar a build.", parent=window)
                return
            finish(content, title)

        def accept():
            content = text.get("1.0", "end").strip()
            title = name.get().strip() or "Build importada"
            try:
                url = build_link(content)
            except ValueError as error:
                messagebox.showerror("Importar build", str(error), parent=window)
                return
            if url is None:
                finish(content, title)
                return
            import_button.configure(state="disabled")
            status.configure(text="Baixando a build do link…")
            wait(self.worker.submit(download_build, url), title)

        ttk.Button(panel, text="Abrir arquivo", command=read_file).pack(side="left", pady=8)
        import_button = ttk.Button(panel, text="Importar", style="Accent.TButton", command=accept)
        import_button.pack(side="right", pady=8)
        status = ttk.Label(panel, text="", style="Muted.TLabel")
        status.pack(side="right", padx=8)

    def reserved_names(self):
        return {MANUAL, *self.built_in}

    def open_manage(self):
        window = tk.Toplevel(self.root)
        window.title("Gerenciar builds")
        window.geometry("470x380")
        window.transient(self.root)
        panel = ttk.Frame(window, padding=14)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Gerenciar builds", font=("Georgia", 17, "bold")).pack(anchor="w")
        ttk.Label(panel, text="Builds importadas ou salvas por você. As builds de exemplo que vêm "
                  "com o programa não podem ser renomeadas nem apagadas.",
                  style="Muted.TLabel", wraplength=430).pack(anchor="w", pady=(2, 8))
        buttons = ttk.Frame(panel)
        buttons.pack(side="bottom", fill="x", pady=(8, 0))
        listbox = tk.Listbox(panel, bg=PANEL, fg=TEXT, selectbackground=ACCENT, selectforeground=BG,
                             highlightthickness=1, highlightbackground=EDGE, highlightcolor=ACCENT,
                             borderwidth=0, activestyle="none", font=("Segoe UI", 10), exportselection=False)
        listbox.pack(fill="both", expand=True)
        names = []

        def fill(selected=None):
            names[:] = list(self.custom)
            listbox.configure(state="normal")
            listbox.delete(0, "end")
            for entry in names:
                listbox.insert("end", entry)
            if not names:
                listbox.insert("end", "Nenhuma build sua ainda. Use Importar build ou Salvar metas.")
                listbox.configure(state="disabled")
            elif selected in names:
                listbox.selection_set(names.index(selected))
                listbox.see(names.index(selected))

        def chosen():
            selection = listbox.curselection()
            if not names or not selection:
                messagebox.showinfo("Gerenciar builds", "Selecione uma build na lista.", parent=window)
                return None
            return names[selection[0]]

        def save(updated):
            try:
                self.write_profiles(updated)
            except OSError:
                messagebox.showwarning("Gerenciar builds", "Não foi possível gravar as builds.", parent=window)
                return False
            return True

        def rename():
            old = chosen()
            if old is None:
                return
            new = simpledialog.askstring("Renomear build", "Novo nome", initialvalue=old, parent=window)
            if new is None:
                return
            try:
                updated, new = rename_profile(self.custom, old, new, self.reserved_names())
            except ValueError as error:
                messagebox.showwarning("Renomear build", str(error), parent=window)
                return
            if new == old or not save(updated):
                return
            if self.profile.get() == old:
                self.profile.set(new)
                self.change_profile()
            fill(new)

        def delete():
            name = chosen()
            if name is None:
                return
            if not messagebox.askyesno("Apagar build", f"Apagar a build “{name}”?\n\nIsso não pode ser desfeito.",
                                       icon="warning", default="no", parent=window):
                return
            try:
                updated = delete_profile(self.custom, name)
            except ValueError as error:
                messagebox.showwarning("Apagar build", str(error), parent=window)
                return
            if not save(updated):
                return
            if self.profile.get() == name:
                self.profile.set(MANUAL)
                self.change_profile()
            fill()

        ttk.Button(buttons, text="Renomear", command=rename).pack(side="left")
        ttk.Button(buttons, text="Apagar", command=delete).pack(side="left", padx=6)
        ttk.Button(buttons, text="Fechar", command=window.destroy).pack(side="right")
        listbox.bind("<Double-Button-1>", lambda _event: rename())
        fill(self.profile.get())

    def write_profiles(self, profiles):
        write_atomic(CUSTOM_PATH, json.dumps(profiles, ensure_ascii=False, indent=2))
        self.custom = profiles
        self.profile_picker.configure(values=[MANUAL, *self.built_in, *self.custom])
        self.refresh_first_use()
        if self.page == "Habilidades":
            self.skill_cards.update_profile(self.profile_picker["values"])

    def change_profile(self, _event=None):
        if self.piece_index is not None or self.selected_profile().get("pieces"):
            self.target_entry.delete("1.0", "end")
        self.piece_index = None
        self.refresh_pieces()
        self.guide_slot = None
        if self.item and self.profile.get() != MANUAL:
            self.apply_profile(self.item[0])
        self.render()

    def apply_profile(self, category):
        if self.profile.get() == MANUAL or self.piece_index is not None or normalize(category) == self.guide_slot:
            return
        self.guide_slot = normalize(category)
        self.target_entry.delete("1.0", "end")
        self.target_entry.insert("1.0", "\n".join(slot_targets(self.selected_profile(), category)))

    def open_help(self):
        try:
            guide = resource("Como_usar.txt").read_text(encoding="utf-8")
        except OSError:
            messagebox.showwarning("Como usar", "Extraia Como_usar.txt junto com o overlay.", parent=self.root)
            return
        window = tk.Toplevel(self.root)
        window.title("Como usar · Craft guiado")
        window.geometry("650x560")
        window.transient(self.root)
        scroll = ttk.Scrollbar(window)
        scroll.pack(side="right", fill="y")
        book = tk.Text(window, wrap="word", padx=14, pady=12, yscrollcommand=scroll.set)
        book.pack(side="left", fill="both", expand=True)
        scroll.configure(command=book.yview)
        book.insert("1.0", guide)
        book.configure(state="disabled")

    def open_guide(self):
        profile = self.selected_profile()
        guide = profile.get("guide", [])
        if not guide and not any(profile.get(key) for key in ("slots", "pieces", "skills", "summary")):
            messagebox.showinfo("Guia de build", "Escolha uma build ou salve suas metas por slot.", parent=self.root)
            return
        BuildPanel(self.root, self.profile.get(), profile, self.worker, self.market, self.league,
                   lambda: list(self.price_league["values"]), self.request_leagues,
                   lambda: self.trade_catalog, self.load_trade_catalog)

    def load_trade_catalog(self):
        if self.trade_catalog is None and self.catalog_future is None:
            self.catalog_future = self.worker.submit(read_trade_catalog)

    def save_profile(self):
        category = self.item[0] if self.item else simpledialog.askstring(
            "Salvar metas", "Classe do item como aparece na cópia do jogo", parent=self.root)
        if not category or not category.strip():
            return
        targets = [line.strip() for line in self.target_entry.get("1.0", "end").splitlines() if line.strip()]
        if not targets:
            messagebox.showinfo("Salvar metas", "Digite pelo menos um afixo desejado.", parent=self.root)
            return
        name = simpledialog.askstring("Salvar metas", "Nome da sua build",
                                      initialvalue=self.profile.get() if self.profile.get() in self.custom else "",
                                      parent=self.root)
        if not name or not name.strip():
            return
        name = name.strip()
        if name == MANUAL or name in self.built_in:
            messagebox.showinfo("Salvar metas", "Escolha outro nome para seu perfil.", parent=self.root)
            return
        existing = self.custom.get(name, {})
        slots = dict(existing.get("slots", {}))
        key = next((key for key in slots if normalize(key) == normalize(category)), category.strip())
        slots[key] = targets
        updated = dict(self.custom, **{name: {**existing, "slots": slots}})
        try:
            self.write_profiles(updated)
        except OSError:
            messagebox.showwarning("Salvar metas", "Não foi possível gravar o perfil.", parent=self.root)
            return
        self.profile.set(name)
        self.change_profile()

    def close(self):
        self.worker.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()

    def show_orb(self, suggestion):
        """Ícone oficial da moeda citada na próxima ação (baixado uma vez; sem internet fica sem ícone)."""
        if suggestion == self.orb_text:
            return
        self.orb_text = suggestion
        if self.orb_future:
            self.orb_future.cancel()
        self.orb_future = self.worker.submit(self.currency_icons.path_for, suggestion)

    def set_orb_image(self, path):
        image = None
        if path:
            try:
                image = tk.PhotoImage(master=self.root, file=str(path))
                factor = max(1, round(max(image.width(), image.height()) / 40))
                if factor > 1:
                    image = image.subsample(factor)
            except tk.TclError:
                image = None
        self.orb_image = image
        self.orb_label.configure(image=image or "")

    def update_market(self, suggestion):
        league = self.league.get().strip()
        key = (self.raw, league, suggestion)
        if key == self.market_key:
            return
        if self.future:
            self.future.cancel()
        self.market_key = key
        self.market_label.configure(text="Consultando mercado…")
        self.future = self.worker.submit(self.market.quote, self.raw, self.item, league, suggestion)

    def reset(self):
        self.item = None
        self.attempts = 0
        self.sessions.clear()
        self.render()

    def poll_update(self):
        if self.update_info and self.update_future and not self.update_future.done():
            self.update_button.configure(text=f"Baixando… {self.update_progress:.0%}")
        if self.update_future is None or not self.update_future.done():
            return
        future, self.update_future = self.update_future, None
        try:
            result = future.result()
        except Exception:
            log.warning("Não foi possível verificar ou baixar a atualização", exc_info=True)
            if self.update_info:
                self.update_button.configure(text="Falhou · tentar de novo", state="normal")
            return
        if not self.update_info:
            if result:
                self.update_info = result
                self.update_button.configure(text=f"Atualizar para {result[0]}")
                self.update_button.pack(fill="x", pady=(0, 8), before=self.version_label)
            return
        start_installer(result)
        self.close()

    def install_update(self):
        if not self.update_info or self.update_future:
            return
        version, url, size = self.update_info
        if not messagebox.askyesno(DISPLAY_NAME, f"Baixar e instalar a versão {version}?\n\n"
                                   "O programa fecha, atualiza e abre de novo sozinho. "
                                   "Suas builds e o progresso dos atos são mantidos.", parent=self.root):
            return
        self.update_button.configure(state="disabled", text="Baixando…")

        def progress(fraction):
            self.update_progress = fraction

        self.update_future = self.worker.submit(download, url, size, progress)

    def game_in_focus(self):
        title = ctypes.create_unicode_buffer(256)
        self.user32.GetWindowTextW(self.user32.GetForegroundWindow(), title, len(title))
        return "path of exile" in title.value.casefold()

    def poll(self):
        try:
            self.ticks += 1
            if self.ticks % 6 == 0 and self.game_in_focus():  # ~1 vez por segundo
                reassert_topmost()
            self.poll_update()
            self.poll_rare_price()
            if self.league_future and self.league_future.done():
                try:
                    names = self.league_future.result()
                except Exception:
                    log.exception("Falha ao carregar ligas")
                    names = []
                self.league_future = None
                self.apply_league_names(names)
            if self.catalog_future and self.catalog_future.done():
                try:
                    self.trade_catalog = self.catalog_future.result()
                except Exception:
                    log.exception("Falha ao ler o catálogo do Trade")
                    self.trade_catalog = {}
                self.catalog_future = None
                if self.last_capture and self.page == "Preço":
                    self.populate_price_filters(*self.last_capture, preserve=True)
            if self.orb_future and self.orb_future.done():
                try:
                    path = self.orb_future.result()
                except Exception:
                    log.exception("Falha ao baixar o ícone da moeda")
                    path = None
                self.orb_future = None
                self.set_orb_image(path)
            if self.price_future and self.price_future.done():
                try:
                    quote = self.price_future.result()
                except ValueError as error:
                    quote = str(error)
                except Exception:
                    log.exception("Falha na consulta de preço")
                    quote = "Mercado indisponível. Confira a liga e a conexão."
                self.price_status.configure(text=quote)
                self.price_future = None
            if self.future and self.future.done():
                try:
                    market_text = self.future.result()
                except ValueError as error:
                    market_text = str(error)
                    self.market_key = None
                except Exception:
                    log.exception("Falha na cotação do craft")
                    market_text = "Mercado indisponível. Confira a liga e a conexão."
                    self.market_key = None
                self.market_label.configure(text=market_text)
                self.future = None
            sequence = self.user32.GetClipboardSequenceNumber()
            if sequence != self.sequence:
                if self.game_in_focus():
                    try:
                        raw = self.root.clipboard_get()
                    except tk.TclError:
                        return
                    parsed = read_item(raw)
                    if parsed:
                        self.capture(parsed, raw)
                        if self.root.state() in ("iconic", "withdrawn"):
                            show_on_top(self.root)
                self.sequence = sequence
        finally:
            self.root.after(180, self.poll)

    def capture(self, item, raw):
        self.last_capture = raw, item
        if self.page != "Craft":
            if self.page == "Preço":
                self.refresh_price()
            return
        if item[1] in {"currency", "moeda"}:
            return
        self.apply_profile(item[0])
        identity = craft_identity(raw, item)
        current_identity = craft_identity(self.raw, self.item) if self.item else None
        # Subir a raridade (Transmute, Regal) continua o mesmo craft; peça diferente guarda a sessão atual
        # e, se essa peça já foi craftada antes, retoma de onde parou (checar o preço de outro item não zera).
        if self.item and not same_craft(self.item, current_identity, item, identity):
            self.sessions[current_identity] = (self.item, self.raw, self.attempts)
            while len(self.sessions) > 6:
                self.sessions.pop(next(iter(self.sessions)))
            restored = self.sessions.pop(identity, None)
            self.item, self.raw, self.attempts = restored or (None, "", 0)
            self.resumed = restored is not None
        else:
            self.resumed = False
        previous = self.item
        if previous and (previous[1], previous[2], set(previous[3])) != (item[1], item[2], set(item[3])):
            self.attempts += 1
        self.item = item
        self.raw = raw
        self.render(previous)

    def render(self, previous=None):
        piece = self.selected_profile()["pieces"][self.piece_index] if self.piece_index is not None else None
        if not self.item:
            self.action.configure(text="Copie um item para começar.")
            self.show_orb("")
            self.item_title.configure(text="Aguardando item")
            self.status.configure(text="Nenhum item copiado ainda. Os afixos aparecem aqui assim que você copiar.")
            self.market_label.configure(text="")
            if self.future:
                self.future.cancel()
                self.future = None
            self.market_key = None
            self.write_item_column(self.result, [("Copie a peça no jogo para ver os afixos nesta coluna.", "detail")])
            self.render_target(piece, ())
            return
        category, rarity, _, mods = self.item
        targets = [normalize(line) for line in self.target_entry.get("1.0", "end").splitlines()]
        targets = list(filter(None, targets))
        try:
            limit = max(1, int(self.limit.get()))
        except ValueError:
            limit = 6
        name, base = item_names(self.raw, rarity)
        name = name or category
        self.item_title.configure(text=name)
        label = {"normal": "Normal", "magic": "Mágico", "rare": "Raro", "unique": "Único"}.get(rarity, rarity.title())
        detail = [base if base != name else "", label, *[f"{key}: {value}" for key, value in metadata(self.raw).items()]]
        resumed = " · craft retomado de onde parou" if getattr(self, "resumed", False) else ""
        self.status.configure(text=" · ".join(filter(None, detail)) + f" · {self.attempts} mudanças{resumed}")
        abyss_side = self.abyss_side.get()
        suggestion = recommendation(self.item, targets, self.attempts, limit,
                                    abyss_side, self.abyss_mod.get().strip() if abyss_side in ABYSS_OMENS else "",
                                    self.raw)
        if piece and piece.get("rarity") == "unique":
            suggestion = "A meta da build é um item único. Procure a própria peça no mercado."
        self.action.configure(text=suggestion)
        self.show_orb(suggestion)
        self.update_market(suggestion)
        rows = [(name, "title"), (" · ".join(filter(None, detail)), "detail"), ("", "")]
        previous_mods = previous[3] if previous else ()
        for side, text in mods:
            entered = previous is not None and (side, text) not in previous_mods
            role = "Prioritário" if matches(text, targets) else "Fora das metas"
            rows.append((f"{'Entrou · ' if entered else ''}{side} · {role}", "added" if entered else "detail"))
            rows.extend(((show_affix(text), ""), ("", "")))
        if not mods:
            rows.append(("Sem afixos explícitos identificados.", "detail"))
        rows.extend((f"Saiu: {show_affix(text)}", "removed") for side, text in previous_mods if (side, text) not in mods)
        self.write_item_column(self.result, rows)
        self.render_target(piece, mods)


def enable_dpi_awareness():
    """Evita texto borrado em monitores com escala acima de 100%."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


MUTEX_NAME = "Local\\GuiaDoExilado.Overlay"
ERROR_ALREADY_EXISTS = 183


def claim_single_instance():
    """Impede duas cópias abertas ao mesmo tempo, que disputariam a área de transferência."""
    try:
        kernel32 = ctypes.windll.kernel32
    except AttributeError:
        return True
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    globals()["_instance_mutex"] = handle
    return bool(handle) and kernel32.GetLastError() != ERROR_ALREADY_EXISTS


def identify_app(root):
    """Ícone próprio na janela e agrupamento correto na barra de tarefas."""
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("GuiaDoExilado.Overlay")
    except (AttributeError, OSError):
        pass
    try:
        root.iconbitmap(default=str(resource("app.ico")))
    except tk.TclError:
        pass


def install_error_handler(root, log_path):
    shown = False

    def report(exc, value, tb):
        nonlocal shown
        log.error("Erro não tratado:\n%s", "".join(traceback.format_exception(exc, value, tb)))
        if not shown:
            shown = True
            messagebox.showerror("Guia do Exilado", "Ocorreu um erro inesperado. O painel continua aberto.\n\n"
                                 f"Detalhes salvos em:\n{log_path}", parent=root)

    root.report_callback_exception = report


if __name__ == "__main__":
    log_path = setup_logging()
    log.info("%s %s iniciado (contato: %s)", DISPLAY_NAME, VERSION, CONTACT)
    enable_dpi_awareness()
    if not claim_single_instance():
        hidden = tk.Tk()
        hidden.withdraw()
        messagebox.showinfo(DISPLAY_NAME, f"O {DISPLAY_NAME} já está aberto. Procure o ícone na barra de tarefas.")
        raise SystemExit(0)
    root = tk.Tk()
    identify_app(root)
    install_error_handler(root, log_path)
    try:
        Overlay(root)
    except Exception:
        log.exception("Falha ao abrir o overlay")
        messagebox.showerror("Guia do Exilado", f"O overlay não abriu. Detalhes em:\n{log_path}", parent=root)
        raise
    root.mainloop()

