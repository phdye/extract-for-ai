#!/bin/bash
# Install what screencast-extract runs, for CI: ffmpeg, Tesseract,
# whisper.cpp, the sherpa-onnx diarizer, and the smallest weights.  The
# tool downloads nothing; this script is where CI does it instead.
#
# Writes to $GITHUB_PATH and $GITHUB_ENV, which the runner sets.
set -euo pipefail
: "${GITHUB_PATH:?run this from a GitHub Actions step}"
: "${GITHUB_ENV:?run this from a GitHub Actions step}"
: "${RUNNER_TEMP:?run this from a GitHub Actions step}"

WHISPER=b5130
SHERPA=1.13.8
GH=https://github.com
HF=https://huggingface.co/ggerganov/whisper.cpp/resolve/main
root=$RUNNER_TEMP/screencast
models=$root/models
mkdir -p "$root/bin" "$models/diarization"
cd "$root"

case "$RUNNER_OS" in
Linux)
    sudo apt-get install -y --no-install-recommends ffmpeg tesseract-ocr
    curl -sSfL -o whisper.tgz \
        "$GH/ggml-org/whisper.cpp/releases/download/$WHISPER/whisper-bin-ubuntu-x64.tar.gz"
    tar xzf whisper.tgz
    printf '#!/bin/sh\nLD_LIBRARY_PATH=%s exec %s "$@"\n' \
        "$root/whisper-bin-ubuntu-x64" \
        "$root/whisper-bin-ubuntu-x64/whisper-cli" > bin/whisper-cli
    chmod +x bin/whisper-cli
    curl -sSfL -o sherpa.tar.bz2 \
        "$GH/k2-fsa/sherpa-onnx/releases/download/v$SHERPA/sherpa-onnx-v$SHERPA-linux-x64-static.tar.bz2"
    tar xjf sherpa.tar.bz2
    ln -s "$root/sherpa-onnx-v$SHERPA-linux-x64-static/bin/sherpa-onnx-offline-speaker-diarization" bin/
    echo "$root/bin" >> "$GITHUB_PATH"
    ;;
Windows)
    choco install -y --no-progress ffmpeg tesseract
    echo "C:\\Program Files\\Tesseract-OCR" >> "$GITHUB_PATH"
    curl -sSfL -o whisper.zip \
        "$GH/ggml-org/whisper.cpp/releases/download/$WHISPER/whisper-bin-x64.zip"
    unzip -q whisper.zip -d whisper
    echo "$(cygpath -w "$root/whisper/Release")" >> "$GITHUB_PATH"
    curl -sSfL -o sherpa.tar.bz2 \
        "$GH/k2-fsa/sherpa-onnx/releases/download/v$SHERPA/sherpa-onnx-v$SHERPA-win-x64-static-MT-Release-no-tts.tar.bz2"
    tar xjf sherpa.tar.bz2
    echo "$(cygpath -w "$root/sherpa-onnx-v$SHERPA-win-x64-static-MT-Release-no-tts/bin")" >> "$GITHUB_PATH"
    ;;
*)
    echo "screencast-deps: no recipe for $RUNNER_OS" >&2
    exit 1
    ;;
esac

curl -sSfL -o "$models/ggml-tiny.en.bin" "$HF/ggml-tiny.en.bin"
curl -sSfL "$GH/k2-fsa/sherpa-onnx/releases/download/speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2" \
    | tar xj -C "$root"
cp "$root/sherpa-onnx-pyannote-segmentation-3-0/model.onnx" \
    "$models/diarization/segmentation.onnx"
curl -sSfL -o "$models/diarization/embedding.onnx" \
    "$GH/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/nemo_en_titanet_small.onnx"

where=$models
[ "$RUNNER_OS" = Windows ] && where=$(cygpath -w "$models")
echo "SCREENCAST_EXTRACT_MODEL_PATH=$where" >> "$GITHUB_ENV"
