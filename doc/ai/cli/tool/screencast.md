# screencast-extract

Read when: you are running screencast-extract on a screen recording, or want
what it alone does: OCR of screens, transcription, speakers, rebuilt
documents.

Shared behavior is in `../option.md`.

    screencast-extract [options] <recording>...

    reads      .mp4  .mkv  .webm  .mov  .m4v  .avi  .wmv
    writes     <slug>/ with recording.md, segment/ screen/ document/NNN.md,
               asset/*, ocr/*, context/*
    marker     .screencast-extract
    env        SCREENCAST_EXTRACT_
    extra      pip install "extract-for-ai[screencast]"
    json key   recordings
    config     .screencast-extract.toml and the rest in ../config.md

The tool is named for what it reads rather than for an extension, because a
recording has no one extension. No per-unit JSON is written.

## Its own options

    --redact-pattern REGEX   replace every match in read text and in the
                             transcript, one gap row each; repeatable;
                             off unless given, none built in
    --model NAME             ggml-NAME.bin under --model-path
                             [default: large-v3]
    --model-path DIR         where the weights are; required with audio
    --cluster-threshold VALUE  above 0, at most 1; higher merges voices
                             [default: 0.9]
    --vocabulary FILE        terms for the recognizers, one per line: the
                             speech model's prompt, Tesseract's user words
    --tolerance PCT          allowed drift before a gap  [default: 10]
    --keep-held SECONDS      keep the frame of a state shown this long;
                             0 keeps every frame  [default: 15]
    --max-duration SECONDS   read no further; 0 lifts it  [default: 14400]
    --convert-timeout SECONDS  one ffmpeg or Tesseract call  [default: 300]
    --ffmpeg PATH  --tesseract PATH  --whisper PATH  --diarizer PATH
    --tessdata DIR           Tesseract's model directory
                             [default: the one Tesseract was installed with]
    --ocr-language NAME      Tesseract language, or several joined with +
                             [default: eng]
    --ocr-floor N            a screen whose words average below this, 0 to
                             100, is a recognition row  [default: 80]

`SCREENCAST_EXTRACT_REDACT_PATTERN` takes one pattern per line. A pattern
given on the command line replaces the environment's list. The manifest
records the vocabulary as a term count and a digest, never the terms; each
screen's `ocr` block carries the same record when the words were handed to
Tesseract.

`--redact`, on by default, drops the container's capture note from
`manifest.json`; it can name the presenter's hardware. It does not touch
read text. `--redact-pattern` is the control for that.

## Converters and weights

    ffmpeg, ffprobe                            --ffmpeg (ffprobe beside it)
    tesseract                                  --tesseract
    whisper-cli (whisper.cpp)                  --whisper
    sherpa-onnx-offline-speaker-diarization    --diarizer

Under `--model-path`, for a recording with audio:

    ggml-<model>.bin                 speech weights
    diarization/segmentation.onnx    a pyannote segmentation model
    diarization/embedding.onnx       a speaker embedding model

Nothing is downloaded. A missing program or weights file is exit 3, naming
what was looked for, before any work starts; so is a Tesseract with no model
for `--ocr-language`, in its own directory or under `--tessdata`. The speech pair and the weights
are needed only when the recording has an audio stream. A file with no video
stream or no stated duration is exit 4. The recognizer is budgeted
`--convert-timeout` plus six times the recording's length, the diarizer the
same plus twice.

Where the programs and weights live is a fact about the host, not about a
run, so it belongs in the user configuration file rather than on every
command line:

    # ~/.config/screencast-extract/config.toml
    model_path = "/opt/models/screencast"
    whisper = "/opt/whisper.cpp/bin/whisper-cli"
    diarizer = "/opt/sherpa-onnx/bin/sherpa-onnx-offline-speaker-diarization"

A relative path there is taken from the file's directory.

## Capturing for the reader

Record at the display's native resolution with display scaling at 100
percent, so that body text stands about 14 pixels tall, which is what the
reader's enlargement was tuned for, and at a high bitrate: text encoded at a
low one read half a point worse than the same text clean
(`../../../design/measurement/ocr-reading.md`). None of this is checked. A
capture that departs from it is read all the same, and each screen's `ocr`
block says how it went.

## The gate

Each rebuilt document is checked against the count its window showed: words
for Word, slides for a deck. Every check lands in
`recording.reconciliations`, whatever its result.

    agreed       within --tolerance; no gap row
    over         more recovered than shown; unintended row
    under        less recovered than shown; declared row, scope
                 "N of M <unit> shown"
    unwitnessed  nothing on screen measured it; declared row

## What "read" means

A screen is read when at least half of its ink -- pixels far from its
background -- lies inside words Tesseract read with confidence 60 or more.
A screen that is mostly lines, shapes or picture is not read, whatever text
came back from it: it keeps its frame (`kept_because` says `not read`),
carries an `interpretation` row stating the share, and is read a second time
with its long straight lines erased, which finds the labels a page reader
skips inside boxes. Those words are the screen's `labels`, apart from its text,
and its markdown lists them.

Every screen's lines, with boxes and confidences, are under
`ocr/screen-NNN.json`; its manifest entry's `ocr` block says which Tesseract,
which model digests, which language and scale read it. Every kept frame has
a context bundle under `context/` for a later describer.

## Gaps you will see

Access `reconciliation` for every document the gate did not agree.
`redaction`, one row per match replaced. `attribution`, one per voice: no
method names a speaker yet, so every label is unnamed. `diarization` for
segments no single voice covers. `extraction` for states no rule placed in a
document, and for states showing two document counts at once; their text is
in their screen units and in no document. `interpretation` for a kept frame
nothing was read from, and for one whose screen was not read; a frame whose
screen was read carries none. `recognition` for a screen whose words average
below `--ocr-floor`. A row with
access `time beyond the duration ceiling` when `--max-duration` cut the
recording short.

So `--strict` can exit 5 on a clean run: an unwitnessed document, an unnamed
voice or an unread frame is enough.

## Not certified

The quality of OCR, transcription and diarization. The fixtures are drawn in
one font and spoken by one synthesizer, which certifies how the tool carries
what the programs return, not how well they read a real screen. The crop
fractions, the default tolerance and the default cluster threshold each rest
on one recording. The coverage threshold and the confidence floor rest on
synthesized material, in `../../../design/measurement/ocr-reading.md`, and
the label pass on that and one scanned drawing, in `label-pass.md`; the
floor was measured per
line, not per screen. Rocky Linux 8 is unmeasured.
