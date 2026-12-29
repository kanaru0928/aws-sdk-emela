#!/usr/bin/env bash
set -euo pipefail
dest=${1:?Specify the destination parent directory}
if [[ -n ${AWS_MODELS:-} ]]; then
  source_dir=$(cd "$AWS_MODELS" && pwd)
  ln -s "$source_dir" "$dest/aws-models"
  exit 0
fi

repo=repos/aws/api-models-aws
models=$(cat "$(dirname "$0")/aws-models.rev")
mkdir "$dest/aws-models" "$dest/api-models"
gh api "$repo/tarball/$models" | tar -xz -C "$dest/api-models" --strip-components 1
for file in "$dest"/api-models/models/*/service/*/*.json; do
  service=${file#"$dest"/api-models/models/}
  output="$dest/aws-models/${service%%/*}.json"
  [[ ! -e $output ]] || { echo "Duplicate service: $output" >&2; exit 1; }
  mv "$file" "$output"
done

# These two services were removed upstream after this revision.
previous=b62fee37db08daa9e8155b8217b59c755bf40ea0
for entry in lookoutequipment/2020-12-15 proton/2020-07-20; do
  service=${entry%/*}
  [[ ! -e "$dest/aws-models/$service.json" ]] || continue
  version=${entry#*/}
  gh api -H 'Accept: application/vnd.github.raw+json' \
    "$repo/contents/models/$service/service/$version/$service-$version.json?ref=$previous" \
    > "$dest/aws-models/$service.json"
done
