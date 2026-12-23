"""Measure whether a word list or a pattern file changes what Tesseract
reads, for question 13 of doc/proposal/reading-pixels-and-describing-them.md:
is `--vocabulary` worth passing to Tesseract as `--user-words`, and is a
`--user-patterns` option worth having.

The material is the sibling measurement's: `ocr-reading/ocr_reading.py`
renders the same 24 stills and cuts the same compressed frames, so a
verdict here is about the same text the reader was tuned on.  The word list
is every token of the truth, which is the most a vocabulary could ever
know; if that moves nothing, no operator's list will.  Verdicts are words;
the numbers beside them are context and move between runs.

    python ocr_vocabulary.py --tesseract EXE --ffmpeg EXE --tessdata DIR
                             --fonts DIR --work DIR [--jobs N]
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                os.pardir, "ocr-reading"))
import ocr_reading  # noqa: E402

VERSION = "1.1"
SCALE = 2
# The sibling's tie margin: two candidates within half a point of mean
# character error are the same on this material.
MARGIN = 0.5
MODELS = [("fast", 1), ("best", 1), ("standard", 1), ("standard", 0)]
CANDIDATES = ("none", "words", "patterns", "both")
# The lines an identifier list is meant for: the one with a lane code and
# a parcel number, and the one of confusable shapes.
IDENTIFIER_LINES = (1, 10)
# Shapes an operator's identifiers have, in Tesseract's pattern language:
# \d digit, \a lower, \A upper, \n alphanumeric.
PATTERNS = [r"\d\d\d\d\d\d\d\d", r"\A\A-\d\A", r"tmp_\n\n\n\n\n\n",
            r"\d\d\d\d-\d\d-\d\d", r"\A\d", r"\A\A\A\A_\A\A\A\A"]

args = None
warnings = {}


def vocabulary():
    seen, words = set(), []
    for line in ocr_reading.LINES:
        for token in re.findall(r"[A-Za-z0-9_][A-Za-z0-9_.\-]*", line):
            if token not in seen:
                seen.add(token)
                words.append(token)
    return words


def tesseract(image, model, candidate, files):
    name, oem = model
    with tempfile.TemporaryDirectory(prefix="ocr-vocabulary-") as scratch:
        path = os.path.join(scratch, "in.png")
        image.save(path)
        command = [args.tesseract, path, "stdout", "--psm", "6",
                   "--oem", str(oem),
                   "--tessdata-dir", os.path.join(args.tessdata, name),
                   "-l", "eng"]
        if candidate in ("words", "both"):
            command += ["--user-words", files["words"]]
        if candidate in ("patterns", "both"):
            command += ["--user-patterns", files["patterns"]]
        env = dict(os.environ, OMP_THREAD_LIMIT="1")
        result = subprocess.run(command, capture_output=True, env=env)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.decode("utf-8", "replace")[:300])
    for line in result.stderr.decode("utf-8", "replace").splitlines():
        line = line.strip()
        if line and "Estimating resolution" not in line:
            warnings.setdefault((ocr_reading.model_name(model), candidate),
                                line)
    return result.stdout.decode("utf-8", "replace")


def run(job):
    key, kind, model, candidate, path, files = job
    image = ocr_reading.prepare(ocr_reading.Image.open(path), SCALE)
    text = tesseract(image, model, candidate, files)
    return key, kind, model, candidate, text


def verdict(delta):
    if delta <= -MARGIN:
        return "helps"
    if delta >= MARGIN:
        return "hurts"
    return "tie"


def main():
    global args
    parser = argparse.ArgumentParser()
    for name in ("tesseract", "ffmpeg", "tessdata", "fonts", "work"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()
    ocr_reading.args = args
    items = ocr_reading.material()
    words = vocabulary()
    os.makedirs(args.work, exist_ok=True)
    files = {"words": os.path.join(args.work, "user-words.txt"),
             "patterns": os.path.join(args.work, "user-patterns.txt")}
    with open(files["words"], "w", encoding="utf-8") as out:
        out.write("\n".join(words) + "\n")
    with open(files["patterns"], "w", encoding="utf-8") as out:
        out.write("\n".join(PATTERNS) + "\n")
    print("material  %d stills, middle video frame of each; %d words, "
          "%d patterns" % (len(items), len(words), len(PATTERNS)))

    jobs = []
    for item in items:
        for kind, path in (("clean", item[1]),
                           ("video", ocr_reading.frame(item,
                                                       ocr_reading.MIDDLE))):
            for model in MODELS:
                for candidate in CANDIDATES:
                    jobs.append((item[0], kind, model, candidate, path,
                                 files))
    texts = {}
    with ThreadPoolExecutor(args.jobs) as pool:
        for key, kind, model, candidate, text in pool.map(run, jobs):
            texts[(key, kind, model, candidate)] = text

    truth = "\n".join(ocr_reading.LINES)
    ident_truth = "\n".join(ocr_reading.LINES[i] for i in IDENTIFIER_LINES)
    print()
    print("== Q13 vocabulary: mean CER (percent), all lines / identifier "
          "lines, clean and video together")
    for model in MODELS:
        name = ocr_reading.model_name(model)
        errors, ident, changed = {}, {}, {}
        for candidate in CANDIDATES:
            cers, icers, differs = [], [], 0
            for item in items:
                for kind in ("clean", "video"):
                    text = texts[(item[0], kind, model, candidate)]
                    cers.append(ocr_reading.cer(truth, text))
                    lines = [l for l in text.splitlines() if l.strip()]
                    picked = [lines[i] for i in IDENTIFIER_LINES
                              if i < len(lines)]
                    icers.append(ocr_reading.cer(ident_truth,
                                                 "\n".join(picked)))
                    base = texts[(item[0], kind, model, "none")]
                    if ocr_reading.norm(text) != ocr_reading.norm(base):
                        differs += 1
            errors[candidate] = 100 * ocr_reading.mean(cers)
            ident[candidate] = 100 * ocr_reading.mean(icers)
            changed[candidate] = differs
        print("  %-16s %s" % (name, "  ".join(
            "%s %5.2f/%5.2f" % (c, errors[c], ident[c]) for c in CANDIDATES)))
        total = 2 * len(items)
        for candidate in CANDIDATES[1:]:
            print("verdict  q13_%s_%s=%s  (delta %+.2f, identifiers %+.2f, "
                  "text differs on %d of %d images)"
                  % (candidate, name,
                     verdict(errors[candidate] - errors["none"]),
                     errors[candidate] - errors["none"],
                     ident[candidate] - ident["none"],
                     changed[candidate], total))
            print("verdict  q13_effect_%s_%s=%s"
                  % (candidate, name,
                     "some" if changed[candidate] else "none"))
    print()
    for (name, candidate), line in sorted(warnings.items()):
        print("stderr  %s %s: %s" % (name, candidate, line[:160]))


if __name__ == "__main__":
    main()
