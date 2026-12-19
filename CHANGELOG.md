# Changelog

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
