# -*- mode: python ; coding: utf-8 -*-
# Gera dist\RotaRunica\RotaRunica.exe (pasta única, sem precisar de Python instalado).
# Uso: pyinstaller empacotamento\RotaRunica.spec --noconfirm
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
APP = os.path.join(ROOT, "app")
DATA = ["Atos.json", "Builds.json", "Como_usar.txt", "Arte_Campanha.png", "Arte_Craft.png", "app.ico"]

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
    name="RotaRunica",
    icon=os.path.join(APP, "app.ico"),
    version=os.path.join(SPECPATH, "versao.txt"),
    console=False,
    upx=False,  # UPX aumenta os falsos positivos de antivírus
)
coll = COLLECT(exe, a.binaries, a.datas, name="RotaRunica", upx=False)
