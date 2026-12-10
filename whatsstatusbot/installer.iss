; Instalador do WhatsStatusBot (Inno Setup 6). Gerado pelo GitHub Actions.
; Instala na pasta do utilizador (não precisa de administrador) e cria atalhos com o ícone Well Done.
#define AppVersion "1.15.1"

[Setup]
AppId={{6C1E3B52-9A57-4C8E-9F0A-57A7E5D1B0D7}
AppName=Well Done WhatsStatusBot
AppVersion={#AppVersion}
AppPublisher=Well Done
DefaultDirName={localappdata}\Programs\WhatsStatusBot
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=Output
OutputBaseFilename=WhatsStatusBot-Setup
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\WhatsStatusBot.exe
UninstallDisplayName=Well Done WhatsStatusBot
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; Pede para fechar o programa se estiver aberto (mesmo mutex que o app.py usa)
AppMutex=Local\WhatsStatusBot_WellDone_SingleInstance
CloseApplications=yes

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\Portuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho no Ambiente de trabalho"; GroupDescription: "Atalhos:"

[Files]
; Programa (a pasta gerada pelo PyInstaller). config.json, Logs, Conteudos e Publicados
; NÃO são substituídos nas actualizações.
Source: "dist\WhatsStatusBot\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "README.txt"; DestDir: "{app}"; Flags: ignoreversion

[Dirs]
Name: "{app}\Conteudos\Fixo"
Name: "{app}\Conteudos\Aleatorios"
Name: "{app}\Publicados"
Name: "{app}\Logs"

[Icons]
Name: "{userprograms}\Well Done WhatsStatusBot"; Filename: "{app}\WhatsStatusBot.exe"; IconFilename: "{app}\WhatsStatusBot.exe"; AppUserModelID: "WellDone.WhatsStatusBot"
Name: "{userdesktop}\Well Done WhatsStatusBot"; Filename: "{app}\WhatsStatusBot.exe"; IconFilename: "{app}\WhatsStatusBot.exe"; AppUserModelID: "WellDone.WhatsStatusBot"; Tasks: desktopicon

[Run]
Filename: "{app}\WhatsStatusBot.exe"; Description: "Abrir o WhatsStatusBot agora"; Flags: nowait postinstall skipifsilent
; Actualização automática (instalação silenciosa): volta a abrir o programa na bandeja
Filename: "{app}\WhatsStatusBot.exe"; Parameters: "--minimized"; Flags: nowait; Check: WizardSilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
