# Installation

Pick **one** command for your operating system. Both installers download the
matching build from the repository and create a launcher.

## Linux / macOS / WSL

```bash
curl -fsSL https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/install.sh | bash
```

This installs to `~/.local/share/rockstar-retry`, adds
`~/.local/bin/rockstar-retry`, and creates a desktop entry.

Run it:

```bash
rockstar-retry              # GUI (needs python3-tk)
rockstar-retry --headless   # console mode (no tkinter needed)
```

Requirements: Python 3, libX11, libXtst (or `xdotool`), and an X11/XWayland
display. `ffmpeg` is optional as a capture fallback.

## Windows (PowerShell)

```powershell
irm https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/install.ps1 | iex
```

This installs to `%LOCALAPPDATA%\RockstarRetryFixed` and adds a
**Rockstar Retry** shortcut to the Start Menu.

Run it from the Start Menu, or:

```powershell
& "$env:LOCALAPPDATA\RockstarRetryFixed\Start-Retry.cmd"
```

## Optional overrides

Set these before running an installer if you need a different source:

```bash
# Linux/macOS
REPO=owner/repo BRANCH=main INSTALL_DIR=/opt/rockstar-retry \
  bash <(curl -fsSL https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/install.sh)
```

```powershell
$env:REPO = "owner/repo"; $env:BRANCH = "main"
irm https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/install.ps1 | iex
```

## Usage (both platforms)

1. Open the Rockstar Games Launcher window.
2. Hover the cursor over the yellow **RETRY** button.
3. Press **F9** to toggle monitoring ON (`ON - Monitoring`) / OFF (`OFF - Paused`).
4. The helper clicks automatically and then waits 180 seconds before another click.

## Uninstall

- Linux: `rm -rf ~/.local/share/rockstar-retry ~/.local/bin/rockstar-retry ~/.local/share/applications/rockstar-retry.desktop`
- Windows: delete `%LOCALAPPDATA%\RockstarRetryFixed` and the Start Menu shortcut.
