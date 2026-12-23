#!/usr/bin/env python3
"""Build the screencast fixtures: short recordings of known content.

Usage: make.py [--font TTF] [--espeak PATH] [--ffmpeg PATH]
               [--only NAME]... <out-dir>

Each fixture is a captured desktop that never existed: frames drawn with
Pillow at the size of the recording the tool was designed against, a title
bar, a status bar that says what the window says about itself, and a
document scrolled a few lines at a time.  `ffmpeg` encodes the frames at one
a second.  Where a fixture needs speech it is synthesized with espeak-ng in
two voices; elsewhere the audio is silence.

The recordings are committed, because the fonts and the speech synthesizer
that drew them are not on every host.  This script is how they were made
and how to make them again; `EXPECTED` below is what each one holds, and the
suite reads it rather than repeating the numbers.

Rebuilt on 2026-09-15 on Linux with DejaVu Sans, espeak-ng 1.51 and
ffmpeg 6.1.  `diagram` was added on 2026-09-17 with `--only`, which
rebuilds the named fixtures and leaves the others, and their entries in
expected.json, as they were.

On 2026-12-21 the words, headings and spoken lines moved to a warehouse
that ships parcels, and every fixture was rebuilt on Windows under Cygwin
with DejaVu Sans, espeak-ng 1.52.0 and ffmpeg 9.1, `voices` on 2026-12-22.
Native Windows programs there need Windows-form paths, so the scratch
directory was named that way through TMPDIR.
"""

import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 1318, 822
SIZE = 24
LINE = 34
CONTENT_TOP = int(0.25 * HEIGHT)
CONTENT_BOTTOM = int(0.90 * HEIGHT)
VISIBLE = (CONTENT_BOTTOM - CONTENT_TOP) // LINE
STEP = 6
HOLD = 3

VOCABULARY = (
    "parcel scanning account balance carrier period invoice schedule "
    "customer volume fuel surcharge credit route region contract "
    "adjustment manifest summary report monthly quarterly depot "
    "pallet dock trailer capacity forecast baseline window review "
    "approval process record ledger total posting error status report"
).split()

WORD = re.compile(r"[A-Za-z0-9_]+")


def prose(seed, lines, words=9):
    rng = random.Random(seed)
    out = []
    for number in range(1, lines + 1):
        body = " ".join(rng.choice(VOCABULARY) for _ in range(words - 1))
        out.append("%d. %s" % (number, body.capitalize()))
    return out


def count(lines):
    return len(WORD.findall("\n".join(lines)))


class Painter(object):
    def __init__(self, font):
        self.font = ImageFont.truetype(font, SIZE)
        self.small = ImageFont.truetype(font, 20)

    def window(self, title, status, lines, dark=False, ribbon=True):
        ground, ink = ((30, 30, 30), (220, 220, 220)) if dark \
            else ((255, 255, 255), (0, 0, 0))
        image = Image.new("RGB", (WIDTH, HEIGHT), ground)
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, WIDTH, 44), fill=(240, 240, 240))
        draw.text((20, 10), title, font=self.small, fill=(0, 0, 0))
        if ribbon:
            draw.rectangle((0, 50, WIDTH, CONTENT_TOP - 12),
                           fill=(245, 245, 245))
        y = CONTENT_TOP
        for line in lines:
            draw.text((60, y), line, font=self.font, fill=ink)
            y += LINE
        draw.rectangle((0, HEIGHT - 50, WIDTH, HEIGHT), fill=(240, 240, 240))
        draw.text((20, HEIGHT - 40), status, font=self.small, fill=(0, 0, 0))
        return image

    def slide(self, title, status, lines, number, pointer=None):
        """A PowerPoint window: a rail of thumbnails on the left, the slide
        on the canvas beside it, a banner whose place differs per slide."""
        image = self.window(title, status, [], ribbon=True)
        draw = ImageDraw.Draw(image)
        left = int(0.21 * WIDTH)
        for i in range(4):
            draw.rectangle((20, CONTENT_TOP + i * 110, left - 30,
                            CONTENT_TOP + i * 110 + 90),
                           outline=(120, 120, 120), width=2)
        top = CONTENT_TOP + 10
        banner = (left + 40 * number, top, left + 40 * number + 500, top + 60)
        draw.rectangle(banner, fill=(40 + 60 * number, 90, 170))
        y = top + 90
        for line in lines:
            draw.text((left + 30, y), line, font=self.font, fill=(0, 0, 0))
            y += LINE
        if pointer:
            x, y = pointer
            # A pointer and the tooltip it raised: enough pixels to move a
            # difference hash past its threshold, and no new words.
            draw.polygon([(x, y), (x, y + 24), (x + 16, y + 18)],
                         fill=(0, 0, 0))
            draw.rectangle((x - 300, y + 30, x + 120, y + 200),
                           fill=(60, 60, 60), outline=(0, 0, 0))
        return image

    def diagram(self, title, status, heading, labels):
        """A drawing program's window: a heading, a row of labelled boxes
        joined by arrows, and a loop back.  Most of the ink is lines."""
        image = self.window(title, status, [], ribbon=False)
        draw = ImageDraw.Draw(image)
        draw.text((60, CONTENT_TOP - 80), heading, font=self.font,
                  fill=(0, 0, 0))
        top, height, width, gap = 330, 110, 190, 60
        for index, label in enumerate(labels):
            left = 60 + index * (width + gap)
            draw.rectangle((left, top, left + width, top + height),
                           outline=(0, 0, 0), width=5)
            draw.text((left + 24, top + 38), label, font=self.small,
                      fill=(0, 0, 0))
            if index < len(labels) - 1:
                y = top + height // 2
                draw.line((left + width, y, left + width + gap, y),
                          fill=(0, 0, 0), width=5)
                draw.polygon([(left + width + gap, y),
                              (left + width + gap - 16, y - 9),
                              (left + width + gap - 16, y + 9)],
                             fill=(0, 0, 0))
        first = 60 + width // 2
        last = 60 + (len(labels) - 1) * (width + gap) + width // 2
        draw.line((first, top + height, first, top + height + 160,
                   last, top + height + 160, last, top + height),
                  fill=(0, 0, 0), width=5)
        draw.ellipse(((first + last) // 2 - 90, top + height + 110,
                      (first + last) // 2 + 90, top + height + 210),
                     outline=(0, 0, 0), width=5)
        return image

    def picture(self):
        """A frame with no text at all: shapes, the way a photograph or a
        diagram reaches OCR."""
        image = Image.new("RGB", (WIDTH, HEIGHT), (70, 110, 160))
        draw = ImageDraw.Draw(image)
        for i in range(9):
            draw.ellipse((80 + i * 130, 200 + (i % 3) * 120,
                          200 + i * 130, 320 + (i % 3) * 120),
                         fill=(200, 160 - i * 10, 60 + i * 15))
        return image


def scrolled(document, offsets):
    return [document[o:o + VISIBLE] for o in offsets]


def word_frames(painter, name, document, offsets, shown):
    title = "%s.docx - Word" % name
    status = "Page 1 of 3      %s words      English (United States)" % (
        "{:,}".format(shown))
    return [painter.window(title, status, window)
            for window in scrolled(document, offsets)]


def build(painter, espeak):
    """{fixture: (frames, speech or None, expected)}."""
    fixtures = {}
    offsets = list(range(0, 43, STEP))

    report = prose(1, 60)
    whole = count(report)
    fixtures["agreed"] = (
        word_frames(painter, "Alpha_Report", report, offsets, whole), None,
        {"words": whole, "result": "agreed", "states": len(offsets)})

    brief = prose(2, 60)
    shown = count(brief[:VISIBLE + 42]) * 2
    fixtures["under"] = (
        word_frames(painter, "Beta_Brief", brief, offsets, shown), None,
        {"words": count(brief), "shown": shown, "result": "under"})

    # The window at offset 12 comes back after 30, which is a reader
    # scrolling up.  The stitcher must not take it twice; the drawn count
    # understates the text, so what it does take is over the witness.
    notes = prose(3, 60)
    shown = int(count(notes) * 0.7)
    fixtures["over"] = (
        word_frames(painter, "Gamma_Notes", notes,
                    [0, 6, 12, 18, 24, 30, 12, 36, 42], shown), None,
        {"words": count(notes), "shown": shown, "result": "over"})

    # Slide 2 is shown twice with the pointer moved between, which a hash
    # alone would call two states and the status bar calls one.
    slides = []
    for number, pointer in ((1, None), (2, None), (2, (900, 500)), (3, None)):
        lines = ["Slide heading number %d" % number, ""] + \
            prose(10 + number, 4, 6)
        slides.append(painter.slide(
            "Quarterly_Review.pptx - PowerPoint",
            "Slide %d of 4      Notes      Comments" % number,
            lines, number, pointer))
    fixtures["deck"] = (slides, None,
                        {"slides_shown": 3, "slides_total": 4,
                         "screens": 3, "result": "under"})

    fixtures["retention"] = (
        [painter.window("Alpha_Report.docx - Word",
                        "Page 1 of 1      %d words" % count(report[:VISIBLE]),
                        report[:VISIBLE])] * 2
        + [painter.picture()] * 6,
        None, {"keep_held": 5, "interpretation_rows": 1})

    # A diagram under a one-line heading.  Its labels sit inside boxes,
    # where a page reader finds none of them; most of its ink is lines, so
    # the screen is not read, keeps its frame and carries one row.
    labels = ["Ingest", "Validate", "Post", "Reconcile", "Report"]
    fixtures["diagram"] = (
        [painter.diagram("Process_Flow.vsdx - Visio",
                         "Page 1 of 1      Width 11 in.",
                         "Nightly shipping process", labels)] * 2,
        None, {"labels": labels, "heading": "Nightly shipping process",
               "interpretation_rows": 1})

    token = "ZX9Q-TOKEN-4471"
    # The last line is typographic punctuation, which Tesseract writes as
    # UTF-8.  A reader that decodes it in the console's code page loses
    # the whole frame's text on Windows, and said nothing when it did.
    secret = ["Connection settings for the staging host", "",
              "api key = %s" % token, "retry limit = 5",
              "the key %s expires monthly" % token,
              "\u201cRotate it\u201d \u2014 the operator\u2019s note"]
    fixtures["redact"] = (
        [painter.window("settings.txt - Notepad", "Ln 3, Col 1", secret,
                        ribbon=False)] * 4, None,
        {"token": token, "pattern": r"ZX9Q-TOKEN-\d+", "occurrences": 2,
         "typographic": "\u201cRotate it\u201d"})

    if espeak:
        lines = [
            ("en-us", 40, "Good morning. This is the first speaker. I will "
                          "describe the monthly shipping report."),
            ("en-gb+f4", 85, "Thank you. I am the second speaker, and I have "
                             "a question about the fuel surcharge."),
            ("en-us", 40, "The fuel surcharge is computed from the longest "
                          "route in the period."),
            ("en-gb+f4", 85, "That answers it. Please send the schedule "
                             "before Friday."),
        ]
        board = painter.window("Weekly call", "Meeting in progress",
                               ["Weekly shipping call", "",
                                "Agenda: monthly report, fuel surcharge"],
                               ribbon=False)
        # Two voices from one formant synthesizer sound alike to an
        # embedding model trained on people: at sherpa-onnx's default
        # threshold of 0.9 the diarizer hears one speaker.  0.3 separates
        # them.  The case certifies how labels are carried, not how well
        # real voices are told apart.
        fixtures["voices"] = ([board] * 2, lines,
                              {"speakers": 2, "turns": len(lines),
                               "cluster_threshold": 0.3})
    return fixtures


def speak(espeak, ffmpeg, lines, scratch):
    """The lines, spoken in turn with a pause between, as one wav."""
    parts = []
    for index, (voice, pitch, text) in enumerate(lines):
        path = os.path.join(scratch, "turn%02d.wav" % index)
        subprocess.check_call([espeak, "-v", voice, "-p", str(pitch),
                               "-s", "150", "-w", path, text])
        parts.append(path)
    listing = os.path.join(scratch, "turns.txt")
    silence = os.path.join(scratch, "pause.wav")
    subprocess.check_call([ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                           "-f", "lavfi", "-i",
                           "anullsrc=r=22050:cl=mono", "-t", "0.8", silence])
    with open(listing, "w") as handle:
        for path in parts:
            handle.write("file '%s'\nfile '%s'\n" % (path, silence))
    joined = os.path.join(scratch, "speech.wav")
    subprocess.check_call([ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                           "-f", "concat", "-safe", "0", "-i", listing,
                           "-ar", "16000", "-ac", "1", joined])
    return joined


def duration_of(ffprobe, path):
    out = subprocess.check_output([ffprobe, "-v", "error", "-show_entries",
                                   "format=duration", "-of", "csv=p=0", path])
    return float(out.decode().strip())


def encode(ffmpeg, frames, audio, destination, scratch, hold):
    stem = os.path.join(scratch, os.path.basename(destination))
    os.makedirs(stem, exist_ok=True)
    number = 0
    for frame in frames:
        for _ in range(hold):
            number += 1
            frame.save(os.path.join(stem, "%04d.png" % number))
    seconds = number
    command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
               "-framerate", "1", "-i", os.path.join(stem, "%04d.png")]
    if audio:
        command += ["-i", audio]
    else:
        command += ["-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono"]
    command += ["-t", str(seconds), "-map", "0:v", "-map", "1:a",
                "-c:v", "libx264", "-preset", "veryslow", "-crf", "20",
                "-pix_fmt", "yuv420p", "-r", "5", "-c:a", "aac", "-b:a",
                "48k", destination]
    subprocess.check_call(command)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="make.py", description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output")
    parser.add_argument("--font",
                        default="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    parser.add_argument("--espeak", default=shutil.which("espeak-ng"))
    parser.add_argument("--ffmpeg", default=shutil.which("ffmpeg"))
    parser.add_argument("--only", action="append", default=[],
                        help="build this fixture and no other; repeatable")
    options = parser.parse_args(argv)
    if not options.ffmpeg:
        parser.error("ffmpeg is needed; name it with --ffmpeg")
    ffprobe = os.path.join(os.path.dirname(options.ffmpeg), "ffprobe")
    painter = Painter(options.font)
    listing = os.path.join(options.output, "expected.json")
    expected = {}
    if options.only and os.path.exists(listing):
        with open(listing) as handle:
            expected = json.load(handle)
    with tempfile.TemporaryDirectory() as scratch:
        for name, (frames, lines, facts) in build(painter,
                                                   options.espeak).items():
            if options.only and name not in options.only:
                continue
            audio = speak(options.espeak, options.ffmpeg, lines, scratch) \
                if lines else None
            hold = HOLD
            if audio:
                hold = int(duration_of(ffprobe, audio) / len(frames)) + 1
            destination = os.path.join(options.output, name + ".mp4")
            encode(options.ffmpeg, frames, audio, destination, scratch, hold)
            facts["seconds"] = hold * len(frames)
            expected[name] = facts
            print(name, os.path.getsize(destination), facts)
    with open(listing, "w") as handle:
        json.dump(expected, handle, indent=2, sort_keys=True)
        handle.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
