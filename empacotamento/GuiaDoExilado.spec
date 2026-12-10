# -*- mode: python ; coding: utf-8 -*-
# Gera dist\GuiaDoExilado\GuiaDoExilado.exe (pasta única, sem precisar de Python instalado).
# Uso: pyinstaller empacotamento\GuiaDoExilado.spec --noconfirm
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
APP = os.path.join(ROOT, "app")
DATA = ["contato.txt"] if os.path.exists(os.path.join(APP, "contato.txt")) else []
DATA += ["Atos.json", "Builds.json", "Gemas.json", "Como_usar.txt", "Arte_Campanha.png", "Arte_Craft.png",
        "Arte_Campanha_larga.png", "Arte_Craft_larga.png", "app.ico"]

a = Analysis(
    [os.path.join(APP, "Craft_Guiado.pyw")],
    pathex=[APP],
    datas=[(os.path.join(APP, name), ".") for name in DATA],
    excludes=["unittest", "pydoc", "test", "lib2to3"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="GuiaDoExilado",
    icon=os.path.join(APP, "app.ico"),
    version=os.path.join(SPECPATH, "versao.txt"),
    console=False,
    upx=False,  # UPX aumenta os falsos positivos de antivírus
)
coll = COLLECT(exe, a.binaries, a.datas, name="GuiaDoExilado", upx=False)
