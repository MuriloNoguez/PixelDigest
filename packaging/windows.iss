#define AppVersion "0.3.0"
[Setup]
AppId={{A9DA5C22-9973-4D88-B948-641529712766}
AppName=PixelDigest
AppVersion={#AppVersion}
AppPublisher=PixelDigest
DefaultDirName={localappdata}\Programs\PixelDigest
DefaultGroupName=PixelDigest
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputBaseFilename=PixelDigest-Setup-{#AppVersion}-x64
SetupIconFile=assets\pixeldigest.ico
UninstallDisplayIcon={app}\PixelDigest.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; Flags: unchecked
Name: "autostart"; Description: "Abrir o PixelDigest ao entrar no Windows"; Flags: unchecked

[Files]
Source: "..\dist\bundle\windows\PixelDigest\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\PixelDigest"; Filename: "{app}\PixelDigest.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\PixelDigest"; Filename: "{app}\PixelDigest.exe"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{userstartup}\PixelDigest"; Filename: "{app}\PixelDigest.exe"; WorkingDir: "{app}"; Tasks: autostart

[Run]
Filename: "{app}\PixelDigest.exe"; Description: "Abrir PixelDigest"; Flags: nowait postinstall skipifsilent

; Os dados em LOCALAPPDATA\PixelDigest são preservados na atualização/desinstalação.
; Nenhuma regra UninstallDelete pode remover o perfil do usuário.
