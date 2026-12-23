#!/bin/bash
# Regenerate this directory's transcript: results-<YYYY-MM-DD>.txt.
#
# Every input is named by the environment; nothing here knows a host.
#   TESSERACT   the tesseract program
#   FFMPEG      ffmpeg
#   PYTHON      a Python 3.12+ interpreter to seed the measurement venv
#   TESSDATA    a directory for the model sets (fetch-tessdata.sh fills it)
#   FONTS       a directory holding segoeui, calibri, consola, arial .ttf
#   LOGS        the log directory the run is also written to
# Optional:
#   VENV        the measurement venv (default $HOME/.venv/measure-ocr-reading)
#   JOBS        parallel readers (default: nproc)
#   ONLY        which questions (default q1,q3,q5,q4)
set -u
for name in TESSERACT FFMPEG PYTHON TESSDATA FONTS LOGS; do
    if [ -z "${!name:-}" ]; then
        echo "measure: $name is not set; see the head of this script" >&2
        exit 2
    fi
done
here=$(cd -- "$(dirname -- "$0")" && pwd)
native() { if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else printf '%s' "$1"; fi; }
venv=${VENV:-$HOME/.venv/measure-ocr-reading}
stamp=$venv/.requirements-stamp
if [ ! -f "$stamp" ] || [ "$here/requirements.txt" -nt "$stamp" ]; then
    rm -rf -- "$venv"
    "$PYTHON" -m venv "$(native "$venv")" || exit 1
    py=$venv/Scripts/python.exe; [ -x "$py" ] || py=$venv/bin/python
    "$py" -m pip install -q -r "$(native "$here/requirements.txt")" || exit 1
    cp -- "$here/requirements.txt" "$stamp"
fi
py=$venv/Scripts/python.exe; [ -x "$py" ] || py=$venv/bin/python
"$here/fetch-tessdata.sh" >/dev/null || exit 1
work=${WORK:-$HOME/.cache/measure-ocr-reading}
mkdir -p "$work" "$LOGS"
out=$here/results-$(date +%Y-%m-%d).txt
log=$LOGS/$(date +%Y-%m-%d.%H-%M-%S).txt
start=$(date +%s)
{
echo "script      ocr-reading 1.3"
echo "date        $(date -Iseconds)"
echo "host        $(uname -srm)"
echo "tesseract   $("$TESSERACT" --version 2>&1 | head -1)"
echo "ffmpeg      $("$FFMPEG" -version 2>&1 | head -1 | cut -d' ' -f1-3)"
echo "python      $("$py" -c 'import sys,PIL;print(sys.version.split()[0],"pillow",PIL.__version__)')"
echo "models      $(cut -f1,3 "$here/tessdata.tsv" | grep -v '^#' | tr '\t\n' ' ')"
"$py" "$(native "$here/ocr_reading.py")" --tesseract "$(native "$TESSERACT")" \
    --ffmpeg "$(native "$FFMPEG")" --tessdata "$(native "$TESSDATA")" \
    --fonts "$(native "$FONTS")" --work "$(native "$work")" \
    --jobs "${JOBS:-$(nproc)}" --only "${ONLY:-q1,q5}"
status=$?
if [ -f "$here/coverage.py" ] && case ",${ONLY:-q4}," in *,q4,*) true;; *) false;; esac; then
    "$py" "$(native "$here/coverage.py")" --tesseract "$(native "$TESSERACT")" \
        --tessdata "$(native "$TESSDATA")" --fonts "$(native "$FONTS")" \
        --work "$(native "$work")" || status=1
fi
echo "elapsed     $(( $(date +%s) - start ))s"
exit $status
} 2>&1 | tee "$log" > "$out"
status=${PIPESTATUS[0]}
echo "transcript $out"; echo "log $log"
exit $status
