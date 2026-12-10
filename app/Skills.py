"""Skill and support cards for imported build profiles."""
import tkinter as tk
from tkinter import ttk

from Campanha import BG, EDGE, MUTED, PANEL, TEXT
from Icones import GEM_COLORS, draw_gem


def legacy_gem(label):
    name, _, details = label.partition(" · ")
    return {"name": name, "legacy": details}


def card_group(group, planner=False):
    if "active" in group:
        return group["active"], group.get("supports", [])
    gems = [legacy_gem(label) for label in group["gems"]]
    if planner:
        return [legacy_gem(group["name"])], gems
    return gems[:1], gems[1:]


def gem_details(gem):
    if "legacy" in gem:
        return gem["legacy"]
    parts = []
    if gem.get("level") is not None:
        parts.append(f"Nv. {gem['level']}")
    if gem.get("quality") is not None:
        parts.append(f"Qual. {gem['quality']}%")
    if gem.get("interval") is not None:
        interval = gem["interval"]
        span = "–".join(map(str, interval)) if isinstance(interval, list) else str(interval)
        parts.append(f"Nível do personagem: {span}")
    if gem.get("enabled") is False:
        parts.append("Desativada")
    return " · ".join(parts)


class SkillCards:
    def __init__(self, parent, profile_choice, names, profile_reader, changed, open_import):
        self.open_import = open_import
        self.profile_reader = profile_reader
        self.picker = ttk.Combobox(parent, textvariable=profile_choice, values=names, state="readonly")
        ttk.Label(parent, text="Habilidades", font=("Georgia", 22, "bold")).pack(anchor="w")
        self.picker.pack(fill="x", pady=(10, 8))
        self.picker.bind("<<ComboboxSelected>>", changed)
        self.set_picker = ttk.Combobox(parent, state="readonly")
        self.set_picker.pack(fill="x", pady=(0, 10))
        self.set_picker.bind("<<ComboboxSelected>>", lambda _event: self.render())
        viewport = ttk.Frame(parent)
        viewport.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(viewport, bg=BG, highlightthickness=0)
        scroll = ttk.Scrollbar(viewport, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body = ttk.Frame(self.canvas)
        self.body_window = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.body_window, width=e.width))
        self.body.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.sets = []

    def update_profile(self, names):
        self.picker.configure(values=names)
        self.sets = self.profile_reader().get("skills", [])
        self.set_picker.configure(values=[entry["name"] for entry in self.sets] or ["Sem conjuntos importados"])
        self.set_picker.current(0)
        self.render()

    def bind_scroll(self, widget):
        widget.bind("<MouseWheel>", self.scroll)
        for child in widget.winfo_children():
            self.bind_scroll(child)

    def scroll(self, event):
        self.canvas.yview_scroll(-int(event.delta / 120), "units")
        return "break"

    def row(self, card, gem, active):
        row = tk.Frame(card, bg=PANEL, padx=10, pady=5)
        row.pack(fill="x")
        size = 22 if active else 18
        marker = tk.Canvas(row, width=size, height=size, bg=PANEL, highlightthickness=0)
        draw_gem(marker, gem["name"], size, active)
        marker.pack(side="left", padx=(0, 9))
        tk.Label(row, text=gem["name"], font=("Segoe UI", 12 if active else 10, "bold" if active else "normal"),
                 justify="left", wraplength=245, bg=PANEL, fg=TEXT).pack(side="left")
        details = gem_details(gem)
        if details:
            tk.Label(row, text=details, justify="right", wraplength=155, bg=PANEL, fg=MUTED).pack(side="right")

    def render(self):
        for child in self.body.winfo_children():
            child.destroy()
        self.canvas.yview_moveto(0)
        if not self.sets:
            ttk.Label(self.body, text="Importe uma build com habilidades para ver as gemas e seus suportes.",
                      wraplength=370, style="Muted.TLabel").pack(anchor="w", pady=8)
            ttk.Button(self.body, text="Importar build", style="Accent.TButton",
                       command=self.open_import).pack(anchor="w", pady=(4, 0))
            return
        legend = tk.Frame(self.body, bg=BG)
        legend.pack(anchor="w", pady=(0, 6))
        for key, label in (("str", "Força"), ("dex", "Destreza"), ("int", "Inteligência")):
            tk.Label(legend, text="◆", fg=GEM_COLORS[key], bg=BG, font=("Segoe UI", 11)).pack(side="left")
            tk.Label(legend, text=label, fg=MUTED, bg=BG).pack(side="left", padx=(1, 10))
        tk.Label(legend, text="◆ habilidade · ● suporte", fg=MUTED, bg=BG).pack(side="left")
        selected = self.sets[max(0, self.set_picker.current())]
        for group in selected["groups"]:
            actives, supports = card_group(group, selected["name"] == "Build Planner")
            card = tk.Frame(self.body, bg=PANEL, highlightbackground=EDGE, highlightthickness=1,
                            pady=6)
            card.pack(fill="x", padx=(0, 5), pady=(0, 8))
            if not actives:
                self.row(card, {"name": group["name"]}, True)
            for active in actives:
                self.row(card, active, True)
            if supports:
                ttk.Label(card, text="Suportes vinculados", style="Section.TLabel").pack(anchor="w", padx=14, pady=(5, 0))
                for support in supports:
                    self.row(card, support, False)
        self.bind_scroll(self.canvas)
