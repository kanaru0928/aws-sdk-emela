#!/usr/bin/env bash
set -euo pipefail
models=f2a16bcdd62fa0e69a1c2a386c68e54150b63c9d
dest=${1:?Specify the destination parent directory}
if [[ -n ${AWS_MODELS:-} ]]; then
  source_dir=$(cd "$AWS_MODELS" && pwd)
  ln -s "$source_dir" "$dest/aws-models"
else
  extract=('*/codegen/sdk-codegen/aws-models/*')
  if [[ $(tar --version) == *'GNU tar'* ]]; then
    extract=(--wildcards "${extract[@]}")
  fi
  gh api "repos/aws/aws-sdk-go-v2/tarball/$models" |
    tar -xz -C "$dest" --strip-components 3 "${extract[@]}"
fi
