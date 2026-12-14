#ifndef AppVersion
#define AppVersion "0.0.0"
#endif

#ifndef AppIdentity
#define AppIdentity "TransparentTimerPreview"
#endif
#ifndef AppDirectory
#define AppDirectory "{localappdata}\Programs\TransparentTimerPreview"
#endif
#ifndef AppPrivileges
#define AppPrivileges "lowest"
#endif
#ifndef AppTitle
#define AppTitle "TransparentTimer Preview"
#endif

[Setup]
AppId={#AppIdentity}
AppName={#AppTitle}
AppVersion={#AppVersion}
DefaultDirName={#AppDirectory}
DefaultGroupName={#AppTitle}
PrivilegesRequired={#AppPrivileges}
OutputDir=dist
OutputBaseFilename=TransparentTimerSetup
SetupIconFile=clock.ico
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
UninstallDisplayIcon={app}\TransparentTimer.exe

[Files]
Source: "dist\TransparentTimer.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\TransparentTimer"; Filename: "{app}\TransparentTimer.exe"
Name: "{autodesktop}\TransparentTimer"; Filename: "{app}\TransparentTimer.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; Flags: unchecked

[Run]
Filename: "{app}\TransparentTimer.exe"; Description: "Запустить TransparentTimer"; Flags: nowait postinstall skipifsilent
