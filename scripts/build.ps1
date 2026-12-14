param([switch]$Installer, [switch]$Release)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$Python = Join-Path $PWD '.venv\Scripts\python.exe'
if (!(Test-Path $Python)) { python -m venv .venv; if ($LASTEXITCODE) { throw 'venv failed' } }
& $Python -m pip install -r requirements-build.txt
if ($LASTEXITCODE) { throw 'pip failed' }
& $Python -m unittest discover -s tests -v
if ($LASTEXITCODE) { throw 'Tests failed' }
& $Python -m compileall -q timer.py core ui
if ($LASTEXITCODE) { throw 'Compilation failed' }
& $Python -m ruff check --select F821,F822,F823 timer.py core ui tests
if ($LASTEXITCODE) { throw 'Static checks failed' }
$Data = @('--add-data','version.json;.','--add-data','clock.ico;.')
if (Test-Path 'alarm.wav') { $Data += @('--add-data','alarm.wav;.') }
& $Python -m PyInstaller --clean --noconfirm --onefile --windowed --name TransparentTimer --icon=clock.ico @Data timer.py
if ($LASTEXITCODE) { throw 'PyInstaller failed' }
if ($Installer) {
    $ISCC = (Get-Command ISCC.exe -ErrorAction SilentlyContinue).Source
    if (!$ISCC) { $ISCC = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
    if (!(Test-Path $ISCC)) { throw 'Install Inno Setup 6 first' }
    $Version = (Get-Content version.json -Raw | ConvertFrom-Json).version
    $Defines = @("/DAppVersion=$Version")
    if ($Release) {
        if (!$env:INSTALLER_APP_ID -or !$env:INSTALLER_APP_DIR -or ($env:INSTALLER_PRIVILEGES -notin @('admin','lowest'))) {
            throw 'Original installer AppId, DefaultDirName and PrivilegesRequired must be configured before a production release'
        }
        if ($env:INSTALLER_APP_ID -eq 'TransparentTimerPreview') { throw 'Preview identity is not valid for releases' }
        $Defines += @("/DAppIdentity=$env:INSTALLER_APP_ID", "/DAppDirectory=$env:INSTALLER_APP_DIR", "/DAppPrivileges=$env:INSTALLER_PRIVILEGES", '/DAppTitle=TransparentTimer')
    }
    & $ISCC @Defines installer.iss
    if ($LASTEXITCODE) { throw 'Inno Setup failed' }
    $Hash = (Get-FileHash 'dist\TransparentTimerSetup.exe' -Algorithm SHA256).Hash.ToLowerInvariant()
    Set-Content -Path 'dist\sha256sum.txt' -Value "$Hash  TransparentTimerSetup.exe" -Encoding ascii
}
