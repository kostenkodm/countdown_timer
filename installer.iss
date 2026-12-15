#ifndef AppVersion
#define AppVersion "1.0.13"
#endif
#ifndef AppIdentity
#define AppIdentity "Прозрачный таймер"
#endif
#ifndef AppDirectory
#define AppDirectory "{localappdata}\Programs\TransparentTimer"
#endif
#ifndef AppTitle
#define AppTitle "Прозрачный таймер"
#endif
#ifndef AppArguments
#define AppArguments ""
#endif

[Setup]
AppId={#AppIdentity}
AppName={#AppTitle}
AppVersion={#AppVersion}
AppVerName={#AppTitle} {#AppVersion}
AppPublisher=Костенко Д.М.
AppPublisherURL=https://github.com/kostenkodm/countdown_timer
AppSupportURL=https://github.com/kostenkodm/countdown_timer/issues
AppUpdatesURL=https://github.com/kostenkodm/countdown_timer/releases
DefaultDirName={#AppDirectory}
DefaultGroupName={#AppTitle}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
UsePreviousAppDir=no
MinVersion=10.0
OutputDir=dist
OutputBaseFilename=TransparentTimerSetup
SetupIconFile=clock.ico
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
UninstallDisplayIcon={app}\timer.exe
VersionInfoVersion={#AppVersion}
VersionInfoCompany=Костенко Д.М.
VersionInfoDescription=TransparentTimer installer
VersionInfoProductName=TransparentTimer

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "dist\installed\timer\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "sounds\alarm.wav"; DestDir: "{app}"; Flags: ignoreversion
Source: "version.json"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppTitle}"; Filename: "{app}\timer.exe"; WorkingDir: "{app}"; Parameters: "{#AppArguments}"
Name: "{autodesktop}\{#AppTitle}"; Filename: "{app}\timer.exe"; WorkingDir: "{app}"; Parameters: "{#AppArguments}"; Tasks: desktopicon

[Run]
Filename: "{app}\timer.exe"; Parameters: "{#AppArguments}"; Description: "{cm:LaunchProgram,{#AppTitle}}"; WorkingDir: "{app}"; Parameters: "{#AppArguments}"; Flags: nowait postinstall skipifsilent

[Code]
function InitializeSetup(): Boolean;
begin
  Result := True;
  if '{#AppArguments}' = '' then
  if RegKeyExists(HKLM, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\Прозрачный таймер_is1') or
     (IsWin64 and RegKeyExists(HKLM64, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\Прозрачный таймер_is1')) then
    if not WizardSilent then
      MsgBox('Обнаружена установка для всех пользователей. Новая версия будет установлена только для текущего пользователя. Старую версию можно удалить отдельно с правами администратора. Настройки сохраняются.', mbInformation, MB_OK);
end;
