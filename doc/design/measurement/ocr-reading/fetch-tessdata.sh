#!/bin/bash
# Fetch the three Tesseract English model sets named in tessdata.tsv into
# $TESSDATA/<set>/eng.traineddata, refusing any whose digest differs.
# Idempotent: a file already present with the pinned digest is left alone.
set -u
if [ -z "${TESSDATA:-}" ]; then
    echo "fetch-tessdata: TESSDATA is not set; export it as the directory that holds the model sets" >&2
    exit 2
fi
here=$(cd -- "$(dirname -- "$0")" && pwd)
status=0
while IFS=$'\t' read -r set url sha; do
    case "$set" in ''|'#'*) continue ;; esac
    dir=$TESSDATA/$set; path=$dir/eng.traineddata
    mkdir -p "$dir"
    if [ -f "$path" ] && [ "$(sha256sum "$path" | cut -d' ' -f1)" = "$sha" ]; then
        echo "$set present"; continue
    fi
    o=$path.part; command -v cygpath >/dev/null 2>&1 && o=$(cygpath -w "$path.part")
    curl -fsSL --retry 3 -o "$o" "$url" || { echo "$set fetch failed" >&2; status=1; continue; }
    got=$(sha256sum "$path.part" | cut -d' ' -f1)
    if [ "$got" != "$sha" ]; then
        echo "$set digest $got, pinned $sha; refused" >&2; rm -f "$path.part"; status=1; continue
    fi
    mv -f "$path.part" "$path"; echo "$set fetched"
done < "$here/tessdata.tsv"
exit $status
