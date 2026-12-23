#!/bin/bash
# Run each speech and diarization candidate offline on one clip and print
# what came back.  See engine-shape.md for what the result settled.
#
# Every input is named by the environment; nothing here knows a host.
#   SOURCE      a recording with speech
#   FFMPEG      ffmpeg
#   WHISPER     whisper.cpp's whisper-cli
#   DIARIZER    sherpa-onnx-offline-speaker-diarization
#   PYTHON      an interpreter holding faster-whisper and sherpa-onnx
#   MODELS      a directory holding ggml-small.bin, faster-whisper-small/,
#               diarization/segmentation.onnx, diarization/embedding.onnx
set -u
for name in SOURCE FFMPEG WHISPER DIARIZER PYTHON MODELS; do
    if [ -z "${!name:-}" ]; then
        echo "engine-shape: $name is not set; see the head of this script" >&2
        exit 2
    fi
done
native() { if command -v cygpath >/dev/null; then cygpath -w "$1"; else printf '%s' "$1"; fi; }
work=$(mktemp -d)
# A closed port: anything that tries to fetch fails instead.
export HTTP_PROXY=http://127.0.0.1:9 HTTPS_PROXY=http://127.0.0.1:9 HF_HUB_OFFLINE=1
threads=$(nproc)
echo "host: $(uname -srm); $(date -Iseconds)"
"$FFMPEG" -hide_banner -loglevel error -y -t 300 -i "$(native "$SOURCE")" \
    -ac 1 -ar 16000 "$(native "$work/clip.wav")" || exit 1
clip=$(native "$work/clip.wav")

echo "== speech A: whisper-cli"
start=$(date +%s)
"$WHISPER" -m "$(native "$MODELS/ggml-small.bin")" -f "$clip" -t "$threads" \
    -l en -oj -of "$(native "$work/a")" > "$work/a.out" 2>&1
echo "exit $? in $(( $(date +%s) - start ))s"
"$PYTHON" -c "import json,sys; t=json.load(open(sys.argv[1],encoding='utf-8'))['transcription']; print(len(t),'segments'); print(''.join(x['text'] for x in t)[:300])" "$(native "$work/a.json")"

echo "== speech B: faster-whisper"
start=$(date +%s)
"$PYTHON" - "$(native "$MODELS/faster-whisper-small")" "$clip" "$threads" <<'PY'
import sys
from faster_whisper import WhisperModel
model = WhisperModel(sys.argv[1], device="cpu", compute_type="int8",
                     cpu_threads=int(sys.argv[3]), local_files_only=True)
segments, _ = model.transcribe(sys.argv[2], language="en", vad_filter=True)
segments = list(segments)
print(len(segments), "segments")
print("".join(s.text for s in segments)[:300])
PY
echo "exit $? in $(( $(date +%s) - start ))s"

segmentation=$(native "$MODELS/diarization/segmentation.onnx")
embedding=$(native "$MODELS/diarization/embedding.onnx")
echo "== diarizer A: the program"
start=$(date +%s)
"$DIARIZER" --segmentation.pyannote-model="$segmentation" \
    --embedding.model="$embedding" --clustering.cluster-threshold=0.9 \
    "$clip" > "$work/d.out" 2>&1
echo "exit $? in $(( $(date +%s) - start ))s"
grep -c speaker_ "$work/d.out"; grep -o 'speaker_[0-9]*' "$work/d.out" | sort -u

echo "== diarizer B: the wheel"
start=$(date +%s)
"$PYTHON" - "$segmentation" "$embedding" "$clip" <<'PY'
import sys, wave
import numpy
import sherpa_onnx as so
config = so.OfflineSpeakerDiarizationConfig(
    segmentation=so.OfflineSpeakerSegmentationModelConfig(
        pyannote=so.OfflineSpeakerSegmentationPyannoteModelConfig(
            model=sys.argv[1])),
    embedding=so.SpeakerEmbeddingExtractorConfig(model=sys.argv[2]),
    clustering=so.FastClusteringConfig(threshold=0.9))
with wave.open(sys.argv[3]) as handle:
    audio = numpy.frombuffer(handle.readframes(handle.getnframes()),
                             dtype=numpy.int16).astype(numpy.float32) / 32768
turns = so.OfflineSpeakerDiarization(config).process(audio).sort_by_start_time()
print(len(turns), "turns", sorted({t.speaker for t in turns}))
PY
echo "exit $? in $(( $(date +%s) - start ))s"

echo "== the wheels, under this shell's own python3"
for package in ctranslate2==4.8.2 sherpa-onnx==1.13.8 onnxruntime; do
    printf '%s: ' "$package"
    python3 -m pip download --no-deps --only-binary=:all: -d "$work/wheels" \
        "$package" >/dev/null 2>&1 && echo available || echo "no wheel"
done
rm -rf "$work"
