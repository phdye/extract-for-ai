#!/bin/bash
# Regenerate this directory's transcript: results-<YYYY-MM-DD>.txt.
#
# Every input is named by the environment; nothing here knows a host.
#   TESSERACT   the tesseract program, with its own eng model
#   FFMPEG      ffmpeg
#   PYTHON      a Python 3.12+ interpreter to seed the measurement venv
#   LOGS        the log directory the run is also written to
# Optional:
#   VENV        the measurement venv (default $HOME/.venv/measure-crop-check)
#   WORK        where the sampled frames go (default $HOME/.cache/measure-crop-check)
# The fixtures are the suite's, test/fixture/screencast/, and the package
# is read from src/ of this checkout: the states are the ones the tool finds.
set -u
for name in TESSERACT FFMPEG PYTHON LOGS; do
    if [ -z "${!name:-}" ]; then
        echo "measure: $name is not set; see the head of this script" >&2
        exit 2
    fi
done
here=$(cd -- "$(dirname -- "$0")" && pwd)
root=$(cd -- "$here/../../../.." && pwd)
native() { if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else printf '%s' "$1"; fi; }
venv=${VENV:-$HOME/.venv/measure-crop-check}
stamp=$venv/.requirements-stamp
if [ ! -f "$stamp" ] || ! cmp -s "$here/requirements.txt" "$stamp"; then
    rm -rf -- "$venv"
    "$PYTHON" -m venv "$(native "$venv")" || exit 1
    py=$venv/Scripts/python.exe; [ -x "$py" ] || py=$venv/bin/python
    "$py" -m pip install -q -r "$(native "$here/requirements.txt")" || exit 1
    cp -- "$here/requirements.txt" "$stamp"
fi
py=$venv/Scripts/python.exe; [ -x "$py" ] || py=$venv/bin/python
work=${WORK:-$HOME/.cache/measure-crop-check}
mkdir -p "$work" "$LOGS"
out=$here/results-$(date +%Y-%m-%d).txt
log=$LOGS/$(date +%Y-%m-%d.%H-%M-%S).txt
start=$(date +%s)
{
echo "script      crop-check 1.0"
echo "date        $(date -Iseconds)"
echo "host        $(uname -srm)"
echo "tesseract   $("$TESSERACT" --version 2>&1 | head -1)"
echo "ffmpeg      $("$FFMPEG" -version 2>&1 | head -1 | cut -d' ' -f1-3)"
echo "python      $("$py" -c 'import sys,PIL;print(sys.version.split()[0],"pillow",PIL.__version__)')"
echo "checkout    $(git -C "$root" rev-parse --short HEAD 2>/dev/null || echo unknown)"
"$py" "$(native "$here/crop_check.py")" --tesseract "$(native "$TESSERACT")" \
    --ffmpeg "$(native "$FFMPEG")" --fixtures "$(native "$root/test/fixture/screencast")" \
    --work "$(native "$work")"
status=$?
echo "elapsed     $(( $(date +%s) - start ))s"
exit $status
} 2>&1 | tee "$log" > "$out"
status=${PIPESTATUS[0]}
echo "transcript $out"; echo "log $log"
exit $status
