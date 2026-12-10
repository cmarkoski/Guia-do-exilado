@echo off
rem Gera o programa e o instalador no Windows. Requer Python 3.12+ (python.org).
rem O Inno Setup 6 (jrsoftware.org) é opcional: sem ele, sai só a pasta do programa.
setlocal
cd /d "%~dp0"

if not exist .venv (
    py -3 -m venv .venv || goto erro
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip pyinstaller==6.* || goto erro

echo.
echo == Testes ==
python app\testes.py || goto erro

echo.
echo == Executavel ==
pyinstaller empacotamento\GuiaDoExilado.spec --noconfirm --clean --distpath dist --workpath build || goto erro

set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist %ISCC% set ISCC="%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if exist %ISCC% (
    echo.
    echo == Instalador ==
    %ISCC% empacotamento\instalador.iss || goto erro
    echo.
    echo Pronto: dist\GuiaDoExilado-Setup-1.0.10.exe
) else (
    echo.
    echo Pronto: dist\GuiaDoExilado\GuiaDoExilado.exe
    echo Instale o Inno Setup 6 para gerar tambem o instalador.
)
exit /b 0

:erro
echo.
echo Falhou. Veja a mensagem acima.
exit /b 1
