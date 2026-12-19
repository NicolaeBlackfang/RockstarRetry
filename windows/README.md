# RockstarRetryFixed for Windows

Auto-clicks the yellow **RETRY** button in the Rockstar Games Launcher, with a
180-second cooldown. Version 1.2.0.

`RockstarRetryFixed.exe` is built from the C# source in `../windows-src/` and
has the same options as the Linux build. The original executable is preserved
as `RockstarRetryFixed-original.exe` and is not modified.

## Requirements

- Windows 7 or newer
- .NET Framework 4.0 or newer (preinstalled on Windows 10/11)

## Run

Double-click `Start-Retry.cmd`, or run `RockstarRetryFixed.exe` directly.

1. Open the Rockstar Games Launcher window.
2. Hover the cursor over the yellow **RETRY** button.
3. Press **F9** to toggle `ON - Monitoring` / `OFF - Paused`.
4. The helper clicks, then waits 180 seconds before clicking again.
5. Press **Esc** for an immediate emergency stop.

The small always-on-top window shows the status, a Turn OFF/ON button, and the
number of clicks made this session.

## Command-line options

```
--config PATH          JSON settings file (default: config.json beside the exe)
--dry-run              log decisions without clicking
--verbose              write DEBUG lines to the log
--hotkey KEY           toggle key: F8-F12, Esc, Pause, Scroll_Lock (default F9)
--kill-key KEY         emergency stop key (default Esc)
--launcher-title TEXT  window title to watch
--hover-ticks N        consecutive detections before clicking (default 1)
--max-clicks N         stop after N clicks, 0 = unlimited (default 0)
--interval MS          monitor interval in milliseconds (default 1000)
--cooldown SECONDS     wait after a click (default 180)
--threshold 0..1       yellow fraction needed (default 0.55)
--version              show version
```

Flags override values from `config.json`. Copy `config.example.json` to
`config.json` and edit it to configure the helper without flags.

## Log

A `rockstar-retry.log` file is written next to the executable with each start,
stop, click and (with `--verbose`) every decision. Logging failures never stop
the helper.

## Credits and license

Original idea by **LordDracula**; Linux port, C# rewrite and maintenance by
**NicolaeBlackfang**. MIT licensed — see `LICENSE` and `CREDITS.md`.
