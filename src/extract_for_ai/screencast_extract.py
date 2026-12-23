#!/usr/bin/env python3
"""Render a screen recording into a file tree an AI agent can read.

Usage:
  screencast-extract [options] <recording>...
  screencast-extract -h | --help
  screencast-extract -V | --version

Arguments:
  <recording>               A captured desktop: .mp4, .mkv, .webm, .mov,
                            .m4v, .avi or .wmv.

Options:
  -o, --output DIR          Parent directory for the per-recording output
                            trees.  [default: the directory holding
                            <recording>]
  -f, --force               Replace an existing output tree not written by
                            this tool.
      --no-force            Refuse to touch such a tree.  [default]
  -n, --dry-run             Report what would be written; write nothing.
      --no-dry-run          Write.  [default]
  -r, --redact              Omit the container's capture note, which can
                            name the presenter's hardware, from
                            manifest.json.  [default]
      --no-redact           Keep it.
      --redact-pattern REGEX
                            Replace every match in read text and in the
                            transcript before the tree is written, and
                            record each as a gap.  Repeatable.  Off unless
                            given; no pattern is built in.
      --model NAME          Speech model: ggml-NAME.bin under --model-path.
                            [default: large-v3]
      --model-path DIR      Where the model weights are.  Required for a
                            recording with audio; nothing is downloaded.
      --cluster-threshold VALUE
                            How alike two stretches of speech must sound to
                            be one voice, between 0 and 1: higher merges
                            voices, lower splits one voice.
                            [default: 0.9]
      --vocabulary FILE     Terms the recognizer has no reason to know, one
                            per line, given to it as context.
      --tolerance PCT       How far a rebuilt document may differ from the
                            count its window showed before a gap is
                            written.  [default: 10]
      --keep-held SECONDS   Keep the frame of any state shown this long.
                            0 keeps every frame.  [default: 15]
      --max-duration SECONDS
                            Read no further than this.  The rest is recorded
                            as a gap.  0 means no ceiling.
                            [default: 14400]
      --convert-timeout SECONDS
                            Budget for one call to ffmpeg or Tesseract; the
                            models get this plus a multiple of the
                            recording's length.  [default: 300]
      --ffmpeg PATH         ffmpeg, if not on PATH; ffprobe is looked for
                            beside it.
      --tesseract PATH      Tesseract, if not on PATH.
      --tessdata DIR        Tesseract's model directory.  [default: the one
                            that Tesseract was installed with]
      --ocr-language NAME   Tesseract language, or several joined with +.
                            [default: eng]
      --ocr-floor N         Record a screen whose words average below this
                            confidence, 0 to 100, as a gap.  [default: 80]
      --whisper PATH        whisper.cpp's whisper-cli, if not on PATH.
      --diarizer PATH       sherpa-onnx-offline-speaker-diarization, if not
                            on PATH.
      --strict              Exit 5 if anything was recorded as a gap.
      --no-strict           A gap is reported, not an exit code.  [default]
      --json                Emit the run report as JSON on stdout.
      --no-json             Human-readable report.  [default]
  -v, --verbose             More detail; repeatable.
  -t, --terse               Minimal output.
  -q, --quiet               Errors only.
  -d, --debug               Trace output; implies --verbose.
      --no-verbose          Refuse a verbose level set in the environment.
      --no-terse            Refuse a terse level set in the environment.
      --no-quiet            Refuse a quiet level set in the environment.
      --no-debug            Refuse a debug level set in the environment.
      --color WHEN          auto | always | never.  [default: auto]
      --no-color            Alias for --color never.
      --if-changed          Leave a tree alone when it was written by this
                            version of this tool, from a source with this
                            digest, under these options.  --force wins.
      --no-if-changed       Re-extract regardless.  [default]
      --timestamp WHEN      What generator.generated says: seconds since the
                            epoch, or an ISO 8601 date and time.  Pin it and
                            two runs over an unchanged document write
                            identical trees.  Below this option sits
                            SOURCE_DATE_EPOCH, and below that the clock.
                            [default: the clock]
      --config FILE         Read this configuration file and no other.
      --config-stop MODE    Where the search for project files stops.
                            [default: ownership,home]
  -h, --help                This text; exit 0.
  -V, --version             Version; exit 0.

Volume and format are separate axes:
  Volume decides how much this tool says about the run, on stderr: --quiet,
  --terse, the default, --verbose, --debug.  Format decides the shape of the
  run report on stdout: prose, or --json.  Neither silences the other.

  `--output` names the parent directory the trees are created in, not a
  destination: one run takes many recordings and each gets its own tree.

Environment:
  Every option above has a SCREENCAST_EXTRACT_<OPTION> counterpart, uppercased
  with dashes as underscores (SCREENCAST_EXTRACT_MODEL_PATH, ...).
  SCREENCAST_EXTRACT_REDACT_PATTERN takes one pattern per line.  Precedence:
  command line, environment, configuration file, built-in default.
  SCREENCAST_EXTRACT_CONFIG and SCREENCAST_EXTRACT_CONFIG_STOP are --config
  and --config-stop.

Configuration files:
  Read least specific first; each overrides only the keys it sets.

    /etc/screencast-extract.conf
    <dir>/screencast-extract/config.toml
    <dir>/screencast-extract/conf.d/*.toml
        for each <dir> in $XDG_CONFIG_DIRS, the first entry last
        [default: /etc/xdg]
    ~/.screencast-extract.toml
    $XDG_CONFIG_HOME/screencast-extract/config.toml
    $XDG_CONFIG_HOME/screencast-extract/conf.d/*.toml
        [default: ~/.config]
    .screencast-extract.toml in the working directory and each parent the
        walk reaches, the nearest last

  Each file is TOML, keyed by the option names with underscores:

    model_path = "models/screencast"
    redact_pattern = ["[0-9]{3}-[0-9]{2}-[0-9]{4}"]
    verbose = true

  A flag takes true or false, --redact-pattern an array of strings, a path a
  string, and every other option a string or an integer.  A relative path is
  taken from the directory of the file that sets it.  An unknown key, or a
  value of the wrong type, is exit 2 naming the file.  ~ is $HOME when it is
  set.

  --config FILE, or SCREENCAST_EXTRACT_CONFIG, replaces the whole stack rather
  than adding to it: the named file is the entire configuration, unlike git's
  -c.  Either is named on stderr whenever it takes effect.

  --config-stop MODE, or SCREENCAST_EXTRACT_CONFIG_STOP, bounds the walk for
  project files: a comma-separated set, stopping at the first reached.
  ownership stops below a directory someone else could write; mount below a
  change of filesystem; project at a .git or .hg; group at a
  .screencast-extract-root sentinel, or as project where there is none; home
  at $HOME; depth:N N levels up; root nowhere, and only alone.  config_stop
  cannot be set from a file, and one there is ignored with a warning.  A
  Windows interpreter cannot check ownership, and says so whenever a project
  file is read.

  -v names each file as it is read; --json lists them under "config".

Exit codes:
  0  success                      3  a converter or its weights were
  1  general failure                 needed and missing
  2  usage error                  4  a recording could not be parsed
                                  5  gaps were recorded, under --strict

Output tree, one directory per recording:

  <slug>/
    recording.md       the whole recording in order: the file to read first
    manifest.json      provenance, the reconciliations, every index
    segment/NNN.md     one stretch of speech, one speaker
    screen/NNN.md      one presented state and the text read from it
    document/NNN.md    one document rebuilt from a scrolled window
    asset/             kept frames as PNG; transcript and screens as CSV
    ocr/               each screen's lines, boxes and confidences
    context/           what a describer of each kept frame is shown

Built for a captured desktop.  Speech is transcribed by whisper.cpp and
separated by voice with sherpa-onnx; the screen is sampled once a second,
reduced to the states it actually showed, and read with Tesseract.  Where a
window scrolled over a document, the windows are stitched back into one
text, and the stitch is checked against the count the window itself showed:
Word's word count, PowerPoint's slide total.  The check is written down
whether it passes or not.

A screen counts as read when most of its ink lies inside words read with
confidence.  One that does not -- a diagram, a chart, a photograph -- keeps
its frame, carries a gap row, and is read a second time with its long
straight lines erased, which finds the labels a page reader skips.  Every kept frame gets a
description record for a later pass, and a context bundle telling that
pass what the tree already knows about it.

Needs ffmpeg, ffprobe, Tesseract, whisper-cli and
sherpa-onnx-offline-speaker-diarization, and, for a recording with audio,
under --model-path:

  ggml-<model>.bin                 whisper.cpp weights
  diarization/segmentation.onnx    a pyannote segmentation model
  diarization/embedding.onnx       a speaker embedding model

Nothing is fetched.  A missing program or weights file is exit 3, naming
what was looked for.
"""

import csv
import hashlib
import os
import re
import shutil
import sys
import tempfile

from . import __version__
from . import common
from . import media
from . import reading
from . import recording
from .common import SourceError


PROG = "screencast-extract"
ENV_PREFIX = "SCREENCAST_EXTRACT_"
MARKER = ".screencast-extract"
BODY = "recording.md"
NATIVE = (".mp4", ".mkv", ".webm", ".mov", ".m4v", ".avi", ".wmv")
LIBRARIES = ("pillow",)

MAX_DURATION = 14400
CONVERT_TIMEOUT = 300
# The models are budgeted per second of audio on top of the fixed budget.
# large-v3 ran at about real time on twelve cores; six times real time
# leaves room for a slower host without letting a wedged run go forever.
SPEECH_PER_SECOND = 6
DIARIZE_PER_SECOND = 2

LABELS = {"powerpoint": "PowerPoint", "word": "Word", "excel": "Excel",
          "editor": "code editor", "browser": "browser", "teams": "Teams",
          "other": "unclassified"}

VALUES = (("model", "NAME"), ("model_path", "PATH"), ("vocabulary", "PATH"),
          ("tolerance", "PCT"), ("keep_held", "SECONDS"),
          ("cluster_threshold", "VALUE"),
          ("max_duration", "SECONDS"), ("convert_timeout", "SECONDS"),
          ("ffmpeg", "PATH"), ("tesseract", "PATH"), ("whisper", "PATH"),
          ("diarizer", "PATH"), ("tessdata", "PATH"),
          ("ocr_language", "NAME"), ("ocr_floor", "N"))
REPEATED = (("redact_pattern", "REGEX"),)


def number(options, name, default, kind=int):
    raw = getattr(options, name, None)
    if raw in (None, ""):
        return default
    flag = "--" + name.replace("_", "-")
    try:
        value = kind(raw)
    except (TypeError, ValueError):
        raise SourceError("%s %r is not a number" % (flag, raw),
                          common.EXIT_USAGE)
    if value < 0:
        raise SourceError("%s may not be negative" % flag, common.EXIT_USAGE)
    return value


def vocabulary(path):
    """The operator's terms: as one comma-separated prompt for the speech
    recognizer, as a record of them that names none -- the terms usually
    name a client, and the tree is not the place for that -- and as the
    list itself, for Tesseract's user words."""
    if not path:
        return None, None, []
    try:
        with open(path, encoding="utf-8") as handle:
            raw = handle.read()
    except OSError as error:
        raise SourceError("--vocabulary %s: %s" % (path, error),
                          common.EXIT_USAGE)
    terms = [line.strip() for line in raw.splitlines()
             if line.strip() and not line.lstrip().startswith("#")]
    record = {"terms": len(terms),
              "sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest()}
    return ", ".join(terms) + "." if terms else None, record, terms


def ffprobe_beside(ffmpeg):
    folder, name = os.path.split(ffmpeg)
    sibling = os.path.join(folder, name.replace("ffmpeg", "ffprobe"))
    if os.path.isfile(sibling):
        return sibling
    return media.find("ffprobe", None, "--ffmpeg", "ffprobe")


class Converters(object):
    """Every program and weights file the run will need, found before any
    work starts.  A forty-minute run that discovers a missing diarizer at
    minute thirty has wasted the thirty."""

    def __init__(self, options, has_audio, budget=reading.READ_TIMEOUT,
                 vocabulary=None):
        self.ffmpeg = media.find("ffmpeg", options.ffmpeg, "--ffmpeg",
                                 "ffmpeg")
        self.ffprobe = ffprobe_beside(self.ffmpeg)
        self.tesseract = reading.find_tesseract(options.tesseract)
        self.reader = reading.Reader(self.tesseract, options.tessdata,
                                     options.ocr_language, budget,
                                     vocabulary)
        self.whisper = self.diarizer = self.weights = None
        self.model = options.model or media.MODEL
        self.model_path = options.model_path
        if has_audio:
            self.whisper = media.find(media.WHISPER, options.whisper,
                                      "--whisper", "whisper.cpp's whisper-cli")
            self.diarizer = media.find(media.DIARIZER, options.diarizer,
                                       "--diarizer", "the sherpa-onnx diarizer")
            self.weights = media.whisper_model(options.model_path, self.model)
            media.weights(options.model_path, media.SEGMENTATION,
                          "the diarizer")
            media.weights(options.model_path, media.EMBEDDING, "the diarizer")

    def versions(self):
        found = {"ffmpeg": media.ffmpeg_version(self.ffmpeg),
                 "tesseract": self.reader.version}
        if self.whisper:
            found["whisper-cli"] = os.path.basename(self.whisper)
            found["speech-model"] = self.model
        if self.diarizer:
            found["diarizer"] = os.path.basename(self.diarizer)
        return found


# --------------------------------------------------------------------------
# The screen
# --------------------------------------------------------------------------

def announce(application, status):
    """What a state says about itself that fixes its whole view."""
    if application == "powerpoint":
        return recording.slide_of(status)
    return None


def split_announced(frames, first, last, reader):
    """Split a hash run wherever the slide number changes inside it.

    Two slides that differ only in small text can sit within the hash
    threshold of each other.  The run's two ends are read first, and only a
    run whose ends disagree is read frame by frame.
    """
    def slide(index):
        return recording.slide_of(reader.read_strips(
            reading.open_image(frames[index]))[1])

    if first == last or slide(first) == slide(last):
        return [(first, last)]
    pieces, start, current = [], first, slide(first)
    for index in range(first + 1, last + 1):
        here = slide(index)
        if here != current:
            pieces.append((start, index - 1))
            start, current = index, here
    pieces.append((start, last))
    return pieces


def screen_states(frames, reader, console):
    """The distinct states the recording showed, read once each."""
    images = {}

    def image(index):
        if index not in images:
            images.clear()
            images[index] = reading.open_image(frames[index])
        return images[index]

    hashes = []
    for index in range(len(frames)):
        hashes.append(reading.dhash(reading.open_image(frames[index])))
    console.detail("%d frames hashed" % len(frames))

    candidates = []
    for first, last in recording.runs(hashes):
        middle = (first + last) // 2
        title, status = reader.read_strips(image(middle))
        application = recording.classify(title, status)
        pieces = [(first, last)]
        if application == "powerpoint":
            pieces = split_announced(frames, first, last, reader)
        for start, end in pieces:
            if (start, end) != (first, last):
                middle = (start + end) // 2
                title, status = reader.read_strips(image(middle))
            candidates.append({
                "application": application, "start_s": start,
                "end_s": end + 1, "title": title, "status": status,
                "announcement": announce(application, status),
                "key": "announcement" if announce(application, status)
                else "hash"})
    states = recording.merge_announced(candidates)
    console.detail("%d hash runs, %d states" % (len(candidates), len(states)))

    for number, state in enumerate(states, 1):
        state["number"] = number
        state["frame_s"] = (state["start_s"] + state["end_s"] - 1) // 2
        found = reader.read_state(image(state["frame_s"]),
                                  state["application"])
        state["reading"] = found
        state["text"] = found.text
        state["treatment"] = found.provenance["treatment"]
        # False only where there was ink and most of it went unread; a
        # frame with nothing on it is not an unread frame.
        state["read"] = found.read if found.coverage is not None else None
        state["slide"] = state["announcement"]
        if number % 25 == 0:
            console.detail("%d of %d states read" % (number, len(states)))
    return states


# --------------------------------------------------------------------------
# The audio
# --------------------------------------------------------------------------

def speech(converters, source, scratch, seconds, prompt, threshold, budget,
           console):
    """(segments, facts).  Segments carry a `speaker` record each."""
    wav = media.audio(converters.ffmpeg, source,
                      os.path.join(scratch, "audio.wav"), seconds, budget)
    peak = media.peak_db(converters.ffmpeg, wav, budget)
    facts = {"engine": "whisper.cpp", "model": converters.model,
             "peak_db": peak, "silent": peak is None
             or peak <= media.SILENT_DB, "language": None,
             "segments": 0, "words": 0}
    diarized = {"engine": "sherpa-onnx", "cluster_threshold": threshold,
                "labels": []}
    if facts["silent"]:
        console.detail("the audio is silent; nothing to transcribe")
        return [], facts, diarized, []
    threads = max(1, os.cpu_count() or 1)
    console.detail("transcribing with %s" % converters.model)
    segments, facts["language"] = media.transcribe(
        converters.whisper, converters.weights, wav, scratch, prompt, threads,
        budget + SPEECH_PER_SECOND * int(seconds))
    console.detail("separating speakers")
    turns = media.diarize(converters.diarizer,
                          converters.model_path, wav, threads, threshold,
                          budget + DIARIZE_PER_SECOND * int(seconds))
    for segment, label in zip(segments,
                              recording.label_segments(segments, turns)):
        segment["speaker"] = {"label": label, "name": None, "bound_by": None}
    diarized["labels"] = sorted({label for _, _, label in turns})
    facts["repeated_runs"] = [
        {"start_s": segments[first]["start"], "end_s": segments[last]["end"],
         "segments": last - first + 1}
        for first, last in recording.repeated_runs(
            [s["text"] for s in segments])]
    facts["segments"] = len(segments)
    facts["words"] = sum(recording.document_words(s["text"])
                         for s in segments)
    return segments, facts, diarized, turns


def name_speakers(segments, turns, sightings, gaps):
    """Fill `speaker.name` where the video bound a label, and say where it
    did not."""
    names, conflicts = recording.bind_names(turns, sightings)
    for segment in segments:
        bound = names.get(segment["speaker"]["label"])
        if bound:
            segment["speaker"]["name"] = bound["name"]
            segment["speaker"]["bound_by"] = bound["bound_by"]
    labels = sorted({s["speaker"]["label"] for s in segments
                     if s["speaker"]["label"]})
    where = common.unit("recording", 1)
    for label in labels:
        if label in conflicts:
            gaps.record(where, label, "attribution",
                        ValueError("the video named this voice as %s"
                                   % " and as ".join(conflicts[label])),
                        scope="unit")
        elif label not in names:
            gaps.declare(where, label, "attribution",
                         "%s is a voice the diarizer separated; nothing on "
                         "screen said whose it is, so it has no name."
                         % label, scope="unit")
    unresolved = [s for s in segments if not s["speaker"]["label"]]
    if unresolved:
        gaps.declare(where, "%d segments" % len(unresolved), "diarization",
                     "No single voice covers these segments: overlapping "
                     "speech, or speech the diarizer placed in no cluster.",
                     scope="unit")
    return {
        "names": {label: bound["name"] for label, bound in names.items()},
        "segments_bound": sum(1 for s in segments if s["speaker"]["name"]),
        "segments_labeled_only": sum(1 for s in segments
                                     if s["speaker"]["label"]
                                     and not s["speaker"]["name"]),
        "segments_unresolved": len(unresolved),
    }


# --------------------------------------------------------------------------
# The documents
# --------------------------------------------------------------------------

def documents(states, tolerance, gaps, min_states=recording.MIN_STATES):
    """Rebuild every document a window scrolled over, and check each.

    Returns the document records and the reconciliation records, one of
    each per document, in the order the documents first appeared.
    """
    grouping = [{"number": s["number"], "application": s["application"],
                 "title": s["title"], "slide": s["slide"],
                 "text": s["status"] + "\n" + s["text"]} for s in states]
    found, ambiguous, unplaced = recording.group_documents(grouping,
                                                           min_states)
    by_number = {s["number"]: s for s in states}
    records, checks = [], []
    for index, document in enumerate(found, 1):
        name = document["name"] or "%s document %d" % (
            LABELS[document["application"]], index)
        members = [by_number[n] for n in document["states"]]
        where = common.unit("document", index)
        witness = document["witness"]
        if document["kind"] == "deck":
            seen = {}
            for state in members:
                seen.setdefault(state["slide"][0], state)
            text = "\n\n".join(
                "<!-- slide %d, state %d at %s -->\n%s"
                % (slide, state["number"], recording.hm(state["start_s"]),
                   state["text"])
                for slide, state in sorted(seen.items()))
            recovered = len(seen)
            stats = {"windows": len(members), "used": len(seen)}
        else:
            text, stats = recording.stitch(
                (s["number"], s["start_s"], s["text"]) for s in members)
            recovered = recording.document_words(text)
        check = recording.reconcile(
            name, witness["unit"] if witness else "words",
            witness["shown"] if witness else None, recovered, tolerance)
        checks.append(check)
        shown = check["shown"]
        if check["result"] == "over":
            gaps.record(where, name, "reconciliation", ValueError(
                "%d %s rebuilt against %d shown, %+.0f%%: the rebuild holds "
                "more than the document" % (recovered, check["unit"], shown,
                                            check["drift_percent"])),
                scope="unit")
        elif check["result"] == "under":
            gaps.declare(where, name, "reconciliation",
                         "%d of %d %s recovered, %+.0f%%. Usually the part "
                         "never scrolled into view." % (
                             recovered, shown, check["unit"],
                             check["drift_percent"]),
                         scope="%d of %d %s shown" % (recovered, shown,
                                                      check["unit"]))
        elif check["result"] == "unwitnessed":
            gaps.declare(where, name, "reconciliation",
                         "Nothing on screen measured this document, so the "
                         "rebuild of %d words is unchecked." % recovered,
                         scope="unit")
        records.append({
            "number": index, "name": name, "kind": document["kind"],
            "application": document["application"],
            "states": document["states"], "text": text,
            "markdown": "document/%03d.md" % index,
            "reconciliation": check, "windows": stats,
        })
    if ambiguous:
        gaps.declare(common.unit("screen"), "%d states" % len(ambiguous),
                     "extraction",
                     "Two document windows were visible, each with its own "
                     "count, and nothing says which had focus. Their text is "
                     "in their screen units and in no document. States: %s."
                     % ", ".join(str(n) for n in ambiguous), scope="unit")
    if unplaced:
        gaps.declare(common.unit("screen"), "%d states" % len(unplaced),
                     "extraction",
                     "No count, no character count and no legible title "
                     "bound these to a document. Their text is in their "
                     "screen units and in no document. States: %s."
                     % ", ".join(str(n) for n in unplaced), scope="unit")
    return records, checks


# --------------------------------------------------------------------------
# Redaction
# --------------------------------------------------------------------------

def apply_redaction(patterns, states, segments, gaps):
    """Replace every match before anything is grouped, stitched or
    written, so no copy of a match reaches the tree by another road."""
    hits = 0
    def replace(text):
        return recording.redact(text, patterns)

    for state in states:
        where = common.unit("screen", state["number"])
        counts = {}
        for field in ("title", "status"):
            state[field], counts[field] = replace(state[field])
        # The text, the lines under `ocr/` and the labels are one reading;
        # redacting them together is what keeps a match out of all three.
        counts["text"], counts["labels"] = state["reading"].redact(replace)
        state["text"] = state["reading"].text
        for field in ("title", "status", "text", "labels"):
            for _ in range(counts[field]):
                gaps.declare(where, field, "redaction",
                             "Text matching an operator's pattern was "
                             "replaced with %s." % recording.REDACTED)
            hits += counts[field]
    for index, segment in enumerate(segments, 1):
        segment["text"], count = recording.redact(segment["text"], patterns)
        for _ in range(count):
            gaps.declare(common.unit("speech", index), "text", "redaction",
                         "Speech matching an operator's pattern was replaced "
                         "with %s." % recording.REDACTED)
        hits += count
    return hits


# --------------------------------------------------------------------------
# The tree
# --------------------------------------------------------------------------

def fence(text):
    """A code fence longer than any backtick run inside `text`, so a
    fence in the text cannot end the entry early."""
    longest = max([len(run) for run in
                   re.findall(r"`+", text or "")] + [2])
    return "`" * (longest + 1)


def quoted(text):
    mark = fence(text)
    return "%s text\n%s\n%s" % (mark, (text or "").rstrip(), mark)


def speaker_of(segment):
    speaker = segment.get("speaker") or {}
    return speaker.get("name") or speaker.get("label") or "unattributed"


def segment_markdown(number, unit, standalone):
    heading = "#" if standalone else "###"
    first, last = unit[0], unit[-1]
    lines = ["%s Segment %03d - %s to %s, %s" % (
        heading, number, recording.hm(first["start"]),
        recording.hm(last["end"]), speaker_of(first)), ""]
    for segment in unit:
        lines.append("**%s** %s" % (recording.hm(segment["start"]),
                                    segment["text"]))
        lines.append("")
    return "\n".join(lines)


def screen_markdown(state, frame, standalone):
    heading = "#" if standalone else "###"
    lines = ["%s Screen %03d - %s to %s, %s" % (
        heading, state["number"], recording.hm(state["start_s"]),
        recording.hm(state["end_s"]), LABELS[state["application"]]), ""]
    if state["slide"]:
        lines.append("Slide %d of %d, from the status bar." % state["slide"])
    lines.append("Held %d s. Text read by Tesseract from the %s at second "
                 "%d." % (state["end_s"] - state["start_s"],
                          state["treatment"], state["frame_s"]))
    if frame:
        lines.append("Frame kept (%s): %s" % (
            ", ".join(frame["kept_because"]),
            common.asset_link(frame["asset"], standalone,
                              alt="screen %d" % state["number"])))
    else:
        lines.append("Frame not kept; it is second %d of the source."
                     % state["frame_s"])
    found = state.get("reading")
    if state.get("read") is False:
        lines.append("Most of this screen is not text: %d%% of its ink lies "
                     "inside words read with confidence. The frame is kept "
                     "for a later pass to describe."
                     % int(round(100 * found.coverage)))
    lines.append("")
    lines.append(quoted(state["text"]) if state["text"]
                 else "*No text was read from this screen.*")
    lines.append("")
    if found is not None and found.labels:
        lines.append("Read apart from the text, as labels scattered over "
                     "the screen: %s."
                     % ", ".join("`%s`" % w["text"].replace("`", "'")
                                 for w in found.labels))
        lines.append("")
    return "\n".join(lines)


def document_markdown(record, standalone):
    heading = "#" if standalone else "###"
    check = record["reconciliation"]
    if check["result"] == "unwitnessed":
        verdict = "Nothing on screen measured it; unchecked."
    else:
        verdict = ("%d %s recovered against %d shown, %+.1f%%: %s at a "
                   "tolerance of %s%%." % (
                       check["recovered"], check["unit"], check["shown"],
                       check["drift_percent"], check["result"],
                       ("%g" % check["tolerance_percent"])))
    lines = ["%s Document %03d - %s" % (heading, record["number"],
                                        record["name"]), "",
             "Rebuilt from the %s windows of screens %s. The words are "
             "Tesseract's; the order is this tool's, and a `jump` comment "
             "marks where a passage may be missing or repeated."
             % (LABELS[record["application"]],
                ", ".join(str(n) for n in record["states"])),
             "", verdict, "", record["text"].rstrip(), ""]
    return "\n".join(lines)


def body_markdown(source, info, states, units, frames, records, segments):
    """The whole recording, in order: what was said and what was shown,
    interleaved by time, then the rebuilt documents."""
    title = info.get("title") or os.path.splitext(os.path.basename(source))[0]
    lines = ["# %s" % title, "",
             "Source: `%s`, %s long. Derived by screencast-extract; do not "
             "hand edit. Speech is machine transcription and screen text is "
             "OCR; `segment/`, `screen/` and `document/` hold the same "
             "content split, so a reader taking both counts it twice."
             % (os.path.basename(source), recording.hm(info["duration_s"])),
             "",
             "Indexes: %s, %s." % (
                 common.asset_link("transcript.csv", False,
                                   alt="the transcript", embed=False),
                 common.asset_link("screen.csv", False,
                                   alt="the screens", embed=False)),
             "", "## The recording", ""]
    events = [(state["start_s"], 0, "screen", state) for state in states]
    events += [(segments[unit[0]]["start"], 1, "speech", (number, unit))
               for number, unit in enumerate(units, 1)]
    for _, _, kind, item in sorted(events, key=lambda e: (e[0], e[1])):
        if kind == "screen":
            lines.append(screen_markdown(item, frames.get(item["number"]),
                                         standalone=False))
        else:
            number, unit = item
            lines.append(segment_markdown(
                number, [segments[i] for i in unit], standalone=False))
    if records:
        lines += ["## The documents", ""]
        for record in records:
            lines.append(document_markdown(record, standalone=False))
    return "\n".join(lines).rstrip() + "\n"


def write_tree(destination, source, info, states, segments, units, records,
               frames):
    for folder in ("segment", "screen", "document", "asset"):
        os.makedirs(os.path.join(destination, folder), exist_ok=True)
    for number, unit in enumerate(units, 1):
        common.write_text(
            os.path.join(destination, "segment", "%03d.md" % number),
            segment_markdown(number, [segments[i] for i in unit],
                             standalone=True).rstrip() + "\n")
    for state in states:
        common.write_text(
            os.path.join(destination, "screen", "%03d.md" % state["number"]),
            screen_markdown(state, frames.get(state["number"]),
                            standalone=True).rstrip() + "\n")
    for record in records:
        common.write_text(os.path.join(destination, record["markdown"]),
                          document_markdown(record, True).rstrip() + "\n")
    common.write_text(os.path.join(destination, BODY),
                      body_markdown(source, info, states, units, frames,
                                    records, segments))
    with open(os.path.join(destination, "asset", "transcript.csv"), "w",
              encoding="utf-8", newline="") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(["start_s", "end_s", "speaker_label", "speaker_name",
                      "confidence", "text"])
        for s in segments:
            out.writerow([s["start"], s["end"], s["speaker"]["label"] or "",
                          s["speaker"]["name"] or "",
                          "" if s["confidence"] is None else s["confidence"],
                          s["text"]])
    with open(os.path.join(destination, "asset", "screen.csv"), "w",
              encoding="utf-8", newline="") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(["number", "start_s", "end_s", "application", "key",
                      "treatment", "characters", "frame"])
        for s in states:
            frame = frames.get(s["number"])
            out.writerow([s["number"], s["start_s"], s["end_s"],
                          s["application"], s["key"], s["treatment"],
                          len(s["text"]), frame["asset"] if frame else ""])


def excerpt(text, count=10):
    return [line for line in (text or "").splitlines() if line.strip()][:count]


def context_bundle(state, frame, digest, states, segments):
    """What a describer of one kept frame is shown: where the frame sits,
    what was already read from it, and what surrounds it."""
    found = state["reading"]
    index = state["number"] - 1
    before = states[index - 1] if index > 0 else None
    after = states[index + 1] if index + 1 < len(states) else None
    spoken = [{"start_s": s["start"], "end_s": s["end"],
               "speaker": speaker_of(s), "text": s["text"]}
              for s in segments
              if s["start"] < state["end_s"] and s["end"] > state["start_s"]]
    evidence = found.evidence()
    return {
        "asset": frame, "sha256": digest,
        "unit": common.unit("screen", state["number"]),
        "time_s": [state["start_s"], state["end_s"]],
        "application": LABELS[state["application"]],
        "title": state["title"], "status": state["status"],
        "region": evidence["region"],
        "coverage": found.coverage,
        "ocr": evidence["lines"],
        "labels": evidence["labels"],
        "caption": None,
        "before": excerpt(before["text"]) if before else [],
        "after": excerpt(after["text"]) if after else [],
        "spoken": spoken,
    }


def cut_frames(converters, source, destination, states, keep, budget, gaps,
               segments):
    """Cut every kept frame losslessly, and describe each one honestly.

    A frame whose content its screen unit holds carries no `interpretation`
    row.  A frame that does not -- kept for its place in the recording with
    nothing read from it, or kept because most of its ink went unread --
    carries one.  Every kept frame also gets a context bundle and a
    description record in its never-attempted state, keyed on its digest,
    for a later pass to fill.
    """
    frames, assets, descriptions, coverage = {}, [], {}, {}
    folder = os.path.join(destination, "asset")
    os.makedirs(folder, exist_ok=True)
    for state in states:
        reasons = keep.get(state["number"])
        if not reasons:
            continue
        name = "%03d-frame.png" % state["number"]
        path = os.path.join(folder, name)
        media.frame_at(converters.ffmpeg, source, state["frame_s"] + 0.5,
                       path, budget)
        digest = common.sha256_of(path)
        found = state["reading"]
        read = bool(state["read"])
        frames[state["number"]] = {"asset": name, "kept_because": reasons}
        assets.append({"asset": name, "screen": state["number"],
                       "kind": "image", "sha256": digest,
                       "kept_because": reasons, "read": read,
                       "coverage": found.coverage})
        pointer = common.write_context(
            destination, name,
            context_bundle(state, name, digest, states, segments))
        descriptions[digest] = common.description_record(name, pointer)
        coverage[digest] = found.coverage
        where = common.unit("screen", state["number"])
        if not state["text"].strip():
            gaps.uninterpreted(
                where, name,
                "a frame kept for its place in the recording; no text was "
                "read from it and nothing has described it")
        elif not read:
            gaps.uninterpreted(
                where, name,
                "most of this frame is not text: %.0f%% of its ink lies "
                "inside words read with confidence, and nothing has "
                "described the rest" % (100 * found.coverage))
    assets.append({"asset": "transcript.csv", "kind": "data",
                   "unit": "all segments"})
    assets.append({"asset": "screen.csv", "kind": "data",
                   "unit": "all screens"})
    return frames, assets, descriptions, coverage


def read_evidence(destination, states, floor, gaps):
    """Each screen's lines under `ocr/`, and a `recognition` row for each
    screen whose words average below the floor."""
    summaries = {}
    for state in states:
        found = state["reading"]
        path = common.write_evidence(destination,
                                     "screen-%03d" % state["number"],
                                     found.evidence())
        summaries[state["number"]] = found.summary(path)
        if found.confidence is not None and found.confidence < floor:
            gaps.declare(
                common.unit("screen", state["number"]), "text",
                "recognition",
                "Tesseract's words on this screen average %.1f confidence, "
                "below the floor of %g; the text may be misread. Lines and "
                "confidences: %s." % (found.confidence, floor, path))
    return summaries


# --------------------------------------------------------------------------
# One recording
# --------------------------------------------------------------------------

def settle_options(options):
    settled = {
        "tolerance": number(options, "tolerance", recording.TOLERANCE,
                            float),
        "keep_held": number(options, "keep_held", recording.KEEP_HELD),
        "max_duration": common.ceiling(options, "max_duration",
                                       MAX_DURATION),
        "budget": number(options, "convert_timeout", CONVERT_TIMEOUT)
        or CONVERT_TIMEOUT,
    }
    try:
        settled["patterns"] = recording.compile_patterns(
            options.redact_pattern)
    except ValueError as error:
        raise SourceError(str(error), common.EXIT_USAGE)
    settled["cluster_threshold"] = number(
        options, "cluster_threshold", media.CLUSTER_THRESHOLD, float)
    if not 0 < settled["cluster_threshold"] <= 1:
        raise SourceError("--cluster-threshold must be above 0 and at most 1",
                          common.EXIT_USAGE)
    settled["ocr_floor"] = number(options, "ocr_floor",
                                  reading.RECOGNITION_FLOOR, float)
    if settled["ocr_floor"] > 100:
        raise SourceError("--ocr-floor is a confidence, 0 to 100",
                          common.EXIT_USAGE)
    settled["prompt"], settled["vocabulary"], settled["terms"] = \
        vocabulary(options.vocabulary)
    return settled


def extract_one(source, options, console):
    if not os.path.isfile(source):
        raise SourceError(f"{source}: no such file")
    if not source.lower().endswith(NATIVE):
        raise SourceError("%s: not a recording this tool reads (%s)"
                          % (source, ", ".join(NATIVE)), common.EXIT_USAGE)
    console.info(os.path.basename(source))

    # Before ffmpeg is looked for at all.  This tool is the one whose
    # re-extraction costs minutes rather than seconds, so the skip is worth
    # most here.
    destination = os.path.join(
        options.output or os.path.dirname(os.path.abspath(source)),
        common.slugify(os.path.splitext(os.path.basename(source))[0],
                       "recording"))
    current = common.current_tree(source, destination, MARKER, PROG,
                                  __version__, options, console)
    if current is not None:
        return current

    settled = settle_options(options)
    ffmpeg = media.find("ffmpeg", options.ffmpeg, "--ffmpeg", "ffmpeg")
    info = media.probe(ffprobe_beside(ffmpeg), source)
    converters = Converters(options, info["audio"] is not None,
                            settled["budget"],
                            (settled["terms"], settled["vocabulary"]))

    ceiling = settled["max_duration"]
    seconds = info["duration_s"]
    if ceiling and seconds > ceiling:
        seconds = float(ceiling)

    if options.dry_run:
        console.info("  would write %s: %s of recording"
                     % (destination, recording.hm(seconds)))
        return {"source": source, "destination": destination,
                "duration_s": info["duration_s"], "dry_run": True}

    gaps = common.Gaps()
    if seconds < info["duration_s"]:
        gaps.declare(common.unit("recording", 1), "the rest of the recording",
                     "time beyond the duration ceiling",
                     "%d of %d seconds read; raise the ceiling with "
                     "--max-duration." % (seconds, info["duration_s"]),
                     scope="recording")

    budget = settled["budget"]
    with tempfile.TemporaryDirectory(prefix="screencast-extract-") as scratch:
        sampled = os.path.join(scratch, "frames")
        os.makedirs(sampled)
        console.detail("sampling one frame a second")
        frames = media.sample(ffmpeg, source, sampled, seconds,
                              budget + int(seconds))
        if not frames:
            raise SourceError("%s: ffmpeg produced no frames" % source,
                              common.EXIT_PARSE)
        states = screen_states(frames, converters.reader, console)

        segments, speech_facts, speakers, turns = [], None, None, []
        if info["audio"] is not None:
            segments, speech_facts, speakers, turns = speech(
                converters, source, scratch, seconds, settled["prompt"],
                settled["cluster_threshold"], budget, console)
            speech_facts["vocabulary"] = settled["vocabulary"]

    hits = apply_redaction(settled["patterns"], states, segments, gaps)
    if speakers is not None:
        # Sightings of a name beside the active speaker's highlight.  None
        # are made yet: no detector has evidence of working across Teams
        # versions, and a wrong name is worse than none.
        speakers.update(name_speakers(segments, turns, [], gaps))
    for run in (speech_facts or {}).get("repeated_runs", []):
        gaps.record(common.unit("recording", 1),
                    "speech %s to %s" % (recording.hm(run["start_s"]),
                                         recording.hm(run["end_s"])),
                    "transcription",
                    ValueError("the recognizer wrote the same text %d times "
                               "in a row; what was said there is not in the "
                               "transcript" % run["segments"]),
                    scope="recording")
    units = recording.speech_units(segments)
    records, checks = documents(states, settled["tolerance"], gaps)
    keep = recording.retained(states, settled["keep_held"])

    common.prepare_destination(destination, MARKER, PROG, __version__,
                               options.force, console, BODY,
                               noun="recording")
    summaries = read_evidence(destination, states, settled["ocr_floor"],
                              gaps)
    frames, assets, descriptions, coverage = cut_frames(
        converters, source, destination, states, keep, budget, gaps,
        segments)
    write_tree(destination, source, info, states, segments, units, records,
               frames)
    written = write_manifest(destination, source, info, options, settled,
                              converters, states, frames, segments, units,
                              records, checks, speech_facts, speakers,
                              assets, descriptions, gaps, hits, seconds,
                              summaries, coverage)
    report(console, source, states, segments, records, gaps)
    return {
        "source": source,
        "destination": destination,
        "duration_s": info["duration_s"],
        "screens": len(states),
        "segments": len(units),
        "documents": len(records),
        "gaps": len(gaps),
        "sha256": written["source"]["sha256"],
    }


def report(console, source, states, segments, records, gaps):
    console.info("  %d screens, %d speech segments, %d documents, %d gaps"
                 % (len(states), len(segments), len(records), len(gaps)))
    for record in records:
        check = record["reconciliation"]
        console.detail("document %d %s: %s" % (record["number"],
                                               record["name"],
                                               check["result"]))
    for row in gaps:
        console.detail("gap: %s %s: %s on %s -- %s"
                       % (row["unit"].get("kind"), row["unit"].get("number"),
                          row["object"], row["access"], row["detail"]))
    if gaps:
        console.warn("%s: %d gap%s; manifest.json says what was not read"
                     % (os.path.basename(source), len(gaps),
                        "" if len(gaps) == 1 else "s"))


def write_manifest(destination, source, info, options, settled, converters,
                   states, frames, segments, units, records, checks,
                   speech_facts, speakers, assets, descriptions, gaps, hits,
                   seconds, summaries, coverage):
    block = dict(info)
    if options.redact:
        # The note Snagit and its kin write names the capture hardware, and
        # on the recording measured it named the presenter's own devices.
        block.pop("capture_note", None)
    applications = {}
    for state in states:
        applications[state["application"]] = \
            applications.get(state["application"], 0) + 1
    block.update({
        "converters": converters.versions(),
        "sampling": {"frames_per_second": 1,
                     "seconds_read": round(seconds, 3),
                     "hash_threshold_bits_of_1024": recording.HASH_THRESHOLD},
        "speech": speech_facts,
        "speakers": speakers,
        "screens": len(states),
        "screens_by_application": applications,
        "screens_with_text": sum(1 for s in states if s["text"].strip()),
        "screens_read": sum(1 for s in states if s["read"]),
        "screens_not_read": sum(1 for s in states if s["read"] is False),
        "ocr": {"engine": converters.reader.provenance()["engine"],
                "models": converters.reader.provenance()["models"],
                "language": converters.reader.language,
                "floor": settled["ocr_floor"],
                "coverage_read": reading.COVERAGE_READ},
        "frames_kept": len(frames),
        "keep_held_s": settled["keep_held"],
        "tolerance_percent": settled["tolerance"],
        "reconciliations": checks,
        "redaction": {"patterns": len(settled["patterns"]), "hits": hits},
    })
    manifest = common.manifest_core(PROG, __version__, source, NATIVE, gaps,
                                    BODY, libraries=LIBRARIES)
    segment_entries = [
        {"number": number, "markdown": "segment/%03d.md" % number,
         "start_s": segments[unit[0]]["start"],
         "end_s": segments[unit[-1]]["end"],
         "speaker": segments[unit[0]]["speaker"],
         "text": " ".join(segments[i]["text"] for i in unit),
         "confidence": [segments[i]["confidence"] for i in unit]}
        for number, unit in enumerate(units, 1)]
    screen_entries = [
        {"number": s["number"], "markdown": "screen/%03d.md" % s["number"],
         "start_s": s["start_s"], "end_s": s["end_s"],
         "application": s["application"],
         "key": {"by": s["key"],
                 "value": list(s["announcement"])
                 if s["announcement"] else None},
         "treatment": s["treatment"],
         "text": s["text"],
         "read": s["read"],
         "ocr": summaries[s["number"]],
         "labels": [w["text"] for w in s["reading"].labels],
         "frame": frames.get(s["number"])}
        for s in states]
    document_entries = [
        {"number": r["number"], "markdown": r["markdown"],
         "name": r["name"], "kind": r["kind"],
         "application": r["application"], "screens": r["states"],
         "windows": r["windows"], "reconciliation": r["reconciliation"]}
        for r in records]
    block["characters"] = common.measure_units(
        destination, segment_entries, screen_entries, document_entries)
    manifest.update({
        "recording": block,
        "segments": segment_entries,
        "screens": screen_entries,
        "documents": document_entries,
        "assets": assets,
        "descriptions": descriptions,
        "descriptions_owed": common.descriptions_owed(descriptions,
                                                      coverage),
    })
    common.write_json(os.path.join(destination, "manifest.json"), manifest)
    return manifest


def main(argv=None):
    return common.run(PROG, __version__, ENV_PREFIX, __doc__, "<recording>",
                      extract_one, requires=(("PIL", "pillow"),),
                      values=VALUES, repeated=REPEATED, argv=argv,
                      extra="screencast", json_key="recordings")


if __name__ == "__main__":
    sys.exit(main())
