#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
./scripts/runtime.sh
mkdir -p target/check
manifests=(*/Pome.toml)
summary=$(awk -v services="${#manifests[@]}" '
  NF != 3 || seen[$1]++ || modules[$2]++ || $3 !~ /^[1-9][0-9]*$/ { exit 1 }
  { total += $3 }
  END {
    if (!NR || NR != services) exit 1
    print NR " services, " total " operations"
  }
' scripts/services.txt) || { echo "Invalid service list or Pome count mismatch" >&2; exit 1; }

check_service() {
  local service=$1 expected=$2
  cd "$service" || return 1
  local count
  count=$(awk '/^pub effect / { active=1 } active && /^}/ { exit }
               active && /^  suspend fn / { n++ } END { print n+0 }' src/lib.emel)
  if [[ $count != "$expected" ]]; then
    echo "expected $expected operations, found $count"
    return 1
  fi
  emela pome install && emela check || return 1
  if [[ -d test ]]; then emela test --reporter agent; fi
}
export -f check_service
awk '{ print $1, $3 }' scripts/services.txt | xargs -n 2 -P "${JOBS:-4}" bash -c '
  log="$PWD/target/check/$1.log"
  if check_service "$1" "$2" >"$log" 2>&1; then
    echo "$1 OK"
  else
    echo "$1 FAILED" >&2
    cat "$log" >&2
    exit 1
  fi
' _
(cd examples/identity && emela pome install && emela check && emela build)
echo "$summary and identity example checked"
