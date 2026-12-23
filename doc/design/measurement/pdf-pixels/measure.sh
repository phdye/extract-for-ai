#!/bin/bash
# Regenerate this directory's transcript: results-<YYYY-MM-DD>.txt.
#
#   PYTHON      a Python 3.12+ interpreter to seed the measurement venv
#   FONTS       a directory holding times.ttf
#   TESSERACT   the tesseract program (OCRmyPDF finds it on PATH too)
#   LOGS        the log directory the run is also written to
# Optional:
#   PDFTOPPM    poppler's pdftoppm, when one is installed; its sibling
#               pdftocairo is used for the SVG question
#   VENV        default $HOME/.venv/measure-pdf-pixels
set -u
for name in PYTHON FONTS TESSERACT LOGS; do
    if [ -z "${!name:-}" ]; then
        echo "measure: $name is not set; see the head of this script" >&2
        exit 2
    fi
done
here=$(cd -- "$(dirname -- "$0")" && pwd)
native() { if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else printf '%s' "$1"; fi; }
venv=${VENV:-$HOME/.venv/measure-pdf-pixels}
stamp=$venv/.requirements-stamp
if [ ! -f "$stamp" ] || [ "$here/requirements.txt" -nt "$stamp" ]; then
    rm -rf -- "$venv"
    "$PYTHON" -m venv "$(native "$venv")" || exit 1
    py=$venv/Scripts/python.exe; [ -x "$py" ] || py=$venv/bin/python
    "$py" -m pip install -q -r "$(native "$here/requirements.txt")" || exit 1
    cp -- "$here/requirements.txt" "$stamp"
fi
py=$venv/Scripts/python.exe; [ -x "$py" ] || py=$venv/bin/python
work=${WORK:-$HOME/.cache/measure-pdf-pixels}
rm -rf -- "$work"; mkdir -p "$work" "$LOGS"
PATH=$PATH:$(dirname "$TESSERACT")
out=$here/results-$(date +%Y-%m-%d).txt
log=$LOGS/$(date +%Y-%m-%d.%H-%M-%S).txt
{
echo "script      pdf-pixels 1.4"
echo "date        $(date -Iseconds)"
echo "host        $(uname -srm)"
echo "python      $("$py" -c 'import sys;print(sys.version.split()[0])')"
echo "packages    $(grep -v '^#' "$here/requirements.txt" | tr '\n' ' ')"
if [ -n "${PDFTOPPM:-}" ]; then
    echo "pdftoppm    $("$PDFTOPPM" -v 2>&1 | head -1)"
else
    echo "pdftoppm    absent"
fi
"$py" "$(native "$here/make_fixture.py")" "$(native "$work/fixture.pdf")" "$(native "$FONTS")" || exit 1
echo "fixture     $(sha256sum "$work/fixture.pdf" | cut -c1-16)"
poppler=-; [ -n "${PDFTOPPM:-}" ] && poppler=$(native "$PDFTOPPM")
"$py" "$(native "$here/pdf_pixels.py")" "$(native "$work/fixture.pdf")" "$(native "$work")" \
    "$poppler" "$(native "$TESSERACT")"
cairo=-
for c in "$(dirname "${PDFTOPPM:-/nonexistent/x}")"/pdftocairo{.exe,}; do
    [ -x "$c" ] && { cairo=$(native "$c"); break; }
done
"$py" "$(native "$here/svg.py")" "$(native "$work/fixture.pdf")" "$(native "$work")" "$cairo"
} 2>&1 | tee "$log" > "$out"
status=${PIPESTATUS[0]}
echo "transcript $out"; echo "log $log"
exit $status
