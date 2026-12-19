# RockstarRetry

Auto-click the yellow **RETRY** button in the Rockstar Games Launcher, with a
180-second cooldown. Available for Windows and Linux. Current version: **1.2.0**.

## Folder structure

```
RockstarRetry/
├── README.md                  this file
├── INSTALL.md                 full installation guide
├── CHANGELOG.md               release history
├── LICENSE                    MIT license
├── CREDITS.md                 original idea and contributor credits
├── config.example.json        example configuration (shared format)
├── installers/                one-command installers
│   ├── install.sh             Linux / macOS / WSL
│   └── install.ps1            Windows (PowerShell)
├── packages/                  archives published as Releases
│   ├── linux/RockstarRetryFixed-Linux.zip
│   └── windows/GTA-Retry-Fixed.zip
├── linux/                     Linux source
│   ├── RockstarRetryFixed.py
│   ├── Start-Retry.sh
│   └── README.md
├── windows/                   Windows build
│   ├── RockstarRetryFixed.exe        new v1.2.0 build (C# source)
│   ├── RockstarRetryFixed-original.exe  untouched original build
│   ├── RockstarRetryFixed.exe.config
│   ├── Start-Retry.cmd
│   ├── config.example.json
│   └── README.md
└── windows-src/               C# source for the Windows build
    ├── RockstarRetryFixed.csproj
    └── Program.cs
```

## One-command install (recommended)

**Linux / macOS / WSL**
```bash
curl -fsSL https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/installers/install.sh | bash
```

**Windows (PowerShell)**
```powershell
irm https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/installers/install.ps1 | iex
```

## Direct download from GitHub Releases (no installer)

### Linux — download, verify, extract and run in one command

```bash
u=https://github.com/NicolaeBlackfang/RockstarRetry/releases/download/v1.2.0; curl -fsSL $u/RockstarRetryFixed-Linux.zip -o ~/RockstarRetryFixed-Linux.zip && curl -fsSL $u/SHA256SUMS -o ~/SHA256SUMS && (cd ~ && sha256sum -c SHA256SUMS --ignore-missing) && unzip -oq ~/RockstarRetryFixed-Linux.zip -d ~/rockstar-retry && chmod +x ~/rockstar-retry/linux/Start-Retry.sh ~/rockstar-retry/linux/RockstarRetryFixed.py && ~/rockstar-retry/linux/Start-Retry.sh
```

Download only:
```bash
curl -fLO https://github.com/NicolaeBlackfang/RockstarRetry/releases/download/v1.2.0/RockstarRetryFixed-Linux.zip
```

### Windows — download, verify, extract and run in one command

```powershell
$u='https://github.com/NicolaeBlackfang/RockstarRetry/releases/download/v1.2.0'; $z="$env:USERPROFILE\GTA-Retry-Fixed.zip"; irm "$u/GTA-Retry-Fixed.zip" -OutFile $z; $s=(irm "$u/SHA256SUMS") | Where-Object { $_ -match ' GTA-Retry-Fixed\.zip$' } | Select-Object -First 1; if ($s -and $s.Split()[0] -ne (Get-FileHash -Algorithm SHA256 -Path $z).Hash.ToLowerInvariant()) { throw 'Checksum mismatch' }; $d="$env:USERPROFILE\rockstar-retry"; Expand-Archive $z -DestinationPath $d -Force; & "$d\Start-Retry.cmd"
```

Download only:
```powershell
irm https://github.com/NicolaeBlackfang/RockstarRetry/releases/download/v1.2.0/GTA-Retry-Fixed.zip -OutFile GTA-Retry-Fixed.zip
```

## Usage

1. Open the Rockstar Games Launcher window.
2. Hover the cursor over the yellow **RETRY** button.
3. Press **F9** to toggle monitoring `ON - Monitoring` / `OFF - Paused`.
4. The helper clicks automatically, then waits 180 seconds before clicking again.
5. Press **Esc** for an immediate emergency stop.

## Safety and configuration (both builds)

Both builds support the same options. The original Windows executable is kept
as `windows/RockstarRetryFixed-original.exe`; `Start-Retry.cmd` runs the new
feature-rich build.

**Linux**
```bash
./Start-Retry.sh --dry-run                # log decisions, never click
./Start-Retry.sh --max-clicks 10          # stop after 10 clicks
./Start-Retry.sh --hover-ticks 2          # require 2 consecutive detections
./Start-Retry.sh --hotkey F8 --kill-key Esc
./Start-Retry.sh --verbose --headless
./Start-Retry.sh --config config.json    # JSON settings; see config.example.json
```

**Windows**
```powershell
RockstarRetryFixed.exe --dry-run
RockstarRetryFixed.exe --max-clicks 10
RockstarRetryFixed.exe --hover-ticks 2
RockstarRetryFixed.exe --hotkey F8 --kill-key Esc
RockstarRetryFixed.exe --verbose
RockstarRetryFixed.exe --config config.json
```

CLI flags override values from `config.json`. See [INSTALL.md](INSTALL.md) or
[windows/README.md](windows/README.md) for the full option list.

## Tests

The Linux build has 29 offline unit tests covering config validation and the
click/cooldown/hotkey/kill-key/dry-run/limit state machine — no X11 or game
needed:

```bash
python3 linux/test_rockstar_retry.py
```

`python3 linux/RockstarRetryFixed.py --selftest` is a shorter built-in check.
The Windows build is compile-verified with 0 warnings; it has not been run
against a real Rockstar Games Launcher here.

See [CHANGELOG.md](CHANGELOG.md) for release history.

## Acknowledgments

The original idea for this project came from **LordDracula**. The Linux port,
C# rewrite, packaging and documentation are maintained by **NicolaeBlackfang**.
See [CREDITS.md](CREDITS.md) for details.

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 NicolaeBlackfang
and LordDracula. You may use, modify and redistribute it as long as the license
notice is included.
