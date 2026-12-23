# 0005. A screencast runs its models as programs, from weights on disk

Date: 2026-09-15
Status: accepted
Proposal: `doc/proposal/screencasts-as-a-seventh-tool.md`

## Context

`screencast-extract` needs two models: a speech recognizer and a diarizer.
The family's requirements said no tool loads a model, and decision 0004 said
the package never calls one. Both were written against a model asked to
describe content, reached over a network with a key; neither considered a
model that reads audio into text on the machine the tool runs on.

A model can reach a tool in two shapes: a Python library installed with an
extra, or a program on PATH started like LibreOffice. The stand-in scripts
the tool replaced used the first. Both ran offline on the designated host
when measured on 2026-09-15.

## Decision

The two models run as programs: whisper.cpp's `whisper-cli` and sherpa-onnx's
`sherpa-onnx-offline-speaker-diarization`, found on PATH or named by
`--whisper` and `--diarizer`, each started through `run_command` with a
budget.

Their weights are files under `--model-path`. The tool never fetches one. A
missing program or weights file is exit 3 naming what was looked for, checked
before any work starts.

The requirement is read accordingly: no tool opens a socket, fetches a model
or needs a key. Decision 0004 stands unchanged. What it forbids is a model
that describes; a recognizer's transcript is extracted content, reproducible
from the same bytes, and goes in the body, marked as machine transcription.

## Why

Tier 1 of the decision ladder, on measurement. The library shape needs
`ctranslate2`, `sherpa-onnx` and `onnxruntime`, and none publishes a wheel
for the Cygwin interpreter the wrappers fall back to. The program shape runs
from that interpreter and from the Windows one. The transcript of the
measurement is `doc/design/measurement/engine-shape.md`.

The program shape also keeps a wedged model inside a process that can be
timed out, and it matches the shape the family already had for a converter.
Those agree with the decision and did not make it.

Fetching weights, even behind an option, was refused: it is the socket 0004
removed, reached by another name, and an opt-in flag would put the offline
claim back on a default.

## Consequences

An operator installs two programs and places three files before the first
run, and a skill carries that judgement rather than the package.

On Rocky Linux 8 the published whisper.cpp build does not run, needing
glibc 2.34; it has to be built from source there. The sherpa-onnx build
needs 2.17.

The versions that matter are the programs', and the manifest records them
under `recording.converters` rather than `generator.libraries`, which names
only what the package imports.

## Alternatives

A pip extra with downloads disabled: ran, and cannot be installed on one of
the interpreters the family runs on.

sherpa-onnx's own Whisper decoder, one program for both models: it takes no
prompt for Whisper, and the tool's vocabulary is passed as one.

pyannote.audio for diarization: its original weights are gated behind an
account that has accepted their conditions, and it brings a deep-learning
framework into the tool's environment. The segmentation model sherpa-onnx
runs is the same network, exported and ungated.
