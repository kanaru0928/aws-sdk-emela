#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
revision=fbce9ced49d9afee1fd0037133d9f98939022ca5
dest=target/aws-emela-runtime
if [[ -f $dest/.revision && $(cat "$dest/.revision") == "$revision" ]]; then
  exit 0
fi
if [[ -e $dest || -L $dest ]]; then
  echo "Existing $dest is not the pinned runtime. Move it aside first." >&2
  exit 1
fi
mkdir -p target
work=$(mktemp -d target/runtime.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
if [[ -n ${AWS_EMELA_RUNTIME:-} ]]; then
  git -C "$AWS_EMELA_RUNTIME" archive "$revision" | tar -x -C "$work"
else
  gh api "repos/kanaru0928/aws-emela-runtime/tarball/$revision" |
    tar -xz -C "$work" --strip-components 1
fi
test -f "$work/sigv4/Pome.toml"
echo "$revision" > "$work/.revision"
mv "$work" "$dest"
