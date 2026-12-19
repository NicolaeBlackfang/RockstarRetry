#!/usr/bin/env bash
# Launch the Linux build of RockstarRetryFixed.
set -e
cd "$(dirname "$0")"
exec python3 RockstarRetryFixed.py "$@"
