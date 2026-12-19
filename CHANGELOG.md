# Changelog

## Unreleased

- Fixed config validation: booleans are no longer accepted as integers, and
  CLI overrides are validated with the same rules as `config.json`.
- Added 29 offline unit tests for config validation and the Linux state machine
  (`linux/test_rockstar_retry.py`).
- Hardened the C# build: culture-invariant number parsing and a check on
  `GetWindowText`.

## 1.2.0

- **Windows feature parity:** published the C# source under `windows-src/` and
  rebuilt `RockstarRetryFixed.exe` with config files, `--dry-run`, configurable
  hotkey and kill key, hover confirmation, click limit, click counter, logging
  and `--version`. Targets .NET Framework 4.0.
- The original Windows executable is preserved as `windows/RockstarRetryFixed-original.exe`.
- Windows package now includes `config.example.json`, `README.md` and the
  license/credits files.
- `Start-Retry.cmd` now launches the feature-rich build.
- Linux app version bumped to 1.2.0.

## 1.1.0

- Added JSON configuration file support (`config.json`, `--config`) with
  an example at `config.example.json`.
- Added `--dry-run` mode: logs every decision without clicking.
- Added configurable `--hotkey` (default `F9`) and `--kill-key` (default `Esc`)
  emergency stop.
- Added `--hover-ticks` so a button must be detected on several consecutive
  ticks before a click.
- Added `--max-clicks` session limit and a click counter in the GUI/logs.
- Added structured logging and `--verbose` debug output.
- Added `--version`.
- Downloads now come from versioned GitHub Releases with `SHA256SUMS`.

## 1.0.0

- Initial release: Windows build from the original zip and a Linux port with
  one-command installers, MIT license and credits.
