#ifndef AppVersion
#define AppVersion "1.0.12"
#endif
#ifndef AppIdentity
#define AppIdentity "Прозрачный таймер"
#endif
#ifndef AppDirectory
#define AppDirectory "{autopf}\TransparentTimer"
#endif
#ifndef AppTitle
#define AppTitle "Прозрачный таймер"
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
PrivilegesRequired=admin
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
Source: "dist\TransparentTimer.exe"; DestDir: "{app}"; DestName: "timer.exe"; Flags: ignoreversion
Source: "sounds\alarm.wav"; DestDir: "{app}"; Flags: ignoreversion
Source: "version.json"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppTitle}"; Filename: "{app}\timer.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\{#AppTitle}"; Filename: "{app}\timer.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\timer.exe"; Description: "{cm:LaunchProgram,{#AppTitle}}"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent runasoriginaluser
