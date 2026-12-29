#!/usr/bin/env bash
set -euo pipefail
emulator=$(cd "${EMULATOR_DIR:?Set EMULATOR_DIR to a fresh AWS Emulator instance directory}" && pwd)
cd "$(dirname "$0")"
cmp local.mjs "$emulator/local.mjs"
emela pome install
emela build

failed=0
for service in sts s3 dynamodb secrets-manager lambda cloudwatch ec2; do
  if node --import "$emulator/local.mjs" target/emela/js/main.mjs "$service"; then
    echo "$service OK"
  else
    echo "$service FAILED" >&2
    failed=1
  fi
done
exit "$failed"
