#!/usr/bin/env bash
# One-command installer for Linux / macOS / WSL.
#
#   curl -fsSL https://raw.githubusercontent.com/NicolaeBlackfang/RockstarRetry/main/installers/install.sh | bash
#
# Environment overrides:
#   VERSION=v1.1.0  INSTALL_DIR=~/.local/share/rockstar-retry
set -euo pipefail

REPO="${REPO:-NicolaeBlackfang/RockstarRetry}"
VERSION="${VERSION:-v1.1.0}"
BASE="https://github.com/${REPO}/releases/download/${VERSION}"
INSTALL_DIR="${INSTALL_DIR:-${HOME}/.local/share/rockstar-retry}"

command -v curl >/dev/null || { echo "error: curl is required" >&2; exit 1; }
command -v unzip >/dev/null || { echo "error: unzip is required" >&2; exit 1; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "==> Downloading RockstarRetryFixed for Linux ${VERSION} from ${REPO}"
curl -fsSL "${BASE}/RockstarRetryFixed-Linux.zip" -o "${TMP}/RockstarRetryFixed-Linux.zip"

if command -v sha256sum >/dev/null && curl -fsSL "${BASE}/SHA256SUMS" -o "${TMP}/SHA256SUMS"; then
    (cd "$TMP" && sha256sum -c SHA256SUMS --ignore-missing) || {
        echo "error: checksum verification failed" >&2
        exit 1
    }
fi

mkdir -p "$INSTALL_DIR"
unzip -oq "${TMP}/RockstarRetryFixed-Linux.zip" -d "$TMP/pkg"
cp -f "$TMP/pkg/linux/"* "$INSTALL_DIR/"
for doc in LICENSE CREDITS.md config.example.json CHANGELOG.md; do
    if [ -f "$TMP/pkg/$doc" ]; then
        cp -f "$TMP/pkg/$doc" "$INSTALL_DIR/"
    fi
done
chmod +x "$INSTALL_DIR/Start-Retry.sh" "$INSTALL_DIR/RockstarRetryFixed.py"

mkdir -p "${HOME}/.local/bin"
ln -sf "${INSTALL_DIR}/Start-Retry.sh" "${HOME}/.local/bin/rockstar-retry"

mkdir -p "${HOME}/.local/share/applications"
cat > "${HOME}/.local/share/applications/rockstar-retry.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Rockstar Retry
Comment=Auto-click the Rockstar Games Launcher RETRY button
Exec=${INSTALL_DIR}/Start-Retry.sh
Terminal=false
Categories=Game;Utility;
EOF

echo
echo "Installed to: ${INSTALL_DIR}"
echo "Run with:     ${HOME}/.local/bin/rockstar-retry"
echo "              (or just 'rockstar-retry' if ~/.local/bin is on your PATH)"
echo "GUI needs tkinter (python3-tk). Without it, 'rockstar-retry --headless' works."
