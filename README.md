# RockstarRetryFixed

A small helper that watches the Rockstar Games Launcher and clicks its yellow
**RETRY** button automatically, with a cooldown between clicks.

## Contents

| Folder | Platform | Files |
|--------|----------|-------|
| `working/` | Windows | `Start-Retry.cmd`, `RockstarRetryFixed.exe` (extracted from `GTA-Retry-Fixed.zip`) |
| `linux/` | Linux | `RockstarRetryFixed.py`, `Start-Retry.sh`, `README.md` |

The original Windows build is kept as-is. The Linux build reimplements the same
behaviour using only Python's standard library (X11 via `ctypes`).

## Quick start

- **Windows:** run `working/Start-Retry.cmd`
- **Linux:** run `linux/Start-Retry.sh` (see `linux/README.md` for requirements)

Both versions: hover over the yellow RETRY button in Rockstar Games Launcher and
press **F9** to toggle monitoring.
