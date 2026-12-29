#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
: "${AWS_MODELS:?Set AWS_MODELS to the directory containing the pinned AWS JSON models}"
: "${EMULATOR_DIR:?Start an isolated AWS Emulator and provide the directory containing local.mjs}"
cmp scripts/emulator/local.mjs "$EMULATOR_DIR/local.mjs"
./scripts/runtime.sh
exec python3 -B scripts/smoke/run.py
