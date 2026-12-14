#ifndef AppVersion
#define AppVersion "1.0.12"
#endif
#ifndef AppIdentity
#define AppIdentity "kostenkodm.TransparentTimer"
#endif
#ifndef AppDirectory
#define AppDirectory "{localappdata}\Programs\TransparentTimer"
#endif
#ifndef AppTitle
#define AppTitle "TransparentTimer"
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
MinVersion=10.0
OutputDir=dist
OutputBaseFilename=TransparentTimerSetup
SetupIconFile=clock.ico
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
UninstallDisplayIcon={app}\TransparentTimer.exe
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
Source: "dist\TransparentTimer.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppTitle}"; Filename: "{app}\TransparentTimer.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\{#AppTitle}"; Filename: "{app}\TransparentTimer.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\TransparentTimer.exe"; Description: "{cm:LaunchProgram,{#AppTitle}}"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent
