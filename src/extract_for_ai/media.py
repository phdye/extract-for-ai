"""The external programs a screencast run needs, and nothing else.

`ffmpeg` and `ffprobe` read the container.  A speech recognizer and a
diarizer read the audio.  Each is found on PATH or named by an option, and
each absent one is exit 3 with a message naming what was looked for, the way
LibreOffice is diagnosed for a `.doc`.

No program here opens a socket on the package's behalf.  Both models read
weights from a directory the operator names, and a weights file that is not
there is exit 3 naming the path, never a download.
"""

import json
import os
import re
import shutil

from . import common

PROBE_TIMEOUT = 120


def find(program, named, option, what):
    """A converter's path, or SourceError with exit 3.

    `named` is what the option said, which wins over PATH; a name that is
    not an executable is reported as missing rather than tried, since
    trying it would surface as a bare FileNotFoundError and exit 1.
    """
    candidate = named or program
    found = candidate if os.path.isfile(candidate) else shutil.which(candidate)
    if not found:
        raise common.SourceError(
            "%s is needed and was not found (looked for %r%s); install it or "
            "name it with %s" % (what, candidate,
                                 "" if named else " on PATH", option),
            common.EXIT_CONVERT)
    return found


def version_line(binary, flag="-version"):
    result = common.run_command([binary, flag], PROBE_TIMEOUT,
                                "%s %s" % (os.path.basename(binary), flag),
                                soft=True)
    if result is None:
        return None
    lines = (result.stdout or result.stderr or "").strip().splitlines()
    return lines[0].strip() if lines else None


def ffmpeg_version(binary):
    line = version_line(binary) or ""
    parts = line.split()
    return parts[2] if len(parts) > 2 and parts[0] == "ffmpeg" else line or None


def probe(ffprobe, source):
    """What the container says about itself, or SourceError exit 4."""
    result = common.run_command(
        [ffprobe, "-v", "error", "-print_format", "json", "-show_format",
         "-show_streams", source], PROBE_TIMEOUT, "probing the recording")
    if result.returncode != 0:
        raise common.SourceError(
            "%s: not a recording ffprobe can read: %s"
            % (source, (result.stderr or "").strip()[:300]), common.EXIT_PARSE)
    try:
        found = json.loads(result.stdout or "{}")
    except ValueError as error:
        raise common.SourceError("%s: ffprobe answered with something that "
                                 "is not JSON: %s" % (source, error),
                                 common.EXIT_PARSE)
    streams = found.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None:
        raise common.SourceError("%s: carries no video stream" % source,
                                 common.EXIT_PARSE)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    fmt = found.get("format") or {}
    try:
        duration = float(fmt.get("duration") or video.get("duration") or 0)
    except ValueError:
        duration = 0.0
    if duration <= 0:
        raise common.SourceError("%s: the container states no duration"
                                 % source, common.EXIT_PARSE)
    tags = fmt.get("tags") or {}
    return {
        "duration_s": round(duration, 3),
        "container": fmt.get("format_name"),
        "title": tags.get("title"),
        "created": tags.get("creation_time"),
        "capture_note": (tags.get("comment") or "").replace("\r", " ").strip()
                        or None,
        "video": {"codec": video.get("codec_name"),
                  "width": video.get("width"),
                  "height": video.get("height"),
                  "frame_rate": video.get("r_frame_rate")},
        "audio": None if audio is None else {
            "codec": audio.get("codec_name"),
            "sample_rate": audio.get("sample_rate"),
            "channels": audio.get("channels")},
    }


def _run(command, timeout, what):
    result = common.run_command(command, timeout, what)
    if result.returncode != 0:
        raise common.SourceError("%s failed: %s"
                                 % (what, (result.stderr or "").strip()[-400:]),
                                 common.EXIT_CONVERT)
    return result


def sample(ffmpeg, source, directory, seconds, timeout):
    """One frame a second, as JPEG, for the first `seconds` of the source.

    Returns the frame paths in order; frame i shows second i.  JPEG because
    these are working copies read and hashed and thrown away: the frames a
    tree keeps are cut again, losslessly, by `frame_at`.
    """
    pattern = os.path.join(directory, "%06d.jpg")
    _run([ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
          "-t", "%.3f" % seconds, "-i", source, "-vf", "fps=1",
          "-q:v", "3", pattern], timeout, "sampling frames with ffmpeg")
    return sorted(os.path.join(directory, name)
                  for name in os.listdir(directory) if name.endswith(".jpg"))


def frame_at(ffmpeg, source, second, destination, timeout):
    """The frame at `second`, as PNG."""
    _run([ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
          "-ss", "%.3f" % second, "-i", source, "-frames:v", "1",
          destination], timeout, "cutting a frame with ffmpeg")
    return destination


def audio(ffmpeg, source, destination, seconds, timeout):
    """The first audio track, mixed to mono 16 kHz PCM: what both models
    read."""
    _run([ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
          "-t", "%.3f" % seconds, "-i", source, "-vn", "-ac", "1",
          "-ar", "16000", "-c:a", "pcm_s16le", destination], timeout,
         "extracting audio with ffmpeg")
    return destination


# --------------------------------------------------------------------------
# Is there anything to hear
# --------------------------------------------------------------------------

# Below this peak level a track is silence.  Handing silence to a speech
# model is how a transcript acquires sentences nobody said.
SILENT_DB = -60.0


def peak_db(ffmpeg, wav, timeout):
    """The track's peak level in dB, or None where ffmpeg reports none
    (which it does for pure digital silence)."""
    result = _run([ffmpeg, "-hide_banner", "-nostdin", "-i", wav,
                   "-af", "volumedetect", "-f", "null", "-"], timeout,
                  "measuring the audio level with ffmpeg")
    for line in (result.stderr or "").splitlines():
        if "max_volume:" in line:
            value = line.split("max_volume:")[1].strip().split()[0]
            try:
                return float(value)
            except ValueError:
                return None
    return None


# --------------------------------------------------------------------------
# Speech
# --------------------------------------------------------------------------

WHISPER = "whisper-cli"
MODEL = "large-v3"


def weights(model_path, relative, what):
    """A weights file under --model-path, or exit 3 naming the path."""
    if not model_path:
        raise common.SourceError(
            "%s needs weights on disk and no --model-path was given; this "
            "tool never downloads them" % what, common.EXIT_CONVERT)
    path = os.path.join(model_path, relative)
    if not os.path.isfile(path):
        raise common.SourceError(
            "%s weights are not at %s; this tool never downloads them"
            % (what, path), common.EXIT_CONVERT)
    return path


def whisper_model(model_path, model):
    return weights(model_path, "ggml-%s.bin" % model,
                   "the speech recognizer")


# whisper.cpp writes these for stretches it heard no words in.
NOT_SPEECH = re.compile(r"^\s*[\[\(][^\]\)]*[\]\)]\s*$")


def transcribe(binary, weights_file, wav, scratch, prompt, threads, timeout):
    """Recognized speech: a list of {start, end, text, confidence}.

    `prompt` is the operator's vocabulary, passed as context rather than as a
    substitution list: the model may still disagree with any of it.
    """
    stem = os.path.join(scratch, "speech")
    # No text context carried from one window to the next.  With it,
    # whisper.cpp fell into a loop early in a long meeting recording and
    # wrote one sentence every thirty seconds for most of the rest of it.  The vocabulary is carried into every window instead, so the
    # context it was there to give is not lost with the rest.
    command = [binary, "-m", weights_file, "-f", wav, "-t", str(threads),
               "-l", "auto", "-ojf", "-of", stem, "-np", "-mc", "0"]
    if prompt:
        command += ["--prompt", prompt, "--carry-initial-prompt"]
    _run(command, timeout, "recognizing speech with %s"
         % os.path.basename(binary))
    try:
        with open(stem + ".json", encoding="utf-8", errors="replace") as handle:
            found = json.load(handle)
    except (OSError, ValueError) as error:
        raise common.SourceError("the speech recognizer left no readable "
                                 "result: %s" % error, common.EXIT_CONVERT)
    segments = []
    for row in found.get("transcription") or []:
        text = (row.get("text") or "").strip()
        if not text or NOT_SPEECH.match(text):
            continue
        offsets = row.get("offsets") or {}
        tokens = [t.get("p") for t in row.get("tokens") or ()
                  if isinstance(t.get("p"), (int, float))
                  and not (t.get("text") or "").startswith("[_")]
        segments.append({
            "start": round(offsets.get("from", 0) / 1000.0, 3),
            "end": round(offsets.get("to", 0) / 1000.0, 3),
            "text": text,
            "confidence": (round(sum(tokens) / len(tokens), 4)
                           if tokens else None),
        })
    language = (found.get("result") or {}).get("language")
    return segments, language


# --------------------------------------------------------------------------
# Speakers
# --------------------------------------------------------------------------

DIARIZER = "sherpa-onnx-offline-speaker-diarization"
SEGMENTATION = os.path.join("diarization", "segmentation.onnx")
EMBEDDING = os.path.join("diarization", "embedding.onnx")
# sherpa-onnx's documented starting point when the number of speakers is
# unknown.  Larger merges voices, smaller splits one voice.  It depends on
# the embedding model and on the voices: on a real meeting it separated
# three speakers, and on two synthesized voices it heard one.  So it is an
# option, and this is only where it starts.
CLUSTER_THRESHOLD = 0.9

TURN = re.compile(r"^\s*([\d.]+)\s*--\s*([\d.]+)\s+(speaker_\d+)\s*$")


def diarize(binary, model_path, wav, threads, threshold, timeout):
    """(start, end, label) turns, labels as the diarizer names them."""
    segmentation = weights(model_path, SEGMENTATION, "the diarizer")
    embedding = weights(model_path, EMBEDDING, "the diarizer")
    result = _run([binary,
                   "--segmentation.pyannote-model=" + segmentation,
                   "--embedding.model=" + embedding,
                   "--segmentation.num-threads=%d" % threads,
                   "--embedding.num-threads=%d" % threads,
                   "--clustering.cluster-threshold=%s" % threshold,
                   wav], timeout, "separating speakers with %s"
                  % os.path.basename(binary))
    turns = []
    for line in (result.stdout or "").splitlines() + \
            (result.stderr or "").splitlines():
        found = TURN.match(line)
        if found:
            turns.append((float(found.group(1)), float(found.group(2)),
                          found.group(3).upper()))
    return sorted(set(turns))
