# Builds the Windows Setup program of Hebrew Voice Transcriber: a PyInstaller ONE-FOLDER build of app.py
# (windowed; Python, all libraries and the Visual C++ runtime inside), wrapped by an Inno Setup program.
# Command: powershell -NoProfile -ExecutionPolicy Bypass -File build_installer.ps1 [-Dest <folder>] [-Work <folder>]
# Output:  <Dest>\HebrewVoiceTranscriber-Setup.exe   (default Dest: dist next to this script)
#
# Needs on this PC: the project environment .venv (made by Start.bat) with the packages installed,
# internet to fetch PyInstaller into a private build environment (and, once, the pinned FFmpeg build
# into vendor\ffmpeg, see installer\ffmpeg_bundle.py), and Inno Setup 6
# (winget install -e --id JRSoftware.InnoSetup --scope user). Nothing is installed system-wide.
# -Work <folder>: keep the work folder there and reuse it (faster). ASCII-only file.
param(
    [string]$Dest = (Join-Path $PSScriptRoot "dist"),
    [string]$Work = "",
    [switch]$SkipSetup   # stop after the checked program folder (for trials)
)

$ErrorActionPreference = "Stop"
$src = $PSScriptRoot
$name = "HebrewVoiceTranscriber"
$setupName = "$name-Setup.exe"
$pyInstallerVersion = "6.22.3"
$venvPy = Join-Path $src ".venv\Scripts\python.exe"
$sitePackages = Join-Path $src ".venv\Lib\site-packages"

# Runs a native command through cmd so that stderr text does not become a PowerShell error in 5.1.
function Invoke-Native([string]$commandLine, [string]$failMessage) {
    cmd /c "$commandLine 2>&1" | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "$failMessage (exit code $LASTEXITCODE)" }
}

$keepWork = [bool]$Work
if (-not $Work) { $Work = Join-Path $env:TEMP ($name + "_installer_" + [guid]::NewGuid().ToString("N").Substring(0, 8)) }
$failed = $false

try {
    New-Item -ItemType Directory -Force -Path $Work | Out-Null
    Write-Host "[1/8] Running the tests..."
    if (-not (Test-Path -LiteralPath $venvPy)) { throw ".venv is missing. Run Start.bat once." }
    # the audio reader that will ship is fetched and checked first, so its tests cannot be skipped
    Invoke-Native "`"$venvPy`" `"$src\installer\ffmpeg_bundle.py`" `"$Work\ffmpeg-check`"" "Could not prepare the audio reader (FFmpeg)."
    $env:HVT_REQUIRE_FFMPEG = "1"
    Push-Location $src
    try { Invoke-Native "`"$venvPy`" -X faulthandler -W ignore -m unittest discover -s tests" "Tests failed - installer not built." }
    finally { Pop-Location; Remove-Item Env:\HVT_REQUIRE_FFMPEG }

    Write-Host "[2/8] Checking the version..."
    $init = [System.IO.File]::ReadAllText((Join-Path $src "transcriber\__init__.py"))
    $m = [regex]::Match($init, '__version__\s*=\s*"([^"]+)"')
    if (-not $m.Success) { throw "__version__ not found." }
    $appVer = $m.Groups[1].Value
    $head = [System.IO.File]::ReadAllLines((Join-Path $src "README.txt"), [System.Text.Encoding]::UTF8) | Select-Object -First 5
    if (-not (($head -join "`n") -match "version $([regex]::Escape($appVer))\b")) { throw "README.txt header does not say 'version $appVer'." }
    Write-Host "      version $appVer in code and README.txt"

    Write-Host "[3/8] Looking for Inno Setup..."
    $iscc = $null
    foreach ($c in @((Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"), (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"), (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe"))) {
        if ($c -and (Test-Path -LiteralPath $c)) { $iscc = $c; break }
    }
    if (-not $iscc -and -not $SkipSetup) { throw "Inno Setup 6 (ISCC.exe) was not found." }

    Write-Host "[4/8] Preparing the private build environment (PyInstaller $pyInstallerVersion)..."
    $envDir = Join-Path $Work "buildenv"
    $bpy = Join-Path $envDir "Scripts\python.exe"
    if (-not (Test-Path -LiteralPath $bpy)) { Invoke-Native "`"$venvPy`" -m venv `"$envDir`"" "Could not create the build environment." }
    # the build sees exactly the packages that were tested (the project's .venv); only PyInstaller is added
    $pth = "import site; site.addsitedir(r'$sitePackages')"
    [System.IO.File]::WriteAllText((Join-Path $envDir "Lib\site-packages\project_packages.pth"), $pth, (New-Object System.Text.UTF8Encoding($false)))
    Invoke-Native "`"$bpy`" -m pip install --disable-pip-version-check -q pyinstaller==$pyInstallerVersion" "pip could not install PyInstaller (internet needed)."

    Write-Host "[5/8] Building the program folder with PyInstaller (several minutes)..."
    $dist = Join-Path $Work "dist"; $pwork = Join-Path $Work "pybuild"; $spec = Join-Path $Work "spec"
    foreach ($d in @($dist, $pwork, $spec)) { if (Test-Path $d) { Remove-Item $d -Recurse -Force } }
    $collectAll = @("faster_whisper", "ctranslate2", "pyannote.audio", "pyannote.core", "pyannote.pipeline",
                    "pyannote.database", "pyannote.metrics", "asteroid_filterbanks", "lightning_fabric")
    $collectData = @("lightning", "pytorch_lightning", "pytorch_metric_learning", "docx")
    $metadata = @("pyannote.audio", "faster-whisper", "torch", "ctranslate2", "python-docx")
    $pyArgs = "-m PyInstaller --noconfirm --clean --windowed --onedir --name $name --log-level WARN " +
              "--icon `"$src\assets\logo.ico`" --add-data `"$src\assets;assets`" --paths `"$src`" "
    foreach ($p in $collectAll) { $pyArgs += "--collect-all $p " }
    foreach ($p in $collectData) { $pyArgs += "--collect-data $p " }
    foreach ($p in $metadata) { $pyArgs += "--recursive-copy-metadata $p " }
    foreach ($p in @("tkinter", "customtkinter", "pytest", "IPython", "jupyter_client", "notebook", "av")) { $pyArgs += "--exclude-module $p " }
    $pyArgs += "--distpath `"$dist`" --workpath `"$pwork`" --specpath `"$spec`" `"$src\app.py`""
    Invoke-Native "`"$bpy`" $pyArgs" "PyInstaller failed."

    Write-Host "[6/8] Completing and checking the program folder..."
    $app = Join-Path $dist $name
    $internal = Join-Path $app "_internal"
    if (-not (Test-Path -LiteralPath (Join-Path $app "$name.exe"))) { throw "PyInstaller did not produce $name.exe." }
    foreach ($f in @("README.txt", "hostility_keywords.txt", "glossary_example.txt")) { Copy-Item -LiteralPath (Join-Path $src $f) -Destination $app }
    Copy-Item -LiteralPath (Join-Path $src "LICENSE") -Destination (Join-Path $app "LICENSE.txt")
    # the audio reader (FFmpeg, LGPL build) instead of PyAV, whose package contains GPL video codecs
    foreach ($d in @(Get-ChildItem -LiteralPath $internal -Directory -Filter "av-*.dist-info")) { Remove-Item -LiteralPath $d.FullName -Recurse -Force }
    Invoke-Native "`"$bpy`" `"$src\installer\ffmpeg_bundle.py`" `"$internal\ffmpeg`"" "Could not add the audio reader (FFmpeg)."
    # Microsoft C++ runtime next to the program, so a clean PC needs nothing installed
    foreach ($dll in @("msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll", "msvcp140_atomic_wait.dll",
                       "msvcp140_codecvt_ids.dll", "vcruntime140.dll", "vcruntime140_1.dll", "vcruntime140_threads.dll", "vcomp140.dll", "concrt140.dll")) {
        if (-not (Test-Path -LiteralPath (Join-Path $internal $dll))) {
            $system = Join-Path $env:SystemRoot "System32\$dll"
            if (-not (Test-Path -LiteralPath $system)) { throw "$dll was not found on this PC; the program would not start on a clean PC." }
            Copy-Item -LiteralPath $system -Destination $internal
            Write-Host "      added $dll"
        }
    }
    Invoke-Native "`"$bpy`" `"$src\installer\finish_folder.py`" `"$app`"" "The built program needs a library that a clean PC would not have."
    Invoke-Native "`"$bpy`" `"$src\installer\notices.py`" `"$app`" `"$app\THIRD-PARTY-NOTICES.txt`"" "Could not write the third-party notices."
    $all = Get-ChildItem -LiteralPath $app -Recurse -Force -File
    $problems = @()
    $appFull = (Resolve-Path $app).Path.TrimEnd('\')
    foreach ($file in $all) {
        $rel = $file.FullName.Substring($appFull.Length + 1)
        if ($file.Name -in @("CLAUDE.md", "PROJECT_SUMMARY.md", "settings.json", "build_installer.ps1", "transcript.json", "run_log.json")) { $problems += "private or development file: $rel" }
        if ($file.Extension -in @(".m4a", ".ogg", ".opus", ".docx") -and $rel -notlike "_internal\docx\*" -and $rel -notlike "_internal\*\tests\*") { $problems += "recording or document: $rel" }
        if ($rel -like "*\testing\whatsapp*" -or $rel -like "*phone_calls*") { $problems += "test recordings: $rel" }
    }
    if ($problems.Count -gt 0) { throw ("Unsafe program folder content:`r`n  " + ($problems -join "`r`n  ")) }
    $mb = [math]::Round((($all | Measure-Object Length -Sum).Sum) / 1MB, 1)
    Write-Host "      $($all.Count) files, $mb MB"

    Write-Host "[7/8] Self-test of the built program (no Python on PATH)..."
    $report = Join-Path $Work "selftest.json"
    if (Test-Path $report) { Remove-Item $report -Force }
    $savedPath = $env:Path
    try {
        $env:Path = "$env:SystemRoot\System32;$env:SystemRoot"
        $p = Start-Process -FilePath (Join-Path $app "$name.exe") -ArgumentList "--selftest", "`"$report`"" -PassThru
        if (-not $p.WaitForExit(240000)) { $p.Kill(); throw "The self-test did not finish within 4 minutes." }
        $code = $p.ExitCode
    } finally { $env:Path = $savedPath }
    if (-not (Test-Path -LiteralPath $report)) { throw "The built program wrote no self-test report (exit code $code)." }
    Get-Content -LiteralPath $report -Raw -Encoding UTF8 | Out-Host
    if ($code -ne 0) { throw "The self-test of the built program failed." }

    if ($SkipSetup) { Write-Host "Program folder ready: $app"; return }

    Write-Host "[8/8] Compiling the Setup program with Inno Setup (several minutes)..."
    $outDir = Join-Path $Work "setup"
    if (Test-Path $outDir) { Remove-Item $outDir -Recurse -Force }
    New-Item -ItemType Directory -Path $outDir | Out-Null
    Invoke-Native "`"$iscc`" /Qp `"/O$outDir`" `"/DAppVer=$appVer`" `"/DSourceDir=$app`" `"/DProjectDir=$src`" `"$src\installer\$name.iss`"" "Inno Setup failed."
    $built = Join-Path $outDir $setupName
    if (-not (Test-Path -LiteralPath $built)) { throw "Inno Setup did not produce $setupName." }
    $size = (Get-Item -LiteralPath $built).Length
    if ($size -lt 100MB) { throw "The Setup file is suspiciously small ($size bytes)." }
    New-Item -ItemType Directory -Force -Path $Dest | Out-Null
    $final = Join-Path (Resolve-Path $Dest).Path $setupName
    Copy-Item -LiteralPath $built -Destination "$final.tmp" -Force
    if (Test-Path -LiteralPath $final) { Remove-Item -LiteralPath $final -Force }
    Move-Item -LiteralPath "$final.tmp" -Destination $final
    Write-Host ""
    Write-Host "Installer built: $final"
    Write-Host ("  {0:N1} MB, version {1}" -f ($size / 1MB), $appVer)
}
catch {
    Write-Host ""
    Write-Host "BUILD FAILED: $($_.Exception.Message)" -ForegroundColor Red
    $failed = $true
}
finally {
    if (-not $keepWork -and (Test-Path $Work)) { Remove-Item $Work -Recurse -Force -ErrorAction SilentlyContinue }
}
if ($failed) { exit 1 }
