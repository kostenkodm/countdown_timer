param(
    [switch]$Installer,
    [switch]$InstallTools,
    [switch]$Release,
    [switch]$Preview
)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if ($Release) { $Installer = $true }
if ($Preview -and $Release) { throw 'Preview cannot be published as a release' }

function Install-WinGetPackage([string]$Id) {
    if (!(Get-Command winget.exe -ErrorAction SilentlyContinue)) {
        throw 'WinGet is unavailable. Install App Installer from Microsoft Store or install the tools manually.'
    }
    & winget.exe install --id $Id --exact --source winget --accept-source-agreements --accept-package-agreements --silent --disable-interactivity
    if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE -ne -1978335189) {
        throw "WinGet failed for $Id (exit $LASTEXITCODE)"
    }
}

function Find-Python {
    $paths = @()
    $py = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($py) {
        $resolved = & $py.Source -3.13 -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $resolved) { $paths += ($resolved | Select-Object -Last 1) }
    }
    $command = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($command) { $paths += $command.Source }
    $paths += "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe"
    $paths += "$env:ProgramFiles\Python313\python.exe"
    foreach ($path in $paths) {
        if ($path -and (Test-Path -LiteralPath $path) -and $path -notlike '*\Microsoft\WindowsApps\python.exe') {
            & $path -c "import sys, tkinter, venv; assert sys.version_info[:2] == (3, 13)" 2>$null
            if ($LASTEXITCODE -eq 0) { return $path }
        }
    }
    return $null
}

function Find-ISCC {
    $candidates = @()
    $command = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($command) { $candidates += $command.Source }
    $candidates += "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    $candidates += "$([Environment]::GetEnvironmentVariable('ProgramFiles(x86)'))\Inno Setup 6\ISCC.exe"
    $candidates += "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path -LiteralPath $candidate)) { return $candidate }
    }
    return $null
}

$BasePython = Find-Python
if (!$BasePython -and $InstallTools) {
    Install-WinGetPackage 'Python.Python.3.13'
    $BasePython = Find-Python
}
if (!$BasePython) { throw 'Python 3.13 with Tk is required. Run again with -InstallTools.' }

$ISCC = $null
if ($Installer) {
    $ISCC = Find-ISCC
    if (!$ISCC -and $InstallTools) {
        Install-WinGetPackage 'JRSoftware.InnoSetup'
        $ISCC = Find-ISCC
    }
    if (!$ISCC) { throw 'Inno Setup 6 is required. Run again with -InstallTools.' }
}

$Python = Join-Path $PWD '.venv\Scripts\python.exe'
if (!(Test-Path $Python)) {
    & $BasePython -m venv .venv
    if ($LASTEXITCODE) { throw 'venv failed' }
}
& $Python -c "import sys, tkinter; assert sys.version_info[:2] == (3, 13)"
if ($LASTEXITCODE) { throw 'Existing .venv is incompatible. Rename it and rerun.' }
& $Python -m pip install -r requirements-build.txt
if ($LASTEXITCODE) { throw 'pip failed' }
& $Python -m unittest discover -s tests -v
if ($LASTEXITCODE) { throw 'Tests failed' }
& $Python -m compileall -q timer.py core ui
if ($LASTEXITCODE) { throw 'Compilation failed' }
& $Python -m ruff check --select F821,F822,F823 timer.py core ui tests
if ($LASTEXITCODE) { throw 'Static checks failed' }
$Version = (Get-Content version.json -Raw | ConvertFrom-Json).version
if ($Version -notmatch '^\d+\.\d+\.\d+$') { throw 'Expected version.json with x.y.z' }

$Data = @('--add-data','version.json;.','--add-data','clock.ico;.')
if (!(Test-Path 'sounds\alarm.wav')) { throw 'Original alarm sound missing' }
$Data += @('--add-data','sounds/alarm.wav;.')
& $Python -m PyInstaller --clean --noconfirm --onefile --windowed --name TransparentTimer --icon=clock.ico @Data timer.py
if ($LASTEXITCODE) { throw 'PyInstaller failed' }
Compress-Archive -Path 'dist\TransparentTimer.exe' -DestinationPath 'dist\timer_portable.zip' -Force

if ($Installer) {
    $Defines = @("/DAppVersion=$Version")
    if ($Preview) {
        $Defines += @('/DAppIdentity=kostenkodm.TransparentTimer.Preview', '/DAppDirectory={localappdata}\Programs\TransparentTimerPreview', '/DAppTitle=TransparentTimer Preview')
    }
    & $ISCC @Defines installer.iss
    if ($LASTEXITCODE) { throw 'Inno Setup failed' }
    $Hash = (Get-FileHash 'dist\TransparentTimerSetup.exe' -Algorithm SHA256).Hash.ToLowerInvariant()
    Set-Content -Path 'dist\sha256sum.txt' -Value "$Hash  TransparentTimerSetup.exe" -Encoding ascii
}
Write-Host "Build completed: $((Get-Item dist).FullName)"
Get-ChildItem dist | Select-Object Name, Length
