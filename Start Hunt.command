#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
echo "Skyhunt · Java Edition 26.3"
echo "One local batch. Press Control-C to pause, then double-click this file to continue."
./hunt scan --count 32768 --workers 4 --verify 5
echo "Results saved. Open Islands.html and choose Latest checks for this batch."
if [[ -t 0 ]]; then read -r -p "Press Return to finish." || true; fi
