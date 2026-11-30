#!/bin/sh
# make_pdf.sh - print the v2.0 sheet set to one A3-landscape PDF (hardware/v2/schematic-v2.pdf).
# Needs Chromium (headless) and pdfunite (poppler-utils). Run after gen_board.py.
#   CHROME=/path/to/chrome sh hardware/v2/make_pdf.sh
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
CHROME=${CHROME:-$(command -v chromium || command -v chromium-browser || command -v google-chrome || true)}
[ -n "$CHROME" ] || { echo "make_pdf.sh: set CHROME to a Chromium binary" >&2; exit 2; }
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
for svg in "$HERE"/sheets/sheet*.svg; do
  name=$(basename "$svg" .svg)
  cat > "$TMP/$name.html" <<HTML
<!doctype html><meta charset="utf-8"><style>@page{size:420mm 297mm;margin:0}
html,body{margin:0}img{width:420mm;height:297mm;display:block}</style><img src="file://$svg">
HTML
  "$CHROME" --headless=new --no-sandbox --disable-gpu --no-pdf-header-footer \
    --print-to-pdf="$TMP/$name.pdf" "file://$TMP/$name.html" >/dev/null 2>&1
done
pdfunite "$TMP"/sheet*.pdf "$HERE/schematic-v2.pdf"
echo "wrote $HERE/schematic-v2.pdf"
