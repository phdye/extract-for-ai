"""Measure how Tesseract reads screen-like text, for open questions 1 to 5
of doc/proposal/reading-pixels-and-describing-them.md.

Everything is synthesized from fixed inputs, so a rerun reproduces the
verdicts.  Numbers print beside each verdict as context and are free to move.

    python ocr_reading.py --tesseract EXE --ffmpeg EXE --tessdata DIR
                          --fonts DIR --work DIR [--jobs N]
"""
import argparse
import os
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageStat

VERSION = "1.3"

# Generic lines of the kinds a captured desktop shows.  Nothing here names
# anyone.
LINES = [
    "Invoice 51936 total $2,417.08 due 2026-11-15",
    "Set LANE_CODE=NW-5B for parcel 08316094 and rerun",
    "The quarterly summary lists 14 exceptions in three regions.",
    "select order_id, ship_dt from orders where wave = 07;",
    "Figure 3: Monthly volume (parcels) by region",
    "Section 4.2.1  Scope, assumptions and exclusions",
    "Word count: 4758 words   Page 3 of 12",
    "https://example.org/docs/v2/index.html#install",
    "Q3 variance -2.4% against plan (n=316, p<0.05)",
    "Status: OPEN   Owner: analyst   Priority: P2",
    "tmp_7Hk2Q9  lIl1  O0o  5S  8B  rn m  cl d",
    "Approve  |  Reject  |  Defer  |  Escalate to review",
]
FONTS = [("segoeui.ttf", "segoe"), ("calibri.ttf", "calibri"),
         ("consola.ttf", "consolas"), ("arial.ttf", "arial")]
SIZES = [11, 13, 15]
THEMES = {"light": ((255, 255, 255), (32, 32, 32)),
          "dark": ((30, 30, 30), (212, 212, 212))}
MODELS = [("fast", 1), ("best", 1), ("standard", 1), ("standard", 0)]
SCALES = [1, 2, 3, 4, "auto"]
TARGET_CAP = 32
VIDEO_FRAMES = 30
SAMPLED = [1, 4, 7, 10, 13, 16, 19, 22, 25]     # 1-based frame numbers
MIDDLE = 13
VOTE5 = [4, 10, 13, 16, 22]

args = None


# ---------------------------------------------------------------- helpers

def model_name(model):
    name, oem = model
    return name if oem == 1 else name + "-legacy"


def lev(a, b):
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1,
                               previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def norm(text):
    return " ".join(text.split())


def cer(truth, got):
    truth, got = norm(truth), norm(got)
    return lev(truth, got) / max(1, len(truth))


def ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    result = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            result[order[k]] = (i + j) / 2.0
        i = j + 1
    return result


def spearman(x, y):
    rx, ry = ranks(x), ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else 0.0


def mean(values):
    return sum(values) / len(values) if values else 0.0


# ---------------------------------------------------------------- material

def render(font_file, size, theme):
    bg, fg = THEMES[theme]
    font = ImageFont.truetype(os.path.join(args.fonts, font_file), size)
    step = int(size * 1.7)
    image = Image.new("RGB", (1100, step * len(LINES) + 2 * step), bg)
    draw = ImageDraw.Draw(image)
    for n, line in enumerate(LINES):
        draw.text((24, step + n * step), line, font=font, fill=fg)
    if image.height % 2:
        image = image.crop((0, 0, image.width, image.height + 1))
    return image


def video_frames(still, folder):
    """Encode a still as noisy, compressed video and cut every frame."""
    os.makedirs(folder, exist_ok=True)
    last = os.path.join(folder, "%03d.png" % VIDEO_FRAMES)
    if os.path.exists(last):
        return
    clip = os.path.join(folder, "clip.mp4")
    subprocess.run([args.ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                    "-loop", "1", "-framerate", "30", "-i", still,
                    "-frames:v", str(VIDEO_FRAMES), "-threads", "1",
                    "-vf", "noise=alls=10:allf=t,format=yuv420p",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "30",
                    clip], check=True)
    subprocess.run([args.ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                    "-i", clip, "-threads", "1",
                    os.path.join(folder, "%03d.png")], check=True)


def is_dark(image):
    return ImageStat.Stat(image.convert("L")).mean[0] < 110


# ---------------------------------------------------------------- reading

def tesseract(image, model, psm="6"):
    """Words as dicts: text, conf, box (left, top, right, bottom), line key."""
    name, oem = model
    import tempfile
    with tempfile.TemporaryDirectory(prefix="ocr-reading-") as scratch:
        path = os.path.join(scratch, "in.png")
        image.save(path)
        env = dict(os.environ, OMP_THREAD_LIMIT="1")
        result = subprocess.run(
            [args.tesseract, path, "stdout", "--psm", psm, "--oem", str(oem),
             "--tessdata-dir", os.path.join(args.tessdata, name), "-l", "eng",
             "-c", "tessedit_create_tsv=1"], capture_output=True, env=env)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.decode("utf-8", "replace")[:300])
    words = []
    for row in result.stdout.decode("utf-8", "replace").splitlines()[1:]:
        cells = row.split("\t")
        if len(cells) < 12 or cells[0] != "5" or not cells[11].strip():
            continue
        left, top, width, height = (int(c) for c in cells[6:10])
        words.append({"text": cells[11], "conf": float(cells[10]),
                      "box": (left, top, left + width, top + height),
                      "line": tuple(cells[2:5])})
    return words


def lines_of(words):
    grouped = {}
    for word in words:
        grouped.setdefault(word["line"], []).append(word)
    result = []
    for key in sorted(grouped, key=lambda k: min(w["box"][1] for w in grouped[k])):
        members = sorted(grouped[key], key=lambda w: w["box"][0])
        text = " ".join(w["text"] for w in members)
        weight = sum(len(w["text"]) for w in members) or 1
        conf = sum(w["conf"] * len(w["text"]) for w in members) / weight
        result.append((text, conf))
    return result


def prepare(image, scale):
    grey = image.convert("L")
    if is_dark(image):
        grey = ImageOps.invert(grey)
    if scale == 1:
        return grey
    return grey.resize((int(grey.width * scale), int(grey.height * scale)),
                       Image.LANCZOS)


def read(image, model, scale):
    if scale == "auto":
        probe = tesseract(prepare(image, 2), model)
        heights = sorted(w["box"][3] - w["box"][1] for w in probe
                         if w["conf"] > 50 and len(w["text"]) > 2)
        cap = heights[len(heights) // 2] / 2.0 if heights else 0
        scale = min(6.0, max(1.0, TARGET_CAP / cap)) if cap else 2
        scale = round(scale, 2)
    return lines_of(tesseract(prepare(image, scale), model)), scale


def text_of(lines):
    return "\n".join(t for t, _ in lines)


def medoid(strings):
    return min(strings, key=lambda s: sum(lev(s, o) for o in strings))


def vote(readings):
    """Line-wise agreement over several readings of the same screen."""
    counts = {}
    for lines in readings:
        counts[len(lines)] = counts.get(len(lines), 0) + 1
    n = max(counts, key=lambda k: (counts[k], k))
    usable = [lines for lines in readings if len(lines) == n]
    return [(medoid([lines[i][0] for lines in usable]), 0.0) for i in range(n)]


def sharpness(path):
    grey = Image.open(path).convert("L")
    return ImageStat.Stat(grey.filter(ImageFilter.FIND_EDGES)).var[0]


# ---------------------------------------------------------------- questions

def material():
    items = []
    for font_file, font in FONTS:
        for size in SIZES:
            for theme in THEMES:
                key = "%s-%d-%s" % (font, size, theme)
                still = os.path.join(args.work, "still", key + ".png")
                os.makedirs(os.path.dirname(still), exist_ok=True)
                if not os.path.exists(still):
                    render(font_file, size, theme).save(still)
                items.append((key, still, os.path.join(args.work, "video", key)))
    with ThreadPoolExecutor(args.jobs) as pool:
        list(pool.map(lambda item: video_frames(item[1], item[2]), items))
    return items


def frame(item, number):
    return os.path.join(item[2], "%03d.png" % number)


def q1_q2(items, pool, truth):
    jobs = []
    for item in items:
        for kind, path in (("clean", item[1]), ("video", frame(item, MIDDLE))):
            for model in MODELS:
                for scale in SCALES:
                    jobs.append((item[0], kind, model, scale, path))

    def run(job):
        key, kind, model, scale, path = job
        lines, used = read(Image.open(path).convert("RGB"), model, scale)
        return job, lines, used
    results = list(pool.map(run, jobs))
    if not any(lines for _, lines, _ in results):
        raise SystemExit("ocr-reading: tesseract returned no words at all; "
                         "the reader is broken, not the material")
    table = {}
    lines_by = {}
    for (key, kind, model, scale, _), lines, used in results:
        table.setdefault((model_name(model), scale, kind), []).append(
            cer(truth, text_of(lines)))
        lines_by[(key, kind, model_name(model), scale)] = lines
    print("\n== Q1 model set, Q2 scale: mean CER (percent), clean / video")
    for model in MODELS:
        m = model_name(model)
        print("  %-16s " % m + "  ".join(
            "%s %5.2f/%5.2f" % (s, 100 * mean(table[(m, s, "clean")]),
                                100 * mean(table[(m, s, "video")]))
            for s in SCALES))
    both = lambda m, s: (mean(table[(m, s, "clean")]) +
                         mean(table[(m, s, "video")])) / 2
    best_model = {}
    for model in MODELS:
        m = model_name(model)
        best_model[m] = min(both(m, s) for s in SCALES)
    ranking = sorted(best_model, key=best_model.get)
    lead = best_model[ranking[0]]
    tied = sorted(m for m in ranking if best_model[m] - lead < 0.005)
    print("verdict q1_model=%s" % (tied[0] if len(tied) == 1 else "tie:" + ",".join(tied)))
    print("  context: best-scale CER by model " + ", ".join(
        "%s %.2f%%" % (m, 100 * best_model[m]) for m in ranking))
    print("verdict q1_fast_vs_best=%s" % (
        "best" if best_model["fast"] - best_model["best"] >= 0.005 else
        "fast" if best_model["best"] - best_model["fast"] >= 0.005 else "tie"))
    for m in ("fast", "best"):
        fixed = min((both(m, s), s) for s in SCALES if s != "auto")
        auto = both(m, "auto")
        print("verdict q2_scale_%s=%s" % (m, "auto" if fixed[0] - auto >= 0.005
              else ("fixed" if auto - fixed[0] >= 0.005 else "tie")))
        print("  context: %s best fixed scale %s at %.2f%%, auto %.2f%%, "
              "present default 2 at %.2f%%" % (m, fixed[1], 100 * fixed[0],
                                                100 * auto, 100 * both(m, 2)))
    return lines_by


def q3(lines_by):
    xs, ys = [], []
    for (key, kind, model, scale), lines in lines_by.items():
        if scale != 2:
            continue
        for text, conf in lines:
            error = min(cer(t, text) for t in LINES)
            xs.append(100 - conf)
            ys.append(error)
    rho = spearman(xs, ys)
    bad = [x for x, y in zip(xs, ys) if y > 0.10]
    good = [x for x, y in zip(xs, ys) if y <= 0.02]
    print("\n== Q3 does word confidence track error (lines at scale 2)")
    print("verdict q3_confidence=%s" % ("tracks" if rho >= 0.5 else
                                      "weak" if rho >= 0.2 else "none"))
    print("  context: spearman %.2f over %d lines; mean (100-conf) %.1f on "
          "lines over 10%% CER (%d), %.1f on lines at or under 2%% (%d)"
          % (rho, len(xs), mean(bad), len(bad), mean(good), len(good)))
    for floor in (70, 80, 90):
        caught = sum(1 for x, y in zip(xs, ys) if y > 0.10 and 100 - x < floor)
        false = sum(1 for x, y in zip(xs, ys) if y <= 0.02 and 100 - x < floor)
        print("  context: floor %d catches %d of %d bad lines, flags %d of %d good"
              % (floor, caught, len(bad), false, len(good)))


def q5(items, pool, truth):
    jobs = [(item, model, n) for item in items for model in MODELS[:2]
            for n in SAMPLED]

    def run(job):
        item, model, n = job
        lines, _ = read(Image.open(frame(item, n)).convert("RGB"), model, 2)
        return job, lines
    readings = {}
    for (item, model, n), lines in pool.map(run, jobs):
        readings[(item[0], model_name(model), n)] = lines
    sharp = {item[0]: max(SAMPLED, key=lambda n: sharpness(frame(item, n)))
             for item in items}
    print("\n== Q5 which frame: mean CER (percent) on compressed video")
    for model in MODELS[:2]:
        m = model_name(model)
        score = {"middle": [], "sharpest": [], "vote5": [], "vote9": []}
        for item in items:
            k = item[0]
            score["middle"].append(cer(truth, text_of(readings[(k, m, MIDDLE)])))
            score["sharpest"].append(cer(truth, text_of(readings[(k, m, sharp[k])])))
            score["vote5"].append(cer(truth, text_of(vote(
                [readings[(k, m, n)] for n in VOTE5]))))
            score["vote9"].append(cer(truth, text_of(vote(
                [readings[(k, m, n)] for n in SAMPLED]))))
        means = {s: mean(v) for s, v in score.items()}
        order = sorted(means, key=means.get)
        lead = order[0]
        tied = [s for s in order if means[s] - means[lead] < 0.002]
        print("verdict q5_frame_%s=%s" % (m, lead if len(tied) == 1 else "tie:" + ",".join(sorted(tied))))
        print("  context: " + ", ".join("%s %.2f%%" % (s, 100 * means[s]) for s in order))


def main():
    global args
    parser = argparse.ArgumentParser()
    for name in ("tesseract", "ffmpeg", "tessdata", "fonts", "work"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--only", default="q1,q3,q5")
    args = parser.parse_args()
    truth = "\n".join(LINES)
    items = material()
    print("material  %d stills, %d video frames each" % (len(items), VIDEO_FRAMES))
    with ThreadPoolExecutor(args.jobs) as pool:
        only = args.only.split(",")
        if "q1" in only:
            lines_by = q1_q2(items, pool, truth)
            q3(lines_by)
        if "q5" in only:
            q5(items, pool, truth)


if __name__ == "__main__":
    main()
