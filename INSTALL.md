# Installation

Everything is downloaded directly from GitHub. Pick **one** of the methods below.

## One-command installers (recommended)

### Linux / macOS / WSL

```bash
curl -fsSL https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/installers/install.sh | bash
```

Installs to `~/.local/share/rockstar-retry`, adds `~/.local/bin/rockstar-retry`,
and creates a desktop entry.

```bash
rockstar-retry              # GUI (needs python3-tk)
rockstar-retry --headless   # console mode (no tkinter needed)
```

### Windows (PowerShell 5+ or 7)

```powershell
irm https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/installers/install.ps1 | iex
```

Installs to `%LOCALAPPDATA%\RockstarRetryFixed`, adds a **Rockstar Retry** Start
Menu shortcut, and also saves the Linux package for WSL users.

Run from the Start Menu, or:

```powershell
& "$env:LOCALAPPDATA\RockstarRetryFixed\Start-Retry.cmd"
```

## Direct download commands (no installer script)

### Linux

Download, extract and run in one line:

```bash
curl -fsSL https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/packages/linux/RockstarRetryFixed-Linux.zip -o ~/rockstar-retry-linux.zip && unzip -oq ~/rockstar-retry-linux.zip -d ~/rockstar-retry && chmod +x ~/rockstar-retry/linux/Start-Retry.sh ~/rockstar-retry/linux/RockstarRetryFixed.py && ~/rockstar-retry/linux/Start-Retry.sh
```

Just download the archive:

```bash
curl -fLO https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/packages/linux/RockstarRetryFixed-Linux.zip
```

### Windows

Download, extract and run in one line:

```powershell
$u='https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/packages/windows/GTA-Retry-Fixed.zip'; $z="$env:USERPROFILE\rockstar-retry-windows.zip"; $d="$env:USERPROFILE\rockstar-retry"; irm $u -OutFile $z; Expand-Archive $z -DestinationPath $d -Force; & "$d\Start-Retry.cmd"
```

Just download the archive:

```powershell
irm https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/packages/windows/GTA-Retry-Fixed.zip -OutFile GTA-Retry-Fixed.zip
```

## Requirements

**Linux:** Python 3, libX11, libXtst (or `xdotool`), and an X11/XWayland display.
`tkinter` (`python3-tk`) is needed only for the GUI; without it use `--headless`.
`ffmpeg` is an optional screen-capture fallback.

**Windows:** .NET Framework 4.0 or newer (the original WinForms executable).

## Overrides

Installers accept a different source branch/repo and install directory:

```bash
# Linux/macOS
REPO=NicolaeBlackfang/RockstarRetry BRANCH=main INSTALL_DIR=/opt/rockstar-retry \
  bash <(curl -fsSL https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/installers/install.sh)
```

```powershell
$env:REPO = "NicolaeBlackfang/RockstarRetry"; $env:BRANCH = "main"
irm https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/installers/install.ps1 | iex
```

## Usage (both platforms)

1. Open the Rockstar Games Launcher window.
2. Hover the cursor over the yellow **RETRY** button.
3. Press **F9** to toggle monitoring ON (`ON - Monitoring`) / OFF (`OFF - Paused`).
4. The helper clicks automatically and then waits 180 seconds before another click.

## Uninstall

- Installer (Linux): `rm -rf ~/.local/share/rockstar-retry ~/.local/bin/rockstar-retry ~/.local/share/applications/rockstar-retry.desktop`
- Installer (Windows): delete `%LOCALAPPDATA%\RockstarRetryFixed` and the Start Menu shortcut.
- Direct download: delete `~/rockstar-retry` (Linux) or `%USERPROFILE%\rockstar-retry` (Windows).

## Credits and license

Original idea by **LordDracula**; Linux port and maintenance by
**NicolaeBlackfang**. See [CREDITS.md](CREDITS.md).

Licensed under the [MIT License](LICENSE) — Copyright (c) 2026 NicolaeBlackfang
and LordDracula. Redistributions must include the license notice.
