# Installation

Everything is downloaded directly from GitHub. Pick **one** of the methods below.
Current version: **1.2.0**.

## One-command installers (recommended)

### Linux / macOS / WSL

```bash
curl -fsSL https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/installers/install.sh | bash
```

Installs to `~/.local/share/rockstar-retry`, adds `~/.local/bin/rockstar-retry`,
and creates a desktop entry. The installer verifies `SHA256SUMS` when
`sha256sum` is available.

```bash
rockstar-retry              # GUI (needs python3-tk)
rockstar-retry --headless   # console mode (no tkinter needed)
```

Set `VERSION=v1.1.0` to install an older release.

### Windows (PowerShell 5+ or 7)

```powershell
irm https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/installers/install.ps1 | iex
```

Installs to `%LOCALAPPDATA%\RockstarRetryFixed`, adds a **Rockstar Retry** Start
Menu shortcut, and also saves the Linux package for WSL users. The archive is
checked against the published SHA256 hash.

Run from the Start Menu, or:

```powershell
& "$env:LOCALAPPDATA\RockstarRetryFixed\Start-Retry.cmd"
```

## Direct download commands (no installer script)

Assets are hosted on the versioned GitHub Release.

### Linux

Download, verify, extract and run in one line:

```bash
u=https://github.com/NicolaeBlackfang/RockstarRetry/releases/download/v1.2.0; curl -fsSL $u/RockstarRetryFixed-Linux.zip -o ~/RockstarRetryFixed-Linux.zip && curl -fsSL $u/SHA256SUMS -o ~/SHA256SUMS && (cd ~ && sha256sum -c SHA256SUMS --ignore-missing) && unzip -oq ~/RockstarRetryFixed-Linux.zip -d ~/rockstar-retry && chmod +x ~/rockstar-retry/linux/Start-Retry.sh ~/rockstar-retry/linux/RockstarRetryFixed.py && ~/rockstar-retry/linux/Start-Retry.sh
```

Just download the archive:

```bash
curl -fLO https://github.com/NicolaeBlackfang/RockstarRetry/releases/download/v1.2.0/RockstarRetryFixed-Linux.zip
```

### Windows

Download, verify, extract and run in one line:

```powershell
$u='https://github.com/NicolaeBlackfang/RockstarRetry/releases/download/v1.2.0'; $z="$env:USERPROFILE\GTA-Retry-Fixed.zip"; irm "$u/GTA-Retry-Fixed.zip" -OutFile $z; $s=(irm "$u/SHA256SUMS") | Where-Object { $_ -match ' GTA-Retry-Fixed\.zip$' } | Select-Object -First 1; if ($s -and $s.Split()[0] -ne (Get-FileHash -Algorithm SHA256 -Path $z).Hash.ToLowerInvariant()) { throw 'Checksum mismatch' }; $d="$env:USERPROFILE\rockstar-retry"; Expand-Archive $z -DestinationPath $d -Force; & "$d\Start-Retry.cmd"
```

Just download the archive:

```powershell
irm https://github.com/NicolaeBlackfang/RockstarRetry/releases/download/v1.2.0/GTA-Retry-Fixed.zip -OutFile GTA-Retry-Fixed.zip
```

## Requirements

**Linux:** Python 3, libX11, libXtst (or `xdotool`), and an X11/XWayland display.
`tkinter` (`python3-tk`) is needed only for the GUI; without it use `--headless`.
`ffmpeg` is an optional screen-capture fallback.

**Windows:** Windows 7 or newer with .NET Framework 4.0 or newer. The
downloaded `RockstarRetryFixed.exe` is the new v1.2.0 build; the original
executable is also included as `RockstarRetryFixed-original.exe`.

## Options (both builds)

CLI flags override values from `config.json` (copy `config.example.json` to
`config.json` to get started). The Windows build accepts the same flags except
`--headless` and `--selftest`; it also supports `--version`.

```
--config PATH          JSON settings file (default: ./config.json if present)
--interval MS          monitor interval (default: 1000)
--cooldown SECONDS     wait after a click (default: 180)
--threshold 0..1       yellow fraction needed (default: 0.55)
--hotkey KEY           toggle key: F8-F12, Esc, Pause, Scroll_Lock (default F9)
--kill-key KEY         emergency stop key (default Esc)
--launcher-title TEXT  window title to watch
--hover-ticks N        consecutive detections before clicking (default 1)
--max-clicks N         stop after N clicks, 0 = unlimited (default 0)
--dry-run              log decisions without clicking
--verbose              debug-level decision logs
--headless             console mode
--version              print version
--selftest             run built-in checks
```

Config keys: `interval`, `cooldown_seconds`, `threshold`, `hotkey`, `kill_key`,
`launcher_title`, `hover_ticks`, `max_clicks`, `dry_run`, `headless`, `verbose`.

Offline tests (no X11 required): `python3 linux/test_rockstar_retry.py` — 29
tests covering config validation and the monitoring state machine.

## Overrides for installers

```bash
# Linux/macOS
VERSION=v1.1.0 INSTALL_DIR=/opt/rockstar-retry \
  bash <(curl -fsSL https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/installers/install.sh)
```

```powershell
$env:VERSION = "v1.1.0"
irm https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/installers/install.ps1 | iex
```

## Usage (both platforms)

1. Open the Rockstar Games Launcher window.
2. Hover the cursor over the yellow **RETRY** button.
3. Press **F9** to toggle monitoring ON (`ON - Monitoring`) / OFF (`OFF - Paused`).
4. The helper clicks automatically and then waits 180 seconds before another click.
5. Press **Esc** to stop immediately.

## Uninstall

- Installer (Linux): `rm -rf ~/.local/share/rockstar-retry ~/.local/bin/rockstar-retry ~/.local/share/applications/rockstar-retry.desktop`
- Installer (Windows): delete `%LOCALAPPDATA%\RockstarRetryFixed` and the Start Menu shortcut.
- Direct download: delete `~/rockstar-retry` (Linux) or `%USERPROFILE%\rockstar-retry` (Windows).

## Credits and license

Original idea by **LordDracula**; Linux port, C# rewrite and maintenance by
**NicolaeBlackfang**. See [CREDITS.md](CREDITS.md).

Licensed under the [MIT License](LICENSE) — Copyright (c) 2026 NicolaeBlackfang
and LordDracula. Redistributions must include the license notice.
