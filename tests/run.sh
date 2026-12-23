#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
java=$(cat .build/java_path)
cp=$(cat .build/classpath)
"${java%/java}/javac" -proc:none -cp "$cp" -d .build tests/GeometryTest.java
"$java" -cp "$cp" GeometryTest
for seed in -214726972146453730 11297487; do
  match=$(SKY_WIDE=1 .build/scout "$seed" 1 0 0 384 16 92 2>.build/test-stats)
  echo "$match" | awk -F, -v seed="$seed" '$1==seed&&$2>15000{ok=1}END{exit !ok}'
done
if .build/scout 9223372036854775807 2 0 0 64 16 92 >/dev/null 2>&1; then exit 1; fi
echo "Both reference locations and the signed-seed limit passed"
uv run --frozen --offline python src/audit.py
