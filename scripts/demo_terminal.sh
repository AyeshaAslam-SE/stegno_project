#!/usr/bin/env bash
# Ubuntu terminal demo. Uses the SAME backend as the GUI (stegno.core.service).
# Usage: scripts/demo_terminal.sh /path/to/photo.png     (set DEMO_AUTO=1 to skip pauses)
set -e
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
COVER=${1:?usage: $0 photo.png}
OUT=${OUT:-/tmp/stegno_demo_stego.png}
export STEGNO_PASSWORD="${STEGNO_PASSWORD:-correct horse battery}"
pause() { [ -n "$DEMO_AUTO" ] || read -r -p "--- press Enter ---"; echo; }

echo "### 1. Original image and its capacity"; ls -l "$COVER"; $PY -m stegno info "$COVER"; pause
echo "### 2. Encrypt and hide a message (same code the GUI calls)"
$PY -m stegno encode --cover "$COVER" --out "$OUT" --message "Meeting moved to 9pm. Bring the documents."; pause
echo "### 3. What actually changed in the picture?"; ls -l "$OUT"; $PY scripts/diff_images.py "$COVER" "$OUT"; pause
echo "### 4. Does the detector see it?"; $PY -m stegno analyze "$OUT"; pause
echo "### 5. Extract with the correct password"; $PY -m stegno decode --stego "$OUT"; pause
echo "### 6. Extract with a WRONG password"
STEGNO_PASSWORD="not the password" $PY -m stegno decode --stego "$OUT" || true; pause
echo "### 7. Activity log (hash-chained)"; $PY -m stegno history --limit 6
echo; echo "Now open the GUI:  $PY main.py   and load $OUT on the Extract page."
