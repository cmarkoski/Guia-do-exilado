; Instalador do Rota Rúnica (Inno Setup 6). Compilado por construir.bat ou pelo GitHub Actions.
; Não pede administrador: instala só para o usuário atual.

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{7B6C1E2A-4F3D-4C8E-9A51-2E7D0B4F6A13}
AppName=Rota Rúnica
AppVersion={#AppVersion}
AppVerName=Rota Rúnica {#AppVersion}
AppPublisher=Asgard
AppComments=Overlay de craft, preço, builds e campanha para Path of Exile 2. Não afiliado à Grinding Gear Games.
DefaultDirName={autopf}\Rota Runica
DefaultGroupName=Rota Rúnica
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=RotaRunica-Setup-{#AppVersion}
SetupIconFile=..\app\app.ico
UninstallDisplayIcon={app}\RotaRunica.exe
UninstallDisplayName=Rota Rúnica
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
VersionInfoVersion={#AppVersion}
VersionInfoProductName=Rota Rúnica

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"; Flags: unchecked

[InstallDelete]
; Restos da versão antiga, que rodava como script com um Python próprio.
Type: files; Name: "{userprograms}\Rota Rúnica.lnk"
Type: filesandordirs; Name: "{localappdata}\Programs\Craft Guiado PoE2"

[Files]
Source: "..\dist\RotaRunica\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Rota Rúnica"; Filename: "{app}\RotaRunica.exe"; Comment: "Overlay para Path of Exile 2"
Name: "{autodesktop}\Rota Rúnica"; Filename: "{app}\RotaRunica.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\RotaRunica.exe"; Description: "Abrir o Rota Rúnica agora"; Flags: nowait postinstall skipifsilent

; Builds salvas e progresso dos atos ficam em %APPDATA%\Rota Runica e são mantidos ao desinstalar.
