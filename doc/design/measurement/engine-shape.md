# Measurement: how the speech models are run

Taken 2026-09-15 on the designated host, for the open question the
screencast proposal left: whether the speech recognizer and the diarizer are
programs on PATH or Python libraries installed as an extra. Both shapes had
survived correctness on argument; which of them runs where the family runs
is a fact, so both were run.

## What was run

Every candidate, offline, against the first minutes of a private meeting
recording as 16 kHz mono, with HTTP_PROXY and HTTPS_PROXY pointed at
a closed port so that any attempt to fetch would fail rather than succeed
quietly, and HF_HUB_OFFLINE set for the libraries.

    speech A    whisper.cpp 1.9.4 (release b5130), whisper-cli.exe,
                ggml-small.bin
    speech B    faster-whisper 1.2.1 on ctranslate2 4.8.2, int8, twelve
                threads, the small model from a local directory
    diarizer A  sherpa-onnx 1.13.8, the static Windows build of
                sherpa-onnx-offline-speaker-diarization.exe
    diarizer B  sherpa-onnx 1.13.8, the Python wheel
    both        pyannote segmentation 3.0 as sherpa-onnx exports it, NeMo
                TitaNet small, cluster threshold 0.9

The libraries ran in a Windows Python 3.13 virtual environment, which is the
interpreter the wrappers choose first. Then the Cygwin root's own Python
3.12, which the wrappers fall back to, was asked for the same packages as
binary wheels, and asked to run the two programs.

## What came back

    speech A     exit 0
    speech B     exit 0
    diarizer A   exit 0
    diarizer B   exit 0, the same turns and labels as A

The two recognizers took comparable time and returned nearly the same
number of segments, and the opening of the two transcripts, the part
printed, differed by a single punctuation mark. The recording is private,
so its timings and counts are not reproduced here.

Under the Cygwin interpreter:

    pip download --only-binary=:all: ctranslate2==4.8.2
        No matching distribution found
    pip download --only-binary=:all: sherpa-onnx==1.13.8
        No matching distribution found
    pip download --only-binary=:all: onnxruntime
        No matching distribution found
    whisper-cli.exe --help                                  exit 0
    sherpa-onnx-offline-speaker-diarization.exe --help      exit 0

On Linux, the published whisper.cpp build for Ubuntu requires glibc 2.34 and
GLIBCXX 3.4.29, read from its dynamic symbol table; the sherpa-onnx static
Linux build requires glibc 2.17.

A third speech candidate, sherpa-onnx's own Whisper decoder, was read and not
run: it takes hot words only for transducer models, and the proposal
requires a vocabulary passed to the recognizer.

## What it settles

Tier 1. The library shape cannot be installed on the Cygwin interpreter at
all: its compiled dependencies publish no wheel there. The program shape
runs from both interpreters. Programs on PATH it is, for both models:
`whisper-cli` and `sherpa-onnx-offline-speaker-diarization`, named by
`--whisper` and `--diarizer` where they are not on PATH.

This also matches the family's existing shape for a converter, LibreOffice,
and it keeps a wedged model inside a process `run_command` can time out. That
is agreement, not the reason.

Speed, output and agreement between the two shapes did not discriminate.

## Whether the diarizer's weights are gated

Asked of the Hugging Face API on 2026-09-15: `pyannote/segmentation-3.0`
and `pyannote/speaker-diarization-3.1` report `"gated": "auto"`, so the
original weights need an account that has accepted their conditions. The
ONNX export sherpa-onnx publishes on its GitHub releases page is not gated,
and it is the one measured here. The Whisper weights are not gated either.

## To run it again

`engine-shape.sh` beside this page. It takes every path from the
environment and refuses to start without them, and it prints the transcript
this page summarizes.

## Not verified

Rocky Linux 8. No such host was reachable. From the symbol tables, the
sherpa-onnx program should run there as published and whisper.cpp would
have to be built from source.

Windows 11 and the Cygwin root are the same machine here: the programs are
native Windows executables in both cases, so the two platforms were not
independent measurements.

Nothing asserts that a program never opens a socket; the closed proxy would
catch an HTTP client that honours the variables, and nothing else.
