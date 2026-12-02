#!/bin/bash
# Disassemble a raw firmware image (Thumb, flash base 0x08000000) between two addresses.
# usage: disasm.sh IMAGE.bin START STOP     e.g. disasm.sh fw.bin 0x08000500 0x08000600
set -euo pipefail
IMG=$(cd "$(dirname "$0")/../.." && python3 -c 'import json; print(json.load(open("build.json"))["image"])')
FILE=$(realpath "$1")
docker run --rm -v "$(dirname "$FILE")":/w:ro "$IMG" arm-none-eabi-objdump -D -b binary -marm -Mforce-thumb \
  --adjust-vma=0x08000000 --start-address="$2" --stop-address="$3" "/w/$(basename "$FILE")" | tail -n +8
