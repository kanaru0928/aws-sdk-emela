#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
case ${1:-emulator} in
  emulator|smoke) suite=${1:-emulator} ;;
  *) echo "Usage: $0 [emulator|smoke]" >&2; exit 2 ;;
esac

engine=${CONTAINER_ENGINE:-podman}
image=${EMULATOR_IMAGE:-localhost/aws-sdk-emela-test:lts}
"$engine" info >/dev/null
./scripts/runtime.sh
umask 077
work=$(mktemp -d "$PWD/target/integration.XXXXXXXX")
container=
cleanup() {
  if [[ -n $container ]]; then
    "$engine" stop -t 3 "$container" >/dev/null || echo "Check container $container" >&2
  fi
  rm -rf "$work"
}
trap cleanup EXIT
trap 'exit 130' INT TERM
if [[ $suite == smoke ]]; then
  ./scripts/aws-models.sh "$work"
  export AWS_MODELS="$work/aws-models"
fi

if [[ -z ${EMULATOR_IMAGE:-} ]] && ! "$engine" image inspect "$image" >/dev/null 2>&1; then
  case $(uname -m) in
    arm64|aarch64) arch=aarch64 ;;
    x86_64) arch=x86_64 ;;
    *) echo 'Set EMULATOR_IMAGE for this architecture' >&2; exit 1 ;;
  esac
  "$engine" build --build-arg "ARCH=$arch" -t "$image" - < scripts/Containerfile
fi

container=$("$engine" run --rm -d --memory=2g -p 127.0.0.1::9297 "$image" \
  --port 9297 --auth on --telemetry off)
port=$("$engine" port "$container" 9297/tcp)
[[ $port =~ ^127\.0\.0\.1:([0-9]+)$ ]] || exit 1
port=${BASH_REMATCH[1]}
echo "$port" > "$work/port"
"$engine" exec "$container" aws-emulator --version
for ((i=0; i<60; i++)); do
  if "$engine" exec "$container" cat /home/emulator/.aws/emulator/9297/ca.pem > "$work/ca.pem" 2>/dev/null &&
     curl --noproxy '*' -fs --max-time 2 --cacert "$work/ca.pem" "https://127.0.0.1:$port/__admin/health" >/dev/null; then
    break
  fi
  sleep 0.5
done
if (( i == 60 )); then echo 'AWS Emulator did not become ready' >&2; exit 1; fi
"$engine" exec "$container" cat /home/emulator/.aws/emulator/9297/emulator_credentials > "$work/credentials"
cp scripts/emulator/local.mjs "$work/"
EMULATOR_DIR="$work" "./scripts/$suite/run.sh"
