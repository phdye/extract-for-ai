#!/bin/bash
# Regenerate this directory's transcript: results-<YYYY-MM-DD>.txt.
#
# Every input is named by the environment; nothing here knows a host.
#   PYTHON      a Python 3.12+ interpreter to seed the measurement venv
#   LOGS        the log directory the run is also written to
# Optional:
#   VENV        the measurement venv (default $HOME/.venv/measure-dispatch-cost)
#   WORK        scratch (default $HOME/.cache/measure-dispatch-cost)
#   COPIES      how many documents (default 12)
# What one process per document costs a dispatcher, against one process for
# all of them.  The documents are copies of test/fixture/pdf/pixels.pdf, read
# by src/ of the checkout this directory sits in, with no options but an
# empty configuration.  See ../dispatch-cost.md for what the result settled.
set -u
for name in PYTHON LOGS; do
    if [ -z "${!name:-}" ]; then
        echo "measure: $name is not set; see the head of this script" >&2
        exit 2
    fi
done
here=$(cd -- "$(dirname -- "$0")" && pwd)
root=$(cd -- "$here/../../../.." && pwd)
native() { if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else printf '%s' "$1"; fi; }
venv=${VENV:-$HOME/.venv/measure-dispatch-cost}
stamp=$venv/.requirements-stamp
if [ ! -f "$stamp" ] || ! cmp -s "$here/requirements.txt" "$stamp"; then
    rm -rf -- "$venv"
    "$PYTHON" -m venv "$(native "$venv")" || exit 1
    py=$venv/Scripts/python.exe; [ -x "$py" ] || py=$venv/bin/python
    "$py" -m pip install -q -r "$(native "$here/requirements.txt")" || exit 1
    cp -- "$here/requirements.txt" "$stamp"
fi
py=$venv/Scripts/python.exe; [ -x "$py" ] || py=$venv/bin/python
work=${WORK:-$HOME/.cache/measure-dispatch-cost}
copies=${COPIES:-12}
rm -rf -- "$work"; mkdir -p "$work/in" "$LOGS"
for i in $(seq -w 1 "$copies"); do
    cp -- "$root/test/fixture/pdf/pixels.pdf" "$work/in/p$i.pdf"
done
: > "$work/empty.toml"
out=$here/results-$(date +%Y-%m-%d).txt
log=$LOGS/$(date +%Y-%m-%d.%H-%M-%S).txt
tool() { PYTHONPATH="$(native "$root/src")" "$py" -m extract_for_ai.pdf_extract "$@"; }
now() { date +%s%N; }
ms() { echo $(( ($2 - $1) / 1000000 )); }
{
echo "script      dispatch-cost 1.0"
echo "date        $(date -Iseconds)"
echo "host        $(uname -srm)"
echo "python      $("$py" -c 'import sys;print(sys.version.split()[0])')"
echo "checkout    $(git -C "$root" rev-parse --short HEAD 2>/dev/null || echo unknown)"
echo "documents   $copies copies of test/fixture/pdf/pixels.pdf"
echo

# Once, unmeasured, so neither arm below pays for a cold cache.
mkdir -p "$work/warm"
tool --config "$(native "$work/empty.toml")" --quiet --output "$(native "$work/warm")" \
    "$(native "$work/in/p01.pdf")" >/dev/null 2>&1

a=$(now)
for i in $(seq 1 "$copies"); do tool --version >/dev/null 2>&1; done
b=$(now); start=$(ms "$a" "$b")
echo "start_only      $start ms for $copies processes that print a version"

mkdir -p "$work/each"
a=$(now); failed=0
for f in "$work"/in/*.pdf; do
    tool --config "$(native "$work/empty.toml")" --quiet \
        --output "$(native "$work/each")" "$(native "$f")" >/dev/null 2>&1 || failed=$((failed + 1))
done
b=$(now); each=$(ms "$a" "$b")
echo "one_per_process $each ms, $failed failed"

mkdir -p "$work/batch"
args=(); for f in "$work"/in/*.pdf; do args+=("$(native "$f")"); done
a=$(now)
tool --config "$(native "$work/empty.toml")" --quiet \
    --output "$(native "$work/batch")" "${args[@]}" >/dev/null 2>&1; code=$?
b=$(now); batch=$(ms "$a" "$b")
echo "one_process     $batch ms, exit $code"
echo

trees_each=$(find "$work/each" -name manifest.json | wc -l)
trees_batch=$(find "$work/batch" -name manifest.json | wc -l)
if [ "$trees_each" -eq "$copies" ] && [ "$trees_batch" -eq "$copies" ]; then
    echo "verdict both_arms_wrote_every_tree=yes   ($trees_each and $trees_batch of $copies)"
else
    echo "verdict both_arms_wrote_every_tree=no   ($trees_each and $trees_batch of $copies)"
fi
saved=$(( each - batch ))
# A fifth of the run is the line: below it the simpler arm wins on other
# grounds, and the margin keeps a loaded host from flipping the word.
if [ $(( saved * 5 )) -ge "$each" ]; then word=more-than-a-fifth; else word=less-than-a-fifth; fi
echo "verdict batching_saves=$word   ($saved ms of $each)"
if [ $(( start * 5 )) -ge "$each" ]; then word=more-than-a-fifth; else word=less-than-a-fifth; fi
echo "verdict process_start_share=$word   ($start ms of $each)"
} 2>&1 | tee "$out" > "$log"
cat "$out"
