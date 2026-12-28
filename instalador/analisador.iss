; Receita do Inno Setup: transforma a pasta do PyInstaller em um instalador. Quem chama é montar.bat.
#define Nome "Analisador CS2"
#define Versao "1.0.0"

[Setup]
; não mudar o AppId: é por ele que uma versão nova atualiza a anterior
AppId={{7B0C1F0E-6A35-4E0B-9C57-2D1B7B9E5C52}
AppName={#Nome}
AppVersion={#Versao}
AppVerName={#Nome} {#Versao}
; instala só para o usuário atual, sem pedir senha de administrador
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\{#Nome}
DisableProgramGroupPage=yes
DisableDirPage=auto
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir=.
OutputBaseFilename=Instalar {#Nome} {#Versao}
SetupIconFile=icone.ico
UninstallDisplayIcon={app}\{#Nome}.exe
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "atalho"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; sobras da versão anterior; os dados do usuário ficam em {localappdata}\AnalisadorCS2
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "trabalho\pronto\{#Nome}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "trabalho\MicrosoftEdgeWebview2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall; Check: FaltaWebView2

[Icons]
Name: "{autoprograms}\{#Nome}"; Filename: "{app}\{#Nome}.exe"
Name: "{autodesktop}\{#Nome}"; Filename: "{app}\{#Nome}.exe"; Tasks: atalho

[Run]
Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "Instalando o WebView2, da Microsoft (precisa de internet)..."; Check: FaltaWebView2
Filename: "{app}\{#Nome}.exe"; Description: "{cm:LaunchProgram,{#Nome}}"; Flags: nowait postinstall skipifsilent

[Code]
const
  WebView2 = 'Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';

function Achou(Raiz: Integer; Chave: String): Boolean;
var
  Versao: String;
begin
  Result := RegQueryStringValue(Raiz, Chave, 'pv', Versao) and (Versao <> '') and (Versao <> '0.0.0.0');
end;

function FaltaWebView2: Boolean;
begin
  Result := not (Achou(HKLM32, 'SOFTWARE\' + WebView2) or Achou(HKCU, 'Software\' + WebView2));
end;
