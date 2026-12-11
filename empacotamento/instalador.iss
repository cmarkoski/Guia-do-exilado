; Instalador do Guia do Exilado (Inno Setup 6). Compilado por construir.bat ou pelo GitHub Actions.
; Não pede administrador: instala só para o usuário atual.

#ifndef AppVersion
  #define AppVersion "1.0.11"
#endif

[Setup]
AppId={{7B6C1E2A-4F3D-4C8E-9A51-2E7D0B4F6A13}
AppName=Guia do Exilado
AppVersion={#AppVersion}
AppVerName=Guia do Exilado {#AppVersion}
AppPublisher=Asgard
AppComments=Overlay de craft, preço, builds e campanha para Path of Exile 2. Não afiliado à Grinding Gear Games.
DefaultDirName={autopf}\Guia do Exilado
DefaultGroupName=Guia do Exilado
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=GuiaDoExilado-Setup-{#AppVersion}
SetupIconFile=..\app\app.ico
UninstallDisplayIcon={app}\GuiaDoExilado.exe
UninstallDisplayName=Guia do Exilado
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
VersionInfoVersion={#AppVersion}
VersionInfoProductName=Guia do Exilado

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"; Flags: unchecked

[InstallDelete]
; Restos da versão antiga, que rodava como script com um Python próprio.
Type: files; Name: "{userprograms}\Rota Rúnica.lnk"
Type: files; Name: "{userprograms}\Craft Guiado PoE2.lnk"
Type: filesandordirs; Name: "{localappdata}\Programs\Craft Guiado PoE2"

[Files]
Source: "..\dist\GuiaDoExilado\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Guia do Exilado"; Filename: "{app}\GuiaDoExilado.exe"; Comment: "Overlay para Path of Exile 2"
Name: "{autodesktop}\Guia do Exilado"; Filename: "{app}\GuiaDoExilado.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\GuiaDoExilado.exe"; Description: "Abrir o Guia do Exilado agora"; Flags: nowait postinstall skipifsilent
; Atualização feita pelo próprio programa (instalação silenciosa com /ATUALIZAR=1): reabre sozinho.
Filename: "{app}\GuiaDoExilado.exe"; Flags: nowait runasoriginaluser; Check: IsUpdate

; Builds salvas e progresso dos atos ficam em %APPDATA%\Guia do Exilado e são mantidos ao desinstalar.

[Code]
function IsUpdate: Boolean;
begin
  Result := ExpandConstant('{param:ATUALIZAR|0}') = '1';
end;
