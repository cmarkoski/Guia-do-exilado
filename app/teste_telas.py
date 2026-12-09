"""Abre as telas de verdade, com dados de exemplo e sem internet. Só roda no Windows.

Uso: python app/teste_telas.py [pasta dos prints]   (os prints precisam do Pillow)
Falha se alguma tela der erro. Não toca nos dados do usuário: usa uma pasta temporária.
"""
import importlib.util
import json
import logging
import os
import sys
import tempfile
import time
import traceback
from importlib.machinery import SourceFileLoader
from pathlib import Path
from urllib.error import URLError

APP = Path(__file__).resolve().parent
TEMP = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
for variable in ("APPDATA", "LOCALAPPDATA", "USERPROFILE"):
    os.environ[variable] = TEMP.name
sys.path.insert(0, str(APP))

import urllib.request  # noqa: E402


def no_network(*_args, **_kwargs):
    raise URLError("sem internet no teste")


urllib.request.urlopen = no_network
urllib.request.OpenerDirector.open = no_network

import tkinter as tk  # noqa: E402
from tkinter import messagebox  # noqa: E402

import Campanha  # noqa: E402
from ImportarBuild import import_build  # noqa: E402
from testes import BOTAS, BUILD_XML, entrou, eh, linha, nivel  # noqa: E402

PRINTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
errors = []


def record(*args, **_kwargs):
    errors.append("".join(traceback.format_exception(*args[:3])))


class Errors(logging.Handler):
    def emit(self, entry):
        # Sem internet, as consultas falham de propósito; qualquer outro erro conta.
        error = entry.exc_info[1] if entry.exc_info else None
        if not (isinstance(error, URLError) or (isinstance(error, ValueError) and "indisponível" in str(error))):
            errors.append(logging.Formatter().format(entry))


logging.getLogger().addHandler(Errors(level=logging.ERROR))
for kind in ("showerror", "showwarning", "showinfo"):
    setattr(messagebox, kind, lambda title, text="", _kind=kind, **_options: errors.append(f"{_kind}: {title}: {text}"))


def wait(root, seconds=0.6):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        root.update()
        time.sleep(0.02)


def clipped(window):
    """Botões, textos e campos cortados ou sem espaço (fora de áreas com rolagem)."""
    found = []
    left, top = window.winfo_rootx(), window.winfo_rooty()
    right, bottom = left + window.winfo_width(), top + window.winfo_height()

    def visit(widget):
        for child in widget.winfo_children():
            if isinstance(child, (tk.Toplevel, tk.Canvas, tk.Text)) or not child.winfo_manager():
                continue
            if child.winfo_class() in ("Button", "TButton", "Label", "TLabel", "Entry", "TEntry", "TCombobox"):
                x, y = child.winfo_rootx(), child.winfo_rooty()
                width, height = child.winfo_width(), child.winfo_height()
                if not child.winfo_ismapped() or height < child.winfo_reqheight() - 1 \
                        or x + width > right + 1 or y + height > bottom + 1:
                    text = str(child.cget("text"))[:40] if "text" in child.keys() else ""
                    found.append(f"{child.winfo_class()} '{text}' ({height} de {child.winfo_reqheight()} px)")
            visit(child)

    visit(window)
    if bottom > window.winfo_screenheight():
        found.append(f"janela passa da tela: {bottom} de {window.winfo_screenheight()}")
    return found


def check(root, window, name):
    wait(root, 0.2)
    errors.extend(f"{name}: cortado: {item}" for item in clipped(window))


def shot(root, window, name):
    window.lift()
    wait(root)
    assert window.winfo_viewable(), f"{name}: janela não apareceu"
    check(root, window, name)
    print(f"{name}: {window.winfo_width()}x{window.winfo_height()}")
    if PRINTS:
        from PIL import ImageGrab
        PRINTS.mkdir(parents=True, exist_ok=True)
        left, top = window.winfo_rootx(), window.winfo_rooty()
        ImageGrab.grab((left, top, left + window.winfo_width(), top + window.winfo_height())).save(PRINTS / f"{name}.png")


def main():
    client = Path(TEMP.name) / "Client.txt"
    client.write_text(linha("login: 1.2.3.4") + eh("Markinho") + entrou("Clearfell"), encoding="utf-8")
    Campanha.write_atomic(Campanha.LOG_SETTINGS, json.dumps({"path": str(client)}))

    loader = SourceFileLoader("Craft_Guiado", str(APP / "Craft_Guiado.pyw"))
    craft = importlib.util.module_from_spec(importlib.util.spec_from_loader("Craft_Guiado", loader))
    loader.exec_module(craft)
    craft.enable_dpi_awareness()
    root = tk.Tk()
    root.report_callback_exception = record
    craft.identify_app(root)
    overlay = craft.Overlay(root)
    wait(root, 1)

    builds = import_build(BUILD_XML, "Arqueiro de teste")
    title, profile = next(iter(builds.items()))
    profile["skills"] = [{"name": "Chefes", "groups": [
        {"name": "Lightning Arrow", "active": [{"name": "Lightning Arrow"}],
         "supports": [{"name": "Martial Tempo"}, {"name": "Scattershot"}]},
        {"name": "Herald of Ice", "active": [{"name": "Herald of Ice"}], "supports": [{"name": "Magnified Effect"}]}]}]
    overlay.write_profiles({title: profile})
    overlay.profile.set(title)
    overlay.change_profile()
    overlay.capture(craft.read_item(BOTAS), BOTAS)
    shot(root, root, "1_craft")
    for number, page in (("2", "Preço"), ("3", "Habilidades")):
        if number == "3":
            overlay.profile.set(craft.MANUAL)
            overlay.change_profile()
            overlay.show_page(page)
            shot(root, root, "3b_habilidades_vazia")
            overlay.profile.set(title)
            overlay.change_profile()
            overlay.show_page("Craft")
        overlay.show_page(page)
        shot(root, root, f"{number}_{craft.normalize(page).replace(' ', '_')}")

    overlay.open_guide()
    wait(root)
    panel = next(child for child in root.winfo_children()
                 if isinstance(child, tk.Toplevel) and child.title() == title)
    shot(root, panel, "4_guia_da_build")
    panel.geometry("540x720")
    shot(root, panel, "5_guia_da_build_estreito")
    canvas = next(child for child in panel.winfo_children() if isinstance(child, tk.Canvas))
    for _ in range(12):
        canvas.event_generate("<MouseWheel>", delta=-30)
    wait(root)
    panel.destroy()

    overlay.show_campaign()
    campaign = root.campaign
    wait(root, 1)
    assert campaign.character.get() == "Markinho", campaign.character.get()
    with client.open("a", encoding="utf-8") as log_file:
        log_file.write(linha(": Markinho has received +10% to Cold Resistance") + nivel("Markinho", 5)
                       + entrou("Grelwood"))
    wait(root, 2)
    state = campaign.state()
    assert state["level"] == 5 and len(state["areas"]) == 2 and len(state["rewards"]) == 1, state
    shot(root, campaign.window, "6_campanha")
    for index, act in enumerate(campaign.acts):
        for number in range(len(act["steps"])):
            campaign.select(index, number)
            check(root, campaign.window, f"campanha {act['name']} etapa {number + 1}")
    campaign.window.geometry("880x640")
    campaign.select(3, 0)
    shot(root, campaign.window, "6b_campanha_minima")
    campaign.window.geometry("1040x684")
    campaign.show_missing()
    shot(root, campaign.window, "7_o_que_falta")
    campaign.show_compact()
    shot(root, campaign.mini, "8_compacto")
    assert root.state() == "withdrawn", "o painel principal devia sumir no modo compacto"
    campaign.mini.geometry("+200+260")
    with client.open("a", encoding="utf-8") as log_file:
        log_file.write(linha(": Você entrou em: O Cemitério dos Eternos."))
    wait(root, 2)
    shot(root, campaign.mini, "8b_compacto_portugues")
    assert "O Cemitério dos Eternos" in campaign.mini_zone.cget("text"), campaign.mini_zone.cget("text")
    saved = json.loads(Campanha.LOG_SETTINGS.read_text(encoding="utf-8"))["compact"]
    assert saved == [200, 260], f"posição do compacto não foi salva: {saved}"
    area = Campanha.desktop_area(campaign.mini)
    assert Campanha.saved_position(saved, area, 350, 175) == (200, 260)
    assert Campanha.saved_position([99999, 0], area, 350, 175) is None
    overlay.game_in_focus = lambda: True  # o programa só lê a cópia com o jogo em foco
    root.clipboard_clear()
    root.clipboard_append(BOTAS.replace("Doom Track", "Grim Track"))
    wait(root, 1.5)
    assert root.state() == "normal", "copiar um item com o compacto aberto devia mostrar o painel"
    assert campaign.mini.winfo_viewable(), "o compacto devia continuar aberto"
    campaign.restore_full()
    wait(root)
    assert root.state() == "normal" and campaign.window.state() == "normal"
    campaign.window.geometry("1040x684")
    campaign.select(0, 1)
    shot(root, campaign.window, "9_campanha_portugues")
    assert campaign.route_text.compare("@0,0", "==", "area7"), campaign.route_text.index("@0,0")

    if errors:
        print("\n".join(errors))
        raise SystemExit(1)
    print("Telas OK")
    sys.stdout.flush()
    os._exit(0)  # não espera consultas em segundo plano


if __name__ == "__main__":
    main()
