#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
generator=${SMITHY_EMELA:-.context/tmp/smithy-emela}
if [[ ! -f $generator/build.sbt || ! -d $generator/sdk ]]; then
  echo 'Set SMITHY_EMELA to a smithy-emela checkout with the sdk/generate task.' >&2
  exit 1
fi

mkdir -p target
work=$(mktemp -d "$PWD/target/codegen.XXXXXXXX")
trap 'rm -rf "$work"' EXIT

./scripts/aws-models.sh "$work"
missing=0
while read -r service _; do
  if [[ ! -f "$work/aws-models/$service.json" ]]; then
    echo "Missing AWS service model: $service" >&2
    missing=1
  fi
done < scripts/services.txt
if (( missing )); then exit 1; fi

if [[ -n ${SMITHY_TRAITS:-} ]]; then
  traits=$(cd "$SMITHY_TRAITS" && pwd)
  ln -s "$traits" "$work/traits"
else
  mkdir "$work/smithy" "$work/traits"
  gh api repos/smithy-lang/smithy/tarball/1.75.1 |
    tar -xz -C "$work/smithy" --strip-components 1
  for module in smithy-aws-{traits,endpoints,cloudformation-traits,iam-traits,smoke-test-model} \
                smithy-protocol-traits smithy-rules-engine smithy-smoke-test-traits smithy-waiters
  do
    cp "$work/smithy/$module/src/main/resources/META-INF/smithy/"*.smithy "$work/traits/"
  done
fi

export AWS_MODELS="$work/aws-models" SMITHY_TRAITS="$work/traits" SDK_OUTPUT="$work/generated"
(cd "$generator" && sbt --server --batch sdk/generate)
(
  cd "$SDK_OUTPUT"
  awk '{ print $1 "/src" }' scripts/services.txt | xargs -n 1 -P "${JOBS:-4}" emela fmt
)
while read -r service _; do
  mkdir -p "$service/src"
  cp "$SDK_OUTPUT/$service/Pome.toml" "$service/"
  cp "$SDK_OUTPUT/$service/src/"{lib,types}.emel "$service/src/"
done < "$SDK_OUTPUT/scripts/services.txt"
cp "$SDK_OUTPUT/scripts/services.txt" scripts/
