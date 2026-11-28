# Builds dist\HebrewVoiceTranscriber.zip with everything an end user needs.
# Development-only files (tests, CLAUDE.md, .venv, caches) are left out. ASCII-only file.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Name = 'HebrewVoiceTranscriber'

$init = Get-Content (Join-Path $Root 'transcriber\__init__.py') -Raw
if ($init -notmatch '__version__\s*=\s*"([^"]+)"') { throw 'Version not found in transcriber\__init__.py' }
$Version = $Matches[1]

$Include = @('Start.bat', 'README.txt', 'glossary_example.txt', 'hostility_keywords.txt', 'requirements.txt', 'app.py',
             'setup\bootstrap.ps1', 'assets\logo.png', 'assets\logo.ico')
$Dist = Join-Path $Root 'dist'
$Stage = Join-Path $env:TEMP "$Name-stage"
$Zip = Join-Path $Dist "$Name.zip"   # owner's choice: no version in the name (it is in README.txt)

if (Test-Path $Stage) { Remove-Item $Stage -Recurse -Force }
$Top = Join-Path $Stage $Name
New-Item -ItemType Directory -Force $Top | Out-Null

foreach ($rel in $Include) {
    $src = Join-Path $Root $rel
    if (-not (Test-Path $src)) { throw "Missing file: $rel" }
    $dst = Join-Path $Top $rel
    New-Item -ItemType Directory -Force (Split-Path $dst -Parent) | Out-Null
    Copy-Item $src $dst
}
Copy-Item (Join-Path $Root 'LICENSE') (Join-Path $Top 'LICENSE.txt')
# a launcher with Unix line ends can be misread by cmd and PowerShell
foreach ($f in Get-ChildItem $Top -Recurse -Include *.bat, *.ps1) {
    if ([System.IO.File]::ReadAllText($f.FullName) -match "(?<!`r)`n") { throw "Windows line ends (CRLF) needed: $($f.Name)" }
}
# program code without caches
$codeDst = Join-Path $Top 'transcriber'
New-Item -ItemType Directory -Force $codeDst | Out-Null
Get-ChildItem (Join-Path $Root 'transcriber') -Filter *.py | Copy-Item -Destination $codeDst
$uiDst = Join-Path $codeDst 'ui'
New-Item -ItemType Directory -Force $uiDst | Out-Null
Get-ChildItem (Join-Path $Root 'transcriber\ui') -Filter *.py | Copy-Item -Destination $uiDst

New-Item -ItemType Directory -Force $Dist | Out-Null
if (Test-Path $Zip) { Remove-Item $Zip -Force }
Compress-Archive -Path $Top -DestinationPath $Zip -CompressionLevel Optimal
Remove-Item $Stage -Recurse -Force
Write-Host "Created $Zip  (version $Version, $([math]::Round((Get-Item $Zip).Length / 1KB)) KB)"
