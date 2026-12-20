#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if [ "${1:-}" = "--firmware" ]; then
  python tools/build_firmware.py --verify build/FoloToy-AI-Passport-full.bin
fi
python tools/test_all.py
