#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
# Avoid generating worlds in a cloud-synced folder. Only retain the measurements.
scratch=$(mktemp -d "${TMPDIR:-/tmp}/skyhunt.XXXXXXXX")
trap 'rm -rf "$scratch"' EXIT
java=$(cat .build/java_path)
cp=$(cat .build/classpath)
(
  cd "$scratch"
  "$java" -Xmx4g -XX:ActiveProcessorCount=5 -Djava.awt.headless=true --enable-native-access=ALL-UNNAMED -cp "$cp" "$@"
)
