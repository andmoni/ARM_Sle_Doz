; Сценарий сборки инсталлятора Inno Setup для «АРМ Следователя (Дознавателя)» v1.0.1
; Компиляция: iscc installer_windows.iss

#define MyAppName "АРМ Следователя (Дознавателя)"
#define MyAppVersion "1.0.1"
#define MyAppPublisher "andrej (andmoni@yandex.ru)"
#define MyAppExeName "ARM_Sledovatel_v1.0.1.exe"
#define MySourceDir "dist\ARM_Sledovatel_v1.0.1"

[Setup]
AppId={{8F4B2E91-4C3A-4D7E-9B12-101ARM2026RU}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\ARM_Sledovatel
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
LicenseFile=README.md
OutputDir=dist
OutputBaseFilename=Setup_ARM_Sledovatel_v{#MyAppVersion}
SetupIconFile=assets\app_icon.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#MySourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Dirs]
Name: "{app}\data"; Permissions: users-modify
Name: "{app}\templates"; Permissions: users-modify
Name: "{app}\legal_library"; Permissions: users-modify

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\assets\app_icon.ico"
Name: "{group}\Руководство пользователя"; Filename: "{app}\USER_MANUAL.md"
Name: "{group}\Удалить {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\assets\app_icon.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
