# One-command installer for Windows (PowerShell 5+ or 7).
#
#   irm https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/installers/install.ps1 | iex
#
# Environment overrides:
#   $env:REPO = "owner/repo"; $env:BRANCH = "main"; $env:INSTALL_DIR = "..."
$ErrorActionPreference = "Stop"

$Repo = if ($env:REPO) { $env:REPO } else { "NicolaeBlackfang/RockstarRetry" }
$Branch = if ($env:BRANCH) { $env:BRANCH } else { "main" }
$Base = "https://raw.githubusercontent.com/$Repo/$Branch"
$InstallDir = if ($env:INSTALL_DIR) { $env:INSTALL_DIR } else { Join-Path $env:LOCALAPPDATA "RockstarRetryFixed" }

if (-not (Get-Command Invoke-WebRequest -ErrorAction SilentlyContinue)) {
    throw "Invoke-WebRequest is required."
}

Write-Host "==> Downloading RockstarRetryFixed for Windows from $Repo ($Branch)"
New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
$zip = Join-Path $InstallDir "GTA-Retry-Fixed.zip"
Invoke-WebRequest -Uri "$Base/packages/windows/GTA-Retry-Fixed.zip" -OutFile $zip -UseBasicParsing

# Also keep the Linux build handy for WSL users.
try {
    $linuxZip = Join-Path $InstallDir "RockstarRetryFixed-Linux.zip"
    Invoke-WebRequest -Uri "$Base/packages/linux/RockstarRetryFixed-Linux.zip" -OutFile $linuxZip -UseBasicParsing
} catch {
    Write-Warning "Linux package could not be downloaded (Windows install continues)."
}

Expand-Archive -Path $zip -DestinationPath $InstallDir -Force

$startMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
if (Test-Path $startMenu) {
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut((Join-Path $startMenu "Rockstar Retry.lnk"))
    $shortcut.TargetPath = (Join-Path $InstallDir "Start-Retry.cmd")
    $shortcut.WorkingDirectory = $InstallDir
    $shortcut.Description = "Auto-click the Rockstar Games Launcher RETRY button"
    $shortcut.Save()
}

Write-Host ""
Write-Host "Installed to: $InstallDir"
Write-Host "Run from Start Menu -> Rockstar Retry"
Write-Host "or: & \"$(Join-Path $InstallDir 'Start-Retry.cmd')\""
