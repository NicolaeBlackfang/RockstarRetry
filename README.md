## RockstarRetry

Auto-click the yellow **RETRY** button in the Rockstar Games Launcher, with a
180-second cooldown. Available for Windows and Linux.

## Folder structure

```
RockstarRetry/
├── README.md                  this file
├── INSTALL.md                 full installation guide
├── LICENSE                    MIT license
├── CREDITS.md                 original idea and contributor credits
├── installers/                one-command installers
│   ├── install.sh             Linux / macOS / WSL
│   └── install.ps1            Windows (PowerShell)
├── packages/                  ready-to-download archives
│   ├── linux/RockstarRetryFixed-Linux.zip
│   └── windows/GTA-Retry-Fixed.zip
├── linux/                     Linux source
│   ├── RockstarRetryFixed.py
│   ├── Start-Retry.sh
│   └── README.md
└── windows/                   Windows source (extracted from the original zip)
    ├── RockstarRetryFixed.exe
    └── Start-Retry.cmd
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

## Direct download from GitHub (no installer)

### Linux — download, extract and run in one command

```bash
curl -fsSL https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/packages/linux/RockstarRetryFixed-Linux.zip -o ~/rockstar-retry-linux.zip && unzip -oq ~/rockstar-retry-linux.zip -d ~/rockstar-retry && chmod +x ~/rockstar-retry/linux/Start-Retry.sh ~/rockstar-retry/linux/RockstarRetryFixed.py && ~/rockstar-retry/linux/Start-Retry.sh
```

Download only:
```bash
curl -fLO https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/packages/linux/RockstarRetryFixed-Linux.zip
```

### Windows — download, extract and run in one command

```powershell
$u='https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/packages/windows/GTA-Retry-Fixed.zip'; $z="$env:USERPROFILE\rockstar-retry-windows.zip"; $d="$env:USERPROFILE\rockstar-retry"; irm $u -OutFile $z; Expand-Archive $z -DestinationPath $d -Force; & "$d\Start-Retry.cmd"
```

Download only:
```powershell
irm https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/packages/windows/GTA-Retry-Fixed.zip -OutFile GTA-Retry-Fixed.zip
```

## Usage

1. Open the Rockstar Games Launcher window.
2. Hover the cursor over the yellow **RETRY** button.
3. Press **F9** to toggle monitoring `ON - Monitoring` / `OFF - Paused`.
4. The helper clicks automatically, then waits 180 seconds before clicking again.

See [INSTALL.md](INSTALL.md) for requirements, overrides and uninstall steps.

## Acknowledgments

The original idea for this project came from **LordDracula**. The Linux port,
packaging and documentation are maintained by **NicolaeBlackfang**. See
[CREDITS.md](CREDITS.md) for details.

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 NicolaeBlackfang
and LordDracula. You may use, modify and redistribute it as long as the license
notice is included.
