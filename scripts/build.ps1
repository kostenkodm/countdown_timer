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

function Test-Python([string]$Path) {
    if (!$Path -or !(Test-Path -LiteralPath $Path -PathType Leaf)) { return $false }
    # A stale Store installation or copied venv must not abort discovery in PS 5.1.
    $ErrorActionPreference = 'Continue'
    $PSNativeCommandUseErrorActionPreference = $false
    try {
        & $Path -c "import sys, tkinter, venv, ensurepip; assert sys.version_info[:2] == (3, 13)" 2>$null | Out-Null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    }
}

function Find-Python {
    $paths = @(
        "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe",
        "$env:ProgramFiles\Python313\python.exe"
    )
    $command = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($command) { $paths += $command.Source }
    foreach ($path in $paths) {
        if ($path -notlike '*\Microsoft\WindowsApps\python.exe' -and (Test-Python $path)) { return $path }
    }
    $py = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($py) {
        $ErrorActionPreference = 'Continue'
        $PSNativeCommandUseErrorActionPreference = $false
        try {
            $resolved = & $py.Source -3.13 -c "import sys; print(sys.executable)" 2>$null
            if ($LASTEXITCODE -eq 0 -and $resolved) {
                $path = $resolved | Select-Object -Last 1
                if (Test-Python $path) { return $path }
            }
        } catch {
            # Continue to the installer if the launcher points at a missing interpreter.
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
    $candidates += @("$env:LOCALAPPDATA\Programs\Inno Setup 7\ISCC.exe", "$env:ProgramFiles\Inno Setup 7\ISCC.exe", "$([Environment]::GetEnvironmentVariable('ProgramFiles(x86)'))\Inno Setup 7\ISCC.exe")
    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path -LiteralPath $candidate)) { return $candidate }
    }
    return $null
}

$Python = Join-Path $PWD '.venv\Scripts\python.exe'
if (Test-Python $Python) {
    Write-Host "Using existing virtual environment: $Python"
} else {
    $BasePython = Find-Python
    if (!$BasePython -and $InstallTools) {
        Install-WinGetPackage 'Python.Python.3.13'
        $BasePython = Find-Python
    }
    if (!$BasePython) { throw 'Python 3.13 with Tk is required. Run again with -InstallTools or install Python 3.13 from python.org.' }
    if (Test-Path .venv) {
        if (!$InstallTools) { throw 'Existing .venv is not usable. Rerun with -InstallTools to back it up and recreate it.' }
        $Backup = ".venv.backup-$(Get-Date -Format yyyyMMdd-HHmmss)-$PID"
        Move-Item -LiteralPath .venv -Destination $Backup
        Write-Host "Previous environment preserved at $Backup"
    }
    & $BasePython -m venv .venv
    if ($LASTEXITCODE -ne 0 -or !(Test-Python $Python)) { throw 'venv creation failed' }
}

$ISCC = $null
if ($Installer) {
    $ISCC = Find-ISCC
    if (!$ISCC -and $InstallTools) {
        Install-WinGetPackage 'JRSoftware.InnoSetup'
        $ISCC = Find-ISCC
    }
    if (!$ISCC) { throw 'Inno Setup 6 is required. Run again with -InstallTools.' }
}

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
    & $Python -m PyInstaller --clean --noconfirm --onedir --windowed --name timer --distpath dist/installed --workpath build/installed --icon=clock.ico @Data timer.py
    if ($LASTEXITCODE) { throw 'Installed application build failed' }
    $Defines = @("/DAppVersion=$Version")
    if ($Preview) {
        $Defines += @('/DAppIdentity=kostenkodm.TransparentTimer.Preview', '/DAppDirectory={localappdata}\Programs\TransparentTimerPreview', '/DAppTitle=TransparentTimer Preview', '/DAppArguments=--preview')
    }
    & $ISCC @Defines installer.iss
    if ($LASTEXITCODE) { throw 'Inno Setup failed' }
    $Hash = (Get-FileHash 'dist\TransparentTimerSetup.exe' -Algorithm SHA256).Hash.ToLowerInvariant()
    Set-Content -Path 'dist\sha256sum.txt' -Value "$Hash  TransparentTimerSetup.exe" -Encoding ascii
}
Write-Host "Build completed: $((Get-Item dist).FullName)"
Get-ChildItem dist | Select-Object Name, Length
