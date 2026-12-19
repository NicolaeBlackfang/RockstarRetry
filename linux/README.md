# RockstarRetryFixed for Linux

This is a Linux port of the Windows tool in `../windows/`. It keeps the same
behaviour:

- Small always-on-top window titled **Rockstar Retry** (top-right of the screen)
- **F9** toggles monitoring ON / OFF (`ON - Monitoring` / `OFF - Paused`)
- Only acts while the cursor is over a window titled **Rockstar Games Launcher**
- Samples a 24x16 pixel box around the cursor for the yellow RETRY button
- Clicks when at least 55% of the sampled pixels are yellow, and only if the
  mouse stayed still on the same window
- 180 second cooldown after each click

## Requirements

- Python 3 (standard library only — no pip packages needed)
- An X11 session, or XWayland (the display must be set in `DISPLAY`)
- `libX11` and, for clicking, `libXtst` (both standard on X11 desktops).
  If `libXtst` is missing, `xdotool` is used as a fallback.
- `tkinter` for the GUI (`python3-tk` on Debian/Ubuntu, `tk` on Arch/Fedora).
  Without it the app automatically falls back to a headless console mode.
- `ffmpeg` is an optional fallback for screen capture if `XGetImage` fails.

## Usage

```bash
chmod +x Start-Retry.sh
./Start-Retry.sh                 # GUI mode (default)
./Start-Retry.sh --headless      # console mode, logs status changes
```

Optional flags:

```
--config PATH       JSON settings (default: ./config.json if present)
--interval MS       monitor poll interval in milliseconds
--cooldown SECONDS  seconds to wait after a click
--threshold 0..1    fraction of yellow pixels required
--hotkey KEY        toggle key: F8-F12, Esc, Pause, Scroll_Lock (default F9)
--kill-key KEY      emergency stop key (default Esc)
--launcher-title T  window title to watch
--hover-ticks N     consecutive detections before clicking
--max-clicks N      stop after N clicks (0 = unlimited)
--dry-run           log decisions without clicking
--verbose           debug-level decision logs
--version           print version
--selftest          run built-in checks and exit
```

Copy `../config.example.json` to `config.json` to configure without flags. CLI
flags override the config file.

## Notes

- Hover the mouse over the yellow **RETRY** button in the Rockstar Games
  Launcher window and leave it there. The helper clicks automatically when the
  button appears.
- On a Wayland-only session the launcher must be running under XWayland (e.g.
  Wine/Proton), since X11 is used to read the screen and input state.
- The original Windows build (`../windows/Start-Retry.cmd` and
  `../windows/RockstarRetryFixed.exe`) is left untouched.

## Credits and license

Original idea by **LordDracula**. Linux port by **NicolaeBlackfang**.
Licensed under the MIT License, Copyright (c) 2026 NicolaeBlackfang and
LordDracula. See `../CREDITS.md` and `../LICENSE` in the repository root.
