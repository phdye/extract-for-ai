"""Measure whether a screen read with its application's treatment -- an
Office window cropped to its document, a dark window inverted -- ever
covers far less of its ink than the same frame read whole, for question 14
of doc/proposal/reading-pixels-and-describing-them.md.  The proposal's
design section proposed re-reading such a state whole; this asks whether
the case arises.

The material is the suite's committed screencast fixtures, read through
the package itself: the states are the ones `screencast-extract` would
find, each read once with its treatment, as the tool reads it, and once
whole.  Verdicts are words; the numbers beside them are context.

    python crop_check.py --tesseract EXE --ffmpeg EXE --fixtures DIR
                         --work DIR
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, os.pardir, os.pardir, os.pardir,
                                os.pardir, "src"))
from extract_for_ai import media, reading, screencast_extract  # noqa: E402

VERSION = "1.0"
# A treated read covers "far" less than the whole-frame read when the gap
# is at least this share of the ink.
FAR = 0.25
TIMEOUT = 300


class Quiet(object):
    def detail(self, message):
        pass


def main():
    parser = argparse.ArgumentParser()
    for name in ("tesseract", "ffmpeg", "fixtures", "work"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    reader = reading.Reader(args.tesseract)
    fixtures = sorted(name for name in os.listdir(args.fixtures)
                      if name.endswith(".mp4"))
    print("material  %d fixtures; treatments as the tool applies them; "
          "far is a gap of %.2f" % (len(fixtures), FAR))
    print()
    print("== Q14 treated read against whole-frame read, per state: "
          "coverage treated/whole, confidence treated/whole")
    any_far, counts = False, {}
    for name in fixtures:
        stem = name[:-4]
        folder = os.path.join(args.work, stem)
        os.makedirs(folder, exist_ok=True)
        source = os.path.join(args.fixtures, name)
        frames = media.sample(args.ffmpeg, source, folder, 3600, TIMEOUT)
        states = screencast_extract.screen_states(frames, reader, Quiet())
        far, treated_states, above = 0, 0, 0
        for state in states:
            treated = state["reading"]
            treatment = treated.provenance["treatment"]
            counts[treatment] = counts.get(treatment, 0) + 1
            if treatment == "whole frame":
                continue
            treated_states += 1
            image = reading.open_image(frames[state["frame_s"]])
            whole = reader.read(image, treatment="whole frame")
            a = treated.coverage if treated.coverage is not None else 0.0
            b = whole.coverage if whole.coverage is not None else 0.0
            gap = b - a
            if gap >= FAR:
                far += 1
            if a >= b:
                above += 1
            print("  %-10s state %3d %-9s %-10s %.3f/%.3f  %5.1f/%5.1f%s"
                  % (stem, state["number"], treatment,
                     state["application"], a, b,
                     treated.confidence or 0.0, whole.confidence or 0.0,
                     "  FAR" if gap >= FAR else ""))
        any_far = any_far or far > 0
        print("verdict  q14_%s=%s  (%d treated states, %d far below "
              "whole, %d at or above whole)"
              % (stem, "some" if far else "none", treated_states, far,
                 above))
    print("verdict  q14_treated_below_whole=%s"
          % ("sometimes" if any_far else "never"))
    print("treatments  %s" % "  ".join("%s %d" % item
                                       for item in sorted(counts.items())))


if __name__ == "__main__":
    main()
