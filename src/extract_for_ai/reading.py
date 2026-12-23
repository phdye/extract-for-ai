"""Reading text off a picture of a screen or a page.

The one layer shared by the tools that meet pixels: crop, invert, enlarge,
hand to Tesseract, and say how well it went.  Kept apart from the tools so
that `screencast-extract` and `pdf-extract` use this rather than copies of
it.

Two halves.  The first takes values and returns values -- Tesseract's TSV as
text, a grey image as bytes -- and `test/test_reading.py` holds it to its
contract directly.  The second runs the program, and is certified through
the tools that call it.

Tesseract is a converter in the family's sense -- an external program found
on PATH or named by an option, diagnosed with exit 3 when it is absent --
and it is run through `common.run_command`, like LibreOffice, rather than
through a Python binding that would hide which binary answered.

The choices below were measured, and the measurements are in
`doc/design/measurement/`: 2x enlargement, the model set the host already
has, and ink coverage rather than area coverage (`ocr-reading.md`); the
operator's vocabulary as user words (`ocr-vocabulary.md`); and, for the
labels a page pass skips, a second read with the long straight lines
erased (`label-pass.md`).
"""

import collections
import hashlib
import os
import re
import shutil
import tempfile

from . import common

# Regions of a captured desktop, as fractions of the frame: (left, top,
# right, bottom).  Fractions rather than pixels, so a capture at another
# size reads the same parts of the window.  Measured on a 1318 by 822
# capture of Office on Windows 11.
TITLE = (0.0, 0.0, 1.0, 0.06)
STATUS = (0.0, 0.88, 1.0, 1.0)
CONTENT = {
    "powerpoint": (0.196, 0.156, 0.995, 0.895),   # the slide, not the rail
    "word": (0.0, 0.238, 1.0, 0.910),             # below the ribbon
    "excel": (0.0, 0.156, 1.0, 0.939),
}
# Below the title bar, above the taskbar: where an editor or a terminal
# puts its text, and it reaches the window edges.
DARK_CONTENT = (0.0, 0.049, 1.0, 0.900)

# Tesseract is trained on dark text on a light page.  A frame whose mean
# luminance is below this is read inverted; read as captured, an editor's
# dark theme returns very little.
DARK = 110

# Body text in a 1318 by 822 capture stands about 14 pixels tall, and
# Tesseract wants roughly twice that.  3x and 4x read no better, and
# scaling each region to a measured capital height tied with 2x at the
# cost of a second read.
SCALE = 2
# The status bar's type is smaller, and its text is scattered along one
# line.  Read at twice its size as a block of text, a word count of 4758
# came back as "475swords" and one slide number in three was lost; read at
# four times as sparse text, every count and slide number in nine sampled
# frames of the recording measured came back right.
STRIP_SCALE = 4
STRIP_PSM = "11"
# Sparse text, for the label pass.  A box-and-arrow diagram read whole, in
# either page mode, gave up its title and none of its labels; read with
# its lines erased it gave up all of them, at either mode.
SPARSE_PSM = "11"

HASH_SIZE = (33, 32)

PSM = "6"

READ_TIMEOUT = 120

LANGUAGE = "eng"

# A word below this confidence does not count towards coverage: it is as
# likely to be a misreading of a shape as a reading of a word.
WORD_FLOOR = 60.0
# A grey level this far from the region's background is ink.
INK_DELTA = 60
# A region is read when at least this share of its ink falls inside
# confidently read words.  Every text slide measured scored 0.999 or more
# and every other slide 0.13 or less; this sits in that gap.
COVERAGE_READ = 0.5
# A region whose words average below this is a `recognition` row.  At line
# level it caught most bad lines while flagging few good ones; the region
# floor was not measured, which is why it is an option.
RECOGNITION_FLOOR = 80.0

# The label pass erases a run of ink at least this many pixels long,
# horizontal or vertical, before reading: what a box, an arrow or a rule
# is and a word is not.  Measured on a slide and on a scanned page,
# where a grid of tiles found one label in five and this found every one
# (`doc/design/measurement/label-pass.md`).
LINE_SPAN = 40
# A grey level below this is ink to the eraser.
LINE_INK = 100

# `List of available languages in "C:\...\tessdata/" (2):`
LANGUAGE_LIST = re.compile(r'"([^"]+)"')


# --------------------------------------------------------------------------
# The pure half
# --------------------------------------------------------------------------

def parse_tsv(text, scale=1, origin=(0, 0)):
    """Words from Tesseract's TSV, with boxes in source pixels.

    `scale` is the enlargement applied before reading and `origin` the
    top-left corner of the region inside the image it was cropped from, so
    a box points at pixels a later reader has rather than at the enlarged
    crop Tesseract saw.  A row that is not a word, or a word with no text,
    is dropped; nothing in the text can make this raise.
    """
    words = []
    left0, top0 = origin
    for line in (text or "").splitlines():
        cells = line.split("\t")
        if len(cells) < 12 or cells[0] != "5":
            continue
        word = cells[11].strip()
        if not word:
            continue
        try:
            left, top, width, height = (int(c) for c in cells[6:10])
            confidence = float(cells[10])
        except ValueError:
            continue
        if confidence < 0 or width < 0 or height < 0 \
                or confidence != confidence:
            continue
        box = (left0 + int(round(left / float(scale))),
               top0 + int(round(top / float(scale))),
               left0 + int(round((left + width) / float(scale))),
               top0 + int(round((top + height) / float(scale))))
        words.append({"text": word, "confidence": round(confidence, 2),
                      "box": box, "line": tuple(cells[2:5])})
    return words


def union(boxes):
    boxes = list(boxes)
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


def mean_confidence(words):
    """Confidence weighted by length, or None where nothing was read: a
    one-letter misreading should not weigh as much as a sentence."""
    weight = sum(len(w["text"]) for w in words)
    if not weight:
        return None
    return round(sum(w["confidence"] * len(w["text"]) for w in words)
                 / float(weight), 2)


def lines_of(words):
    """Words grouped by Tesseract's line, in the order Tesseract read them.

    Its order is a reading order -- column by column, block by block -- and
    sorting by position would interleave two columns line by line.
    """
    grouped = collections.OrderedDict()
    for word in words:
        grouped.setdefault(word["line"], []).append(word)
    return [{"text": " ".join(w["text"] for w in members),
             "box": union(w["box"] for w in members),
             "confidence": mean_confidence(members),
             "block": key[:2]}
            for key, members in grouped.items()]


def ink_coverage(pixels, width, height, boxes):
    """The share of a grey region's ink that falls inside `boxes`.

    Ink is any pixel far from the region's background, and the background
    is whatever grey most of the region is, so a dark theme is light ink on
    dark ground rather than a page of ink.  None where the region has no
    ink at all: there was nothing to read, which is not the same as having
    read it.
    """
    if width <= 0 or height <= 0 or len(pixels) < width * height:
        raise ValueError("%d bytes do not hold a %d by %d region"
                         % (len(pixels), width, height))
    pixels = bytes(pixels[:width * height])
    histogram = [pixels.count(bytes((v,))) for v in range(256)]
    ground = histogram.index(max(histogram))
    table = bytes(1 if abs(v - ground) > INK_DELTA else 0
                  for v in range(256))
    inked = pixels.translate(table)
    total = inked.count(1)
    if not total:
        return None
    # Per row, the union of the boxes' spans, so that overlapping words
    # count their ink once.
    spans = collections.defaultdict(list)
    for left, top, right, bottom in boxes:
        left, top = max(0, int(left)), max(0, int(top))
        right, bottom = min(width, int(right)), min(height, int(bottom))
        if right <= left or bottom <= top:
            continue
        for y in range(top, bottom):
            spans[y].append((left, right))
    covered = 0
    for y, row in spans.items():
        start = y * width
        row.sort()
        end = -1
        for left, right in row:
            left = max(left, end)
            if right > left:
                covered += inked[start + left:start + right].count(1)
                end = right
    return round(covered / float(total), 4)


NOT_WORD = re.compile(r"[\W_]+", re.UNICODE)


def _norm(text):
    return NOT_WORD.sub("", text).lower()


def _touch(a, b):
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def merge_labels(page_words, label_words):
    """The words the label pass found that the page pass did not.

    A word is the same word when its text matches, ignoring case and
    punctuation, and its box touches the other's: the same label read
    twice is one label, and the same word printed in two places is two.
    """
    kept = []
    for word in label_words:
        key = _norm(word["text"])
        if any(_norm(p["text"]) == key and _touch(p["box"], word["box"])
               for p in page_words):
            continue
        if any(_norm(k["text"]) == key and _touch(k["box"], word["box"])
               for k in kept):
            continue
        kept.append(word)
    return kept


def lexicon_of(terms):
    """The words in the operator's terms, once each, in the order first
    seen: what Tesseract's user-words file takes.  A term is a line of the
    vocabulary file and may be a phrase; Tesseract's list is of words, so
    a phrase contributes each of its words.  Blank and comment lines
    contribute nothing.
    """
    seen, words = set(), []
    for term in terms:
        if not term or term.lstrip().startswith("#"):
            continue
        for word in term.split():
            if word not in seen:
                seen.add(word)
                words.append(word)
    return words


# --------------------------------------------------------------------------
# The program half
# --------------------------------------------------------------------------

def open_image(path):
    from PIL import Image
    with Image.open(path) as image:
        return image.convert("RGB")


def dhash(image):
    """A 1024-bit difference hash, as an integer.

    Each bit says whether a pixel of a 33 by 32 grey reduction is brighter
    than its left neighbour.  Distances between two hashes are comparable
    across recordings because the bit count is fixed.
    """
    from PIL import Image
    small = image.convert("L").resize(HASH_SIZE, Image.LANCZOS)
    width, height = HASH_SIZE
    pixels = list(small.getdata())
    value = 0
    for row in range(height):
        base = row * width
        for column in range(1, width):
            value = (value << 1) | (pixels[base + column]
                                    > pixels[base + column - 1])
    return value


def luminance(image):
    """Mean grey level, 0 to 255."""
    grey = image.convert("L")
    histogram = grey.histogram()
    total = sum(histogram)
    return sum(i * n for i, n in enumerate(histogram)) / float(total or 1)


def is_dark(image):
    return luminance(image) < DARK


def box_of(image, fractions):
    width, height = image.size
    left, top, right, bottom = fractions
    return (int(left * width), int(top * height),
            max(int(right * width), int(left * width) + 1),
            max(int(bottom * height), int(top * height) + 1))


def region(image, fractions):
    return image.crop(box_of(image, fractions))


def prepare(image, invert=False, scale=SCALE, erase=False):
    """The image as Tesseract is given it: grey, dark on light, enlarged;
    with `erase`, its long straight lines painted out first."""
    from PIL import Image, ImageOps
    grey = image.convert("L")
    if invert:
        grey = ImageOps.invert(grey)
    if erase:
        grey = erase_lines(grey)
    if scale == 1:
        return grey
    return grey.resize((grey.width * scale, grey.height * scale),
                       Image.LANCZOS)


def erase_lines(grey, span=LINE_SPAN, dark=LINE_INK):
    """`grey`, dark ink on a light ground, with every run of ink at least
    `span` pixels long, horizontal or vertical, painted to white.

    Shrinking the ink mask along one axis by `span` with a box filter turns
    a run that fills the span into a pixel still near full, and a word --
    strokes with gaps between them -- into one washed out; the pixels that
    stay full, widened by two pixels each way, are the lines.  What is
    left is the labels a page reader skips when a box or an arrow decides
    what it thinks the layout is.
    """
    from PIL import Image, ImageChops, ImageFilter
    width, height = grey.size
    ink = grey.point(lambda v: 255 if v < dark else 0)
    masks = []
    for shape in ((max(1, width // span), height),
                  (width, max(1, height // span))):
        small = ink.resize(shape, Image.BOX)
        keep = small.point(lambda v: 255 if v > 200 else 0)
        masks.append(keep.resize((width, height), Image.NEAREST)
                     .filter(ImageFilter.MaxFilter(5)))
    return ImageChops.lighter(grey, ImageChops.lighter(*masks))


def find_tesseract(named=None):
    """The Tesseract binary, or SourceError with exit 3 naming what was
    looked for.  `named` is the --tesseract option, which wins over PATH."""
    candidate = named or "tesseract"
    found = candidate if os.path.isfile(candidate) else shutil.which(candidate)
    if not found:
        raise common.SourceError(
            "Tesseract is needed and was not found (looked for %r%s); "
            "install it or name it with --tesseract"
            % (candidate, "" if named else " on PATH"), common.EXIT_CONVERT)
    return found


def tesseract_version(binary):
    result = common.run_command([binary, "--version"], READ_TIMEOUT,
                                "tesseract --version", soft=True)
    if result is None:
        return None
    text = (result.stdout or result.stderr or "").strip().splitlines()
    return text[0].split()[-1] if text else None


def _digest(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


class Reader(object):
    """Tesseract, with the model set and language settled once.

    The model set is whatever the host's Tesseract has unless `tessdata`
    names a directory: the three LSTM sets read this family's material
    equally well, so none is required, and the one used is recorded by the
    digest of its traineddata so that a reading can be traced to it.
    """

    def __init__(self, binary, tessdata=None, language=None,
                 timeout=READ_TIMEOUT, vocabulary=None):
        """`vocabulary` is (terms, record): the operator's terms, and the
        record the tree carries for them -- a count and a digest, never the
        terms.  The words in them are handed to Tesseract as user words:
        measured to move the error on identifier lines by a point and a
        half with every LSTM set, at no cost elsewhere
        (`doc/design/measurement/ocr-vocabulary.md`).
        """
        self.binary = binary
        self.language = language or LANGUAGE
        self.timeout = timeout
        self.tessdata = tessdata
        self.version = tesseract_version(binary)
        self.models = self._models()
        terms, record = vocabulary or (None, None)
        self.lexicon = lexicon_of(terms or [])
        self.vocabulary = record if self.lexicon else None

    def _models(self):
        directory = self.tessdata
        if directory:
            directory = common.native_path(directory)
            if not os.path.isdir(directory):
                raise common.SourceError(
                    "--tessdata %s is not a directory" % self.tessdata,
                    common.EXIT_USAGE)
        else:
            result = common.run_command(
                [self.binary, "--list-langs"], self.timeout,
                "tesseract --list-langs", soft=True)
            found = LANGUAGE_LIST.search(
                (result.stdout + result.stderr) if result else "")
            directory = found.group(1) if found else None
        languages = self.language.split("+")
        record = {"directory": None, "language": self.language,
                  "traineddata": {}}
        for language in languages:
            path = os.path.join(directory, language + ".traineddata") \
                if directory else None
            if not path or not os.path.isfile(path):
                raise common.SourceError(
                    "Tesseract has no %r model%s; install it, or name a "
                    "directory holding %s.traineddata with --tessdata"
                    % (language, " in %s" % directory if directory else "",
                       language), common.EXIT_CONVERT)
            record["traineddata"][language] = _digest(path)
        # The directory is where this host keeps them, which a reader of
        # the tree cannot use; the digests are what identify the models.
        return record

    def provenance(self, scale=SCALE, psm=PSM, treatment=None):
        made = {"engine": "tesseract %s" % (self.version or "unknown"),
                "models": dict(self.models["traineddata"]),
                "language": self.language, "scale": scale, "psm": psm}
        if treatment is not None:
            made["treatment"] = treatment
        if self.vocabulary:
            made["vocabulary"] = dict(self.vocabulary)
        return made

    def _command(self, path, psm, lexicon=None):
        command = [self.binary, path, "stdout", "--psm", psm,
                   "-l", self.language, "-c", "tessedit_create_tsv=1"]
        if self.tessdata:
            command[2:2] = ["--tessdata-dir",
                            common.native_path(self.tessdata)]
        if lexicon:
            command += ["--user-words", lexicon]
        return command

    def words(self, image, invert=False, scale=SCALE, psm=PSM,
              origin=(0, 0), erase=False):
        """Every word Tesseract finds in `image`, boxed in the pixels of
        the image `origin` is measured in.  With `erase`, the image's long
        straight lines are painted out before it is read."""
        with tempfile.TemporaryDirectory(prefix="extract-read-") as scratch:
            path = os.path.join(scratch, "region.png")
            prepare(image, invert, scale, erase).save(path)
            lexicon = None
            if self.lexicon:
                lexicon = os.path.join(scratch, "words.txt")
                with open(lexicon, "w", encoding="utf-8") as handle:
                    handle.write("\n".join(self.lexicon) + "\n")
            result = common.run_command(self._command(path, psm, lexicon),
                                        self.timeout,
                                        "reading pixels with Tesseract")
        if result.returncode != 0:
            raise common.SourceError(
                "Tesseract failed: %s" % (result.stderr or "").strip()[:300],
                common.EXIT_CONVERT)
        return parse_tsv(result.stdout, scale, origin)

    def read(self, image, invert=None, scale=SCALE, psm=PSM, origin=(0, 0),
             treatment="whole frame", label_pass=False):
        """A Reading of `image`: its lines, confidence and coverage.

        With `label_pass`, a region whose words cover too little of its
        ink is read again as sparse text with its long straight lines
        erased, and the words that read found and the first did not are
        the Reading's labels.
        """
        if invert is None:
            invert = is_dark(image)
        words = self.words(image, invert, scale, psm, origin)
        grey = prepare(image, invert, 1)
        confident = [(b[0] - origin[0], b[1] - origin[1],
                      b[2] - origin[0], b[3] - origin[1])
                     for b in (w["box"] for w in words
                               if w["confidence"] >= WORD_FLOOR)]
        coverage = ink_coverage(grey.tobytes(), grey.width, grey.height,
                                confident)
        labels = []
        if label_pass and coverage is not None and coverage < COVERAGE_READ:
            found = self.words(image, invert, scale, SPARSE_PSM, origin,
                               erase=True)
            labels = merge_labels(words, found)
        return Reading(words, coverage, labels,
                       self.provenance(scale, psm, treatment), origin,
                       image.size)

    def read_state(self, image, application):
        """The Reading for one screen state, with the treatment its
        application needs.

        A dark frame is read inverted, below the title bar.  A light Office
        window is read with its ribbon, rail and status bar cropped away,
        which is the difference between a slide whose text is recoverable
        and one shuffled through toolbars.  Everything else is read whole.
        """
        if is_dark(image):
            box, treatment, invert = box_of(image, DARK_CONTENT), \
                "inverted", True
        elif application in CONTENT:
            box, treatment, invert = box_of(image, CONTENT[application]), \
                "cropped", False
        else:
            box, treatment, invert = (0, 0) + image.size, "whole frame", \
                False
        return self.read(image.crop(box), invert=invert,
                         origin=box[:2], treatment=treatment,
                         label_pass=True)

    def read_strips(self, image):
        """(title text, status text), each read from its own strip."""
        # Each strip is inverted or not by its own pixels: a light document
        # under a coloured title bar is common.
        title = region(image, TITLE)
        status = region(image, STATUS)
        return (text_of(self.words(title, is_dark(title), STRIP_SCALE)),
                text_of(self.words(status, is_dark(status), STRIP_SCALE,
                                   STRIP_PSM)))


def text_of(words):
    """The words as text: a line to a row, and a blank row where Tesseract
    starts a new paragraph, as its plain-text output has it."""
    rows, previous = [], None
    for line in lines_of(words):
        if previous is not None and line["block"] != previous:
            rows.append("")
        rows.append(line["text"])
        previous = line["block"]
    return "\n".join(rows).strip()


class Reading(object):
    """What one read of one region produced."""

    def __init__(self, words, coverage, labels, provenance, origin, size):
        self.words = words
        self.lines = lines_of(words)
        self.text = text_of(words)
        self.confidence = mean_confidence(words)
        self.coverage = coverage
        self.labels = labels
        self.provenance = provenance
        self.origin = origin
        self.size = size

    def redact(self, replace):
        """Pass the text and every label through `replace`, which takes a
        string and returns (string, matches) without changing its line
        count, and rebuild the lines from the result.  Returns the matches
        in the text and in the labels, apart.

        The text is replaced whole, as `text_of` joins it, so a match that
        crosses lines is found here exactly as it is found in the unit's
        text, and no piece of it survives in the evidence.
        """
        rows, owners, previous = [], [], None
        for index, line in enumerate(self.lines):
            if previous is not None and line["block"] != previous:
                rows.append("")
                owners.append(None)
            rows.append(line["text"])
            owners.append(index)
            previous = line["block"]
        replaced, in_text = replace("\n".join(rows))
        for owner, value in zip(owners, replaced.split("\n")):
            if owner is not None:
                self.lines[owner]["text"] = value
        self.text = replaced.strip()
        in_labels = 0
        for word in self.labels:
            word["text"], count = replace(word["text"])
            in_labels += count
        return in_text, in_labels

    @property
    def read(self):
        """Whether the region's content is in the text: some ink, and most
        of it inside confidently read words."""
        return self.coverage is not None and self.coverage >= COVERAGE_READ

    def summary(self, path=None):
        """The block a unit's manifest entry carries."""
        block = dict(self.provenance)
        block.update({"confidence": self.confidence,
                      "coverage": self.coverage,
                      "read": self.read,
                      "lines": len(self.lines),
                      "labels": len(self.labels)})
        if path:
            block["evidence"] = path
        return block

    def evidence(self):
        """The file under `ocr/`: every line and label with its box."""
        left, top = self.origin
        width, height = self.size
        return {"region": [left, top, left + width, top + height],
                "provenance": self.provenance,
                "confidence": self.confidence,
                "coverage": self.coverage,
                "lines": [{"text": l["text"], "box": list(l["box"]),
                           "confidence": l["confidence"]}
                          for l in self.lines],
                "labels": [{"text": w["text"], "box": list(w["box"]),
                            "confidence": w["confidence"]}
                           for w in self.labels]}
