#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p .build
root=$PWD
if [[ ${1:-all} != java ]]; then
  for s in terrainnoise generator layers noise biomes biomenoise; do
    obj=.build/$s.o
    if [[ ! -e $obj || vendor/terrain/$s.c -nt $obj || -n "$(find vendor/terrain -name '*.h' -newer "$obj" -print -quit)" ]]; then
      clang -std=gnu2x -O3 -ffp-contract=off -fwrapv -c vendor/terrain/$s.c -o "$obj"
    fi
  done
  clang++ -std=c++20 -O3 -ffp-contract=off -fwrapv -Ivendor/terrain -Wall -Wextra src/scout.cpp .build/*.o -o .build/scout
fi
if [[ ${1:-all} != native ]]; then
  java_home=${SKY_JDK:-$(/usr/libexec/java_home -v 26)}
  mc="${SKY_MC:-$HOME/Library/Application Support/minecraft}"
  cp="$mc/versions/26.3/26.3.jar"
  test -f "$cp" && [[ $(shasum "$cp" | cut -d' ' -f1) == e877b6a07acd633fb3bb475002175cec036e7b87 ]] || { echo "Install vanilla Java 26.3 first."; exit 1; }
  while read -r lib; do
    if [[ -f "$mc/libraries/$lib" ]]; then cp="$cp:$mc/libraries/$lib"; fi
  done < <(jq -r '.libraries[].downloads.artifact.path' "$mc/versions/26.3/26.3.json" | grep -vE 'natives-(linux|windows)|linux-|osx-x86_64')
  echo "$java_home/bin/java" >.build/java_path
  echo "$cp:$root/.build" >.build/classpath
  "$java_home/bin/javac" -proc:none -cp "$cp" -d .build src/*.java
fi
