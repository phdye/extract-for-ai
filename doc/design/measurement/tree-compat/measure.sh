#!/bin/bash
# Regenerate this directory's transcript: results-<YYYY-MM-DD>.txt.
#
# Every input is named by the environment; nothing here knows a host.
#   PYTHON      a Python 3.12+ interpreter to seed the measurement venv
#   LOGS        the log directory the run is also written to
#   OLD_REF     a commit holding the extract-for-ai 1.2.0 release
# Optional:
#   VENV        the measurement venv (default $HOME/.venv/measure-tree-compat)
#   WORK        scratch (default $HOME/.cache/measure-tree-compat)
# The old package is taken from this repository's history at OLD_REF, the
# release before the change, with `git archive`; the new one is src/ of the
# checkout this directory sits in.  Both read test/fixture/pdf/pixels.pdf
# with no options but an empty configuration, so no operator file can
# change either tree.
set -u
for name in PYTHON LOGS OLD_REF; do
    if [ -z "${!name:-}" ]; then
        echo "measure: $name is not set; see the head of this script" >&2
        exit 2
    fi
done
here=$(cd -- "$(dirname -- "$0")" && pwd)
root=$(cd -- "$here/../../../.." && pwd)
native() { if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else printf '%s' "$1"; fi; }
venv=${VENV:-$HOME/.venv/measure-tree-compat}
stamp=$venv/.requirements-stamp
if [ ! -f "$stamp" ] || ! cmp -s "$here/requirements.txt" "$stamp"; then
    rm -rf -- "$venv"
    "$PYTHON" -m venv "$(native "$venv")" || exit 1
    py=$venv/Scripts/python.exe; [ -x "$py" ] || py=$venv/bin/python
    "$py" -m pip install -q -r "$(native "$here/requirements.txt")" || exit 1
    cp -- "$here/requirements.txt" "$stamp"
fi
py=$venv/Scripts/python.exe; [ -x "$py" ] || py=$venv/bin/python
work=${WORK:-$HOME/.cache/measure-tree-compat}
rm -rf -- "$work"; mkdir -p "$work/old" "$work/run-old" "$work/run-new" "$LOGS"
git -C "$root" archive "$OLD_REF" src | tar -x -C "$work/old" || exit 1
cp -- "$root/test/fixture/pdf/pixels.pdf" "$work/run-old/"
cp -- "$root/test/fixture/pdf/pixels.pdf" "$work/run-new/"
: > "$work/empty.toml"
sep=:; command -v cygpath >/dev/null 2>&1 && sep=';'
out=$here/results-$(date +%Y-%m-%d).txt
log=$LOGS/$(date +%Y-%m-%d.%H-%M-%S).txt
start=$(date +%s)
{
echo "script      tree-compat 1.0"
echo "date        $(date -Iseconds)"
echo "host        $(uname -srm)"
echo "python      $("$py" -c 'import sys,PIL,pypdf,importlib.metadata as m;print(sys.version.split()[0],"pillow",PIL.__version__,"pypdf",pypdf.__version__,"pypdfium2",m.version("pypdfium2"))')"
echo "old         $OLD_REF $(git -C "$root" log -1 --format=%s "$OLD_REF")"
echo "checkout    $(git -C "$root" rev-parse --short HEAD 2>/dev/null || echo unknown)"
for which in old new; do
    src=$work/old/src; [ "$which" = new ] && src=$root/src
    ( cd "$work/run-$which" && PYTHONPATH="$(native "$src")" \
        "$py" -m extract_for_ai.pdf_extract --config "$(native "$work/empty.toml")" \
        --terse pixels.pdf ) > "$work/run-$which.txt" 2>&1
    echo "$which        exit $? $(tail -1 "$work/run-$which.txt")"
done
"$py" "$(native "$here/tree_compat.py")" --old "$(native "$work/run-old/pixels")" \
    --new "$(native "$work/run-new/pixels")"
status=$?
echo "elapsed     $(( $(date +%s) - start ))s"
exit $status
} 2>&1 | tee "$log" > "$out"
status=${PIPESTATUS[0]}
echo "transcript $out"; echo "log $log"
exit $status
