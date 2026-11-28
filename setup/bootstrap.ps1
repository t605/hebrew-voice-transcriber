# Hebrew Voice Transcriber launcher: finds (or installs) Python, prepares a private environment, starts the GUI.
# Keep this file ASCII-only: Windows PowerShell 5.1 misreads UTF-8 scripts without a BOM.
param(
    [switch]$CheckOnly,   # report what would happen, change nothing
    [switch]$Console      # run the GUI with a console window (shows errors)
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Venv = Join-Path $Root '.venv'
$VenvPy = Join-Path $Venv 'Scripts\python.exe'
$VenvPyw = Join-Path $Venv 'Scripts\pythonw.exe'
$Req = Join-Path $Root 'requirements.txt'
$Stamp = Join-Path $Venv 'requirements.sha256'
$MinMinor = 10; $MaxMinor = 14
$InstallVersion = '3.12.10'

function Write-Step($msg) { Write-Host "==> $msg" -ForegroundColor Cyan }

function Get-PyVersion([string[]]$cmd) {
    # Returns "3.12" or $null. Ignores the Microsoft Store "python" stub, which prints nothing.
    try {
        $exe = $cmd[0]; $rest = @($cmd | Select-Object -Skip 1)
        $out = & $exe @rest -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        if ($LASTEXITCODE -eq 0 -and "$out" -match '^3\.(\d+)$') { return "$out".Trim() }
    } catch { }
    return $null
}

function Find-Python {
    $candidates = @()
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($m in 12, 13, 11, 14, 10) { $candidates += , @('py', "-3.$m") }
    }
    if (Get-Command python -ErrorAction SilentlyContinue) { $candidates += , @('python') }
    $local = Join-Path $env:LOCALAPPDATA 'Programs\Python'
    if (Test-Path $local) {
        Get-ChildItem $local -Directory | Sort-Object Name -Descending | ForEach-Object {
            $exe = Join-Path $_.FullName 'python.exe'
            if (Test-Path $exe) { $candidates += , @($exe) }
        }
    }
    foreach ($c in $candidates) {
        $v = Get-PyVersion $c
        if ($v) {
            $minor = [int]($v.Split('.')[1])
            if ($minor -ge $MinMinor -and $minor -le $MaxMinor) {
                return [pscustomobject]@{ Cmd = $c; Version = $v }
            }
        }
    }
    return $null
}

function Update-PathFromRegistry {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'User') + ';' +
                [Environment]::GetEnvironmentVariable('Path', 'Machine')
}

function Install-Python {
    Write-Step "Python 3.$MinMinor-3.$MaxMinor was not found."
    $answer = Read-Host "Install Python $InstallVersion for this user now? (y/n)"
    if ($answer -notmatch '^[yY]') { throw 'Python is required. Install it from https://www.python.org and run Start.bat again.' }

    if (Get-Command winget -ErrorAction SilentlyContinue) {
        Write-Step 'Installing Python with winget ...'
        & winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
        Update-PathFromRegistry
        if (Find-Python) { return }
        Write-Host 'winget did not complete the installation; trying the official installer.'
    }

    $url = "https://www.python.org/ftp/python/$InstallVersion/python-$InstallVersion-amd64.exe"
    $file = Join-Path $env:TEMP "python-$InstallVersion-amd64.exe"
    Write-Step "Downloading $url"
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri $url -OutFile $file -UseBasicParsing
    $sig = Get-AuthenticodeSignature $file
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Python Software Foundation') {
        Remove-Item $file -Force
        throw "The downloaded installer is not signed by the Python Software Foundation (status: $($sig.Status)). Aborting."
    }
    Write-Step 'Running the Python installer (current user, no admin rights needed) ...'
    $p = Start-Process $file -ArgumentList '/quiet', 'InstallAllUsers=0', 'PrependPath=1', 'Include_launcher=1', 'Include_test=0' -Wait -PassThru
    Remove-Item $file -Force -ErrorAction SilentlyContinue
    if ($p.ExitCode -ne 0) { throw "Python installer failed with exit code $($p.ExitCode)." }
    Update-PathFromRegistry
}

function Get-FileSha([string]$path) { (Get-FileHash -Algorithm SHA256 $path).Hash }

# ---------------------------------------------------------------- main
$py = Find-Python
if ($CheckOnly) {
    if ($py) { Write-Host "Python found: $($py.Version) via: $($py.Cmd -join ' ')" } else { Write-Host 'Python: NOT found (would offer to install).' }
    Write-Host "Environment: $(if (Test-Path $VenvPy) { 'exists' } else { 'would be created' }) at $Venv"
    $need = -not (Test-Path $Stamp) -or ((Get-Content $Stamp -ErrorAction SilentlyContinue) -ne (Get-FileSha $Req))
    Write-Host "Packages: $(if ($need) { 'would be installed/updated' } else { 'up to date' })"
    exit 0
}

if (-not $py) {
    Install-Python
    $py = Find-Python
    if (-not $py) { throw 'Python was installed but cannot be found. Please restart Windows and run Start.bat again.' }
}
Write-Step "Using Python $($py.Version)"

if (-not (Test-Path $VenvPy)) {
    Write-Step "Creating private environment in $Venv"
    $exe = $py.Cmd[0]; $rest = @($py.Cmd | Select-Object -Skip 1)
    & $exe @rest -m venv $Venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python environment.' }
}

$reqHash = Get-FileSha $Req
if (-not (Test-Path $Stamp) -or (Get-Content $Stamp) -ne $reqHash) {
    Write-Step 'Installing packages (first time: several minutes, about 1-2 GB) ...'
    & $VenvPy -m pip install --upgrade pip
    & $VenvPy -m pip install -r $Req
    if ($LASTEXITCODE -ne 0) { throw 'Package installation failed. See the messages above.' }
    Set-Content -Path $Stamp -Value $reqHash -Encoding ascii
}

Write-Step 'Starting the transcriber ...'
$app = Join-Path $Root 'app.py'
if ($Console) { & $VenvPy $app } else { Start-Process -FilePath $VenvPyw -ArgumentList "`"$app`"" -WorkingDirectory $Root }
