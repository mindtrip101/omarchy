#!/usr/bin/env bash
# Read-only. Output contains local hardware identifiers; do not publish it.
set -euo pipefail

if (( $# != 0 )); then
  printf '%s\n' 'Usage: bash nvme-preflight.sh (no arguments)' >&2
  exit 2
fi

echo "Read-only disk inventory. No device will be selected, mounted or modified."
echo "Keep serials and WWNs private. Match the intended Linux disk by a stable"
echo "identifier, not its /dev/nvme name alone; stop if the match is ambiguous."
lsblk --nodeps --paths --bytes --pairs --output NAME,TYPE,TRAN,SIZE,MODEL,SERIAL,WWN,RO
printf '\nPartition layout (for cross-checking only):\n'
lsblk --paths --output NAME,TYPE,SIZE,FSTYPE,PARTTYPE,MOUNTPOINTS
