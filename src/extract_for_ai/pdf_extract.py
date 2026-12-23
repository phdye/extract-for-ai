#!/usr/bin/env python3
"""Render a PDF into a file tree an AI agent can read.

Usage:
  pdf-extract [options] <document>...
  pdf-extract -h | --help
  pdf-extract -V | --version

Arguments:
  <document>                A .pdf file.

Options:
  -o, --output DIR          Parent directory for the per-document output
                            trees.  [default: the directory holding
                            <document>]
  -f, --force               Replace an existing output tree not written by
                            this tool.
      --no-force            Refuse to touch such a tree.  [default]
  -n, --dry-run             Report what would be written; write nothing.
      --no-dry-run          Write.  [default]
  -r, --redact              Omit person-naming document metadata (author)
                            from manifest.json.  [default]
      --no-redact           Keep it.  The name stays recoverable from the
                            source document either way.
      --source              Keep a copy of the PDF as source.pdf.
      --no-source           Do not; the original is usually beside the
                            tree.  [default]
      --max-pages N         Stop after N pages.  The loss is recorded as
                            a gap.  0 means no ceiling.  [default: 10000]
      --images              Write embedded images to asset/.  [default]
      --no-images           Skip them; text only.
      --render              Render each page that draws vector content --
                            lines, boxes, curves -- to asset/, and write each
                            drawing on it as PNG and as SVG.  [default]
      --no-render           Do not; such drawings are then not in the tree.
      --render-dpi N        Resolution of those renderings, 1 to 600.
                            [default: 150]
      --ocr                 Read pages with no text layer by rendering them
                            and running Tesseract.  The text is marked as
                            OCR wherever it appears.
      --no-ocr              Do not.  [default]
      --tesseract PATH      Tesseract, if not on PATH.  Needed only with
                            --ocr.
      --tessdata DIR        Tesseract's model directory.  [default: the one
                            that Tesseract was installed with]
      --ocr-language NAME   Tesseract language, or several joined with +.
                            [default: eng]
      --ocr-floor N         Record a page whose OCR words average below this
                            confidence, 0 to 100, as a gap.  [default: 80]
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
  `-q --json` still writes the whole report, because the report is a result
  and volume governs diagnostics only; `-v` without `--json` still writes
  prose.  Results go to stdout and diagnostics to stderr, at every level.

  `--output` diverges from the option standard on purpose, and the exception
  is deliberate rather than an oversight: it names the parent directory the
  output trees are created in, not a destination to write.  One run takes
  many <document> arguments and each gets its own tree, named for the document, so an
  option naming a single destination could not express the ordinary case.

Environment:
  Every option above has a PDF_EXTRACT_<OPTION> counterpart, uppercased with
  dashes as underscores (PDF_EXTRACT_OUTPUT, PDF_EXTRACT_IMAGES, ...).
  Precedence: command line, environment, configuration file, built-in default.
  PDF_EXTRACT_CONFIG and PDF_EXTRACT_CONFIG_STOP are --config and
  --config-stop.

Configuration files:
  Read least specific first; each overrides only the keys it sets.

    /etc/pdf-extract.conf
    <dir>/pdf-extract/config.toml
    <dir>/pdf-extract/conf.d/*.toml
        for each <dir> in $XDG_CONFIG_DIRS, the first entry last
        [default: /etc/xdg]
    ~/.pdf-extract.toml
    $XDG_CONFIG_HOME/pdf-extract/config.toml
    $XDG_CONFIG_HOME/pdf-extract/conf.d/*.toml
        [default: ~/.config]
    .pdf-extract.toml in the working directory and each parent the
        walk reaches, the nearest last

  Each file is TOML, keyed by the option names with underscores:

    max_pages = "500"
    images = false

  A flag takes true or false, a path a string, and every other option a string
  or an integer.  A relative path is taken from the directory of the file that
  sets it.  An unknown key, or a value of the wrong type, is exit 2 naming the
  file.  ~ is $HOME when it is set.

  --config FILE, or PDF_EXTRACT_CONFIG, replaces the whole stack rather than
  adding to it: the named file is the entire configuration, unlike git's -c.
  Either is named on stderr whenever it takes effect.

  --config-stop MODE, or PDF_EXTRACT_CONFIG_STOP, bounds the walk for project
  files: a comma-separated set, stopping at the first reached.  ownership
  stops below a directory someone else could write; mount below a change of
  filesystem; project at a .git or .hg; group at a .pdf-extract-root sentinel,
  or as project where there is none; home at $HOME; depth:N N levels up; root
  nowhere, and only alone.  config_stop cannot be set from a file, and one
  there is ignored with a warning.  A Windows interpreter cannot check
  ownership, and says so whenever a project file is read.

  -v names each file as it is read; --json lists them under "config".

Exit codes:
  0  success                      3  Tesseract or its model was needed
  1  general failure                 and missing (only with --ocr)
  2  usage error                  4  a document could not be parsed
                                  5  gaps were recorded, under --strict

Output tree, one directory per document:

  <slug>/
    document.md        every page in order: the file to read first
    manifest.json      provenance, document information, page index
    page/NNN.md        one page, retrieval sized
    asset/NNN-img-*    embedded images, named by originating page
    asset/NNN-page.png a rendering of a page that draws vector content
    asset/NNN-fig-KK.* one drawing on that page, as .png and as .svg
    ocr/page-NNN.json  lines, boxes and confidences, where --ocr read a page
    context/*.json     what a describer of each picture is shown

A PDF records where glyphs land on a page, not what the sentences were, so
extraction is reconstruction and it fails in ways worth naming.

Text arrives kerned.  A line is written as an array of fragments with
adjustments between them -- `(U)6(s)-6(e)` for "Use" -- and a reader that
takes the fragments without rejoining them produces `U s e o r d i s c`.
pypdf rejoins them, which is why this tool delegates rather than walking the
content streams itself.

A page carrying no text is not a page carrying nothing.  A scan and a page
of diagrams both extract as empty, so the count of such pages is recorded
and a reader can see how much of the document this tree does not hold.
Images are written out for that reason: they are where the content went.

A drawing stored as vector commands is neither text nor an embedded image,
and nothing but a rendering puts it in the tree.  So a page that draws one
is rendered, each drawing is cropped from it, and each is also written as
SVG with its labels as text: the drawing as the file stores it, readable as
text, beside the picture of it.  A page that is only a scan is not
rendered, because its scan is already an embedded image.

Every picture the tree carries gets a description record for a later pass
and a context bundle saying what the tree already knows about it: the
labels inside it, a caption near it, the text around it.

Page geometry settles what the document is.  A MediaBox of 960 by 540 is a
slide deck exported to PDF, and read as prose it appears to change subject
every few sentences.
"""

import os
import re
import shutil
import sys


from . import __version__
from . import common
from . import drawing
from . import reading
from .common import SourceError


PROG = "pdf-extract"
ENV_PREFIX = "PDF_EXTRACT_"
MARKER = ".pdf-extract"
BODY = "document.md"
NATIVE = (".pdf",)

# Ten thousand pages is longer than any document anyone reads and short of
# what a crafted file can claim.  0 lifts it.
MAX_PAGES = 10000

# `D:20260901091923-04'00'` -- the PDF date string, which is not ISO.
PDF_DATE = re.compile(r"^D:(\d{4})(\d{2})(\d{2})(?:(\d{2})(\d{2})(\d{2}))?")

# 16:9 within a hair, in PostScript points.  Slides, not pages.
WIDESCREEN = 16.0 / 9.0
TOLERANCE = 0.02

PERSON_NAMING = ("/Author",)

# An exception surface belongs to a pinned release, not to the format, so a
# gap recorded here is evidence about this version of pypdf and no other.
LIBRARIES = ("pypdf", "pypdfium2")

VALUES = (("max_pages", "N"), ("render_dpi", "N"), ("tesseract", "PATH"),
          ("tessdata", "PATH"), ("ocr_language", "NAME"), ("ocr_floor", "N"))

# How much of a page's text a context bundle carries for a rendering of the
# whole page: enough to say what the page is about.
PAGE_EXCERPT = 20


def pdf_date(value):
    """`D:20260901091923-04'00'` as ISO, or the original if it is not one."""
    if not isinstance(value, str):
        return value
    m = PDF_DATE.match(value)
    if not m:
        return value
    year, month, day, hour, minute, second = m.groups()
    date = "%s-%s-%s" % (year, month, day)
    return date if hour is None else "%sT%s:%s:%s" % (date, hour, minute,
                                                      second)


def information(reader, redact, console):
    """The document information dictionary, tidied.

    Keys arrive with a leading slash and Microsoft writes several of its own,
    including a sensitivity label spread over four of them.  They are kept:
    a label saying `Privileged` is a fact about the document worth carrying.
    """
    found = {}
    for key, value in (reader.metadata or {}).items():
        if redact and key in PERSON_NAMING:
            console.debug(f"omitting {key} from the manifest")
            continue
        name = key.lstrip("/")
        text = pdf_date(value) if "Date" in key else value
        if text not in (None, ""):
            found[name] = str(text)
    return found


def geometry(page):
    box = page.mediabox
    width = float(box.width)
    height = float(box.height)
    shape = "portrait" if height > width else "landscape"
    if height and abs(width / height - WIDESCREEN) < TOLERANCE:
        shape = "widescreen"
    return {"width": round(width, 1), "height": round(height, 1),
            "shape": shape}


def read_pages(reader, console, ceiling=0, gaps=None):
    """Every page, up to the ceiling.

    A PDF declares its page count in its own structure, so a file of a few
    kilobytes can claim a great many pages and cost one allocation apiece.
    """
    pages = []
    declared = len(reader.pages)
    if ceiling and declared > ceiling:
        if gaps is not None:
            gaps.declare(
                common.unit("document", None), "pages",
                "pages beyond the page ceiling",
                "%d of %d pages read; raise the ceiling with --max-pages."
                % (ceiling, declared), scope="document")
    for number, page in enumerate(reader.pages, start=1):
        if ceiling and number > ceiling:
            break
        try:
            text = page.extract_text() or ""
        except Exception as error:                            # noqa: BLE001
            console.warn(f"page {number}: {error}")
            text = ""
        pages.append({"number": number, "text": text.strip(),
                      "geometry": geometry(page), "page": page})
    return pages


def page_images(page, where, gaps):
    """Embedded images, and a gap row for every one that would not come.

    Counting and fetching are separate reads on purpose.  `page.images`
    decodes every image the moment the list is taken, so taken in one go a
    single filter pypdf cannot invert costs the page all of its images;
    taken one at a time it costs that image.  Either way the loss is a row
    a reader can find in the manifest rather than an empty asset directory
    nobody can account for -- which is what this used to be, at every
    verbosity.

    The name and data are read through a probe of their own.  They are
    plain fields on pypdf 5.1.0 and cannot raise there, so that row is a
    witness rather than a live path: the day they become properties, the
    miss is recorded instead of silently dropping an image.
    """
    found = []
    count = gaps.probe_call(where, "images.__len__",
                            lambda: len(page.images), name="page images")
    if count is common.ABSENT:
        return found
    for index in range(count):
        obj = "image %d" % (index + 1)
        image = gaps.probe_call(where, "images[%d]" % index,
                                lambda: page.images[index], name=obj)
        if image is common.ABSENT:
            continue
        carried = gaps.probe_call(where, "images[%d].data" % index,
                                  lambda: (image.name, image.data), name=obj)
        if carried is common.ABSENT:
            continue
        found.append((os.path.splitext(carried[0])[1] or ".png", carried[1]))
    return found


def page_markdown(page, standalone, assets=()):
    heading = "#" if standalone else "##"
    lines = ["%s Page %d" % (heading, page["number"]), ""]
    if page.get("text_source") == "ocr":
        found = page["reading"]
        lines.append("*This page has no text layer. The text below was read "
                     "by OCR from a rendering of it, with an average "
                     "confidence of %s.*"
                     % ("%.0f" % found.confidence
                        if found.confidence is not None else "nothing"))
        lines.append("")
    if page["text"]:
        lines.append(page["text"])
    else:
        lines.append("*No extractable text on this page.*")
    lines.append("")
    if page.get("text_source") == "ocr" and page["reading"].labels:
        lines.append("Read apart from the text, as labels scattered over the "
                     "page: %s." % ", ".join(
                         "`%s`" % w["text"].replace("`", "'")
                         for w in page["reading"].labels))
        lines.append("")
    for record in assets:
        if record["kind"] == "vector":
            lines.append("The same drawing as SVG, its labels as text: %s"
                         % common.asset_link(record["asset"], standalone,
                                             embed=False))
        else:
            lines.append(common.asset_link(record["asset"], standalone))
        lines.append("")
    return "\n".join(lines)


def settle(options):
    """The numeric options, checked."""
    def number(name, default, low, high, kind=int):
        raw = getattr(options, name, None)
        if raw in (None, ""):
            return default
        flag = "--" + name.replace("_", "-")
        try:
            value = kind(raw)
        except (TypeError, ValueError):
            raise SourceError("%s %r is not a number" % (flag, raw),
                              common.EXIT_USAGE)
        if not low <= value <= high:
            raise SourceError("%s must be from %g to %g" % (flag, low, high),
                              common.EXIT_USAGE)
        return value
    return {"dpi": number("render_dpi", drawing.DEFAULT_DPI, 1,
                          drawing.MAX_DPI),
            "floor": number("ocr_floor", reading.RECOGNITION_FLOOR, 0, 100,
                            float)}


def save_png(image, path):
    # No timestamp or software chunk: the same page renders to the same
    # bytes, so the digest a description is keyed on survives a reseed.
    image.save(path, format="PNG", optimize=False)
    return common.sha256_of(path)


def read_by_ocr(page, pdf_page, reader, destination, floor, gaps, where):
    """Render a page with no text layer at the OCR resolution and read it
    through the shared reader.  The rendering is not kept: a scan is
    already in the tree as its embedded image."""
    image = gaps.probe_call(where, "render(%d dpi)" % drawing.OCR_DPI,
                            lambda: pdf_page.render(drawing.OCR_DPI),
                            name="page %d" % page["number"])
    if image is common.ABSENT:
        return
    found = reader.read(image.convert("RGB"), treatment="rendered page",
                        label_pass=True)
    page["reading"] = found
    page["text"] = found.text
    page["text_source"] = "ocr"
    page["ocr_path"] = common.write_evidence(
        destination, "page-%03d" % page["number"], found.evidence())
    page["ocr_scale"] = drawing.OCR_DPI
    if found.confidence is not None and found.confidence < floor:
        gaps.declare(where, "text", "recognition",
                     "Tesseract's words on this page average %.1f "
                     "confidence, below the floor of %g; the text may be "
                     "misread. Lines and confidences: %s."
                     % (found.confidence, floor, page["ocr_path"]))


def render_drawings(page, pdf_page, destination, dpi, gaps, where):
    """The page, and each drawing on it, as PNG, and each drawing as SVG.
    Returns the asset records."""
    number = page["number"]
    asset_dir = os.path.join(destination, "asset")
    try:
        image = pdf_page.render(dpi)
    except drawing.Ceiling as error:
        gaps.declare(where, "drawings", "rendering", str(error) +
                     "; the drawings on this page are not in the tree.")
        return []
    except Exception as error:                                # noqa: BLE001
        gaps.record(where, "page %d" % number, "render(%d dpi)" % dpi,
                    error)
        return []
    image = image.convert("RGB")
    records = []
    name = "%03d-page.png" % number
    records.append({"asset": name, "page": number, "kind": "image",
                    "role": "page", "render_dpi": dpi,
                    "box": [0.0, 0.0, round(pdf_page.width, 2),
                            round(pdf_page.height, 2)],
                    "sha256": save_png(image, os.path.join(asset_dir, name))})
    gaps.uninterpreted(where, name,
                       "a rendering of a page that draws vector content; "
                       "its text is in the body, its drawings are not")
    for index, box in enumerate(pdf_page.figures, start=1):
        stem = "%03d-fig-%02d" % (number, index)
        crop = image.crop(pdf_page.pixel_box(box, dpi))
        rounded = [round(v, 2) for v in box]
        records.append({"asset": stem + ".png", "page": number,
                        "kind": "image", "role": "figure", "figure": index,
                        "render_dpi": dpi, "box": rounded,
                        "sha256": save_png(
                            crop, os.path.join(asset_dir, stem + ".png"))})
        gaps.uninterpreted(where, stem + ".png",
                           "a drawing on this page; its labels are in its "
                           "SVG and its context, its shapes are not read")
        svg = gaps.probe_call(where, "svg(figure %d)" % index,
                              lambda: pdf_page.svg(box),
                              name="figure %d" % index)
        if svg is common.ABSENT:
            continue
        path = os.path.join(asset_dir, stem + ".svg")
        common.write_text(path, svg)
        records.append({"asset": stem + ".svg", "page": number,
                        "kind": "vector", "role": "figure", "figure": index,
                        "box": rounded, "sha256": common.sha256_of(path),
                        "paths": svg.count("<path "),
                        "labels": svg.count("<text ")})
    return records


def page_bundle(record, page, pdf_page):
    """What a describer of one picture on a page is shown."""
    bundle = {"asset": record["asset"], "sha256": record["sha256"],
              "unit": common.unit("page", page["number"]),
              "role": record.get("role", "embedded"),
              "box": record.get("box"),
              "render_dpi": record.get("render_dpi"),
              "page_geometry": page["geometry"],
              "text_source": page.get("text_source", "file"),
              "labels": [], "caption": None, "before": [], "after": [],
              "ocr": [], "coverage": None}
    found = page.get("reading")
    if found is not None:
        bundle["ocr"] = found.evidence()["lines"]
        bundle["coverage"] = found.coverage
    if record.get("role") == "figure" and pdf_page is not None:
        box = tuple(record["box"])
        runs = pdf_page.runs()
        bundle["labels"] = [r["text"] for r in pdf_page.labels(box)]
        bundle["caption"] = drawing.caption_near(runs, box)
        bundle["before"], bundle["after"] = drawing.around(runs, box)
    else:
        lines = [l for l in page["text"].splitlines() if l.strip()]
        bundle["before"] = lines[:PAGE_EXCERPT]
    return bundle


def pixel_pass(destination, source, pages, options, settled, reader, gaps,
               console):
    """Everything pdfium does for the tree: OCR where asked, renderings
    and drawings where a page draws.  Returns ({page number: pdfium page},
    asset records)."""
    handles, records = {}, []
    # Opened whatever the options say: with rendering off, the drawings
    # still have to be found to be declared missing.
    where = common.unit("document")
    document = gaps.probe_call(where, "pypdfium2.PdfDocument",
                               lambda: drawing.open_document(source),
                               name="document", scope="document")
    if document is common.ABSENT:
        return handles, records
    for page in pages:
        where = common.unit("page", page["number"])
        pdf_page = gaps.probe_call(
            where, "pdfium page %d" % page["number"],
            lambda: drawing.Page(document, page["number"] - 1),
            name="page %d" % page["number"])
        if pdf_page is common.ABSENT:
            continue
        handles[page["number"]] = pdf_page
        page["figures"] = len(pdf_page.figures)
        if options.ocr and not page["text"]:
            console.detail("page %d: reading by OCR" % page["number"])
            read_by_ocr(page, pdf_page, reader, destination,
                        settled["floor"], gaps, where)
        if pdf_page.figures:
            if options.render:
                console.detail("page %d: rendering %d drawings"
                               % (page["number"], len(pdf_page.figures)))
                found = render_drawings(page, pdf_page, destination,
                                        settled["dpi"], gaps, where)
                page["rendered"] = bool(found)
                records.extend(found)
            else:
                gaps.unextracted(where, "drawings",
                                 "%d vector drawings on this page are not "
                                 "rendered; --render is off"
                                 % len(pdf_page.figures))
    return handles, records


def write_tree(destination, source, reader, pages, gaps, options, console,
               settled=None, ocr_reader=None):
    settled = settled or settle(options)
    os.makedirs(os.path.join(destination, "page"), exist_ok=True)
    asset_dir = os.path.join(destination, "asset")
    os.makedirs(asset_dir, exist_ok=True)
    if options.source:
        shutil.copy2(source, os.path.join(destination, "source.pdf"))

    handles, drawn = pixel_pass(destination, source, pages, options, settled,
                                ocr_reader, gaps, console)

    assets = []
    if options.images:
        for page in pages:
            where = common.unit("page", page["number"])
            found = page.get("reading")
            # True where OCR read most of the page's ink, False where it
            # did not or was not run, None where OCR ran and the page had
            # no ink the reader could measure: a scan so faint that
            # nothing sits far enough from its background to count, whose
            # lines may still have been read.
            read = False
            if found is not None:
                read = found.read if found.coverage is not None else None
            for index, (extension, blob) in enumerate(
                    page_images(page["page"], where, gaps), start=1):
                name = "%03d-img-%02d%s" % (page["number"], index, extension)
                path = os.path.join(asset_dir, name)
                with open(path, "wb") as handle:
                    handle.write(blob)
                assets.append({"asset": name, "page": page["number"],
                               "kind": "image", "role": "embedded",
                               "sha256": common.sha256_of(path),
                               "read": read})
                # A scan OCR read is in the body; a picture on a page OCR
                # could not read is not; a page too faint to measure may
                # be either, and the row says which it could not tell.
                if read is None and found is not None and found.lines:
                    gaps.uninterpreted(
                        where, name,
                        "an image too faint for its ink to be measured; "
                        "%d lines were read from it at an average "
                        "confidence of %.1f, and whether they are all of "
                        "it is not known" % (len(found.lines),
                                             found.confidence or 0.0))
                elif not read:
                    gaps.uninterpreted(
                        where, name,
                        "an image; its content is not in the body")
    else:
        # The caller turned images off, and the tree is read long afterwards
        # by somebody who did not make that call.  Without this row a page of
        # diagrams and a page of prose produce the same tree.
        gaps.unextracted(common.unit("document"), "images",
                         "embedded images are not extracted; --images is off",
                         scope="document")
    assets.extend(drawn)

    by_number = {page["number"]: page for page in pages}
    descriptions, coverage = {}, {}
    for record in assets:
        if record["kind"] != "image":
            continue
        page = by_number[record["page"]]
        pointer = common.write_context(
            destination, record["asset"],
            page_bundle(record, page, handles.get(record["page"])))
        descriptions[record["sha256"]] = common.description_record(
            record["asset"], pointer)
        found = page.get("reading")
        coverage[record["sha256"]] = found.coverage if found else None

    # Every image is linked from the page it came from, in both copies of
    # the text.  Writing the file and naming it only in the manifest leaves
    # it reachable by a reader who reads manifests, which is not the reader
    # the tree is written for.
    by_page = {}
    for record in assets:
        by_page.setdefault(record["page"], []).append(record)

    title = (reader.metadata or {}).get("/Title") or os.path.basename(source)
    body = ["# %s" % title, "",
            "Source: `%s` — %d pages. Derived by pdf-extract; do not hand "
            "edit." % (os.path.basename(source), len(pages)), ""]
    for page in pages:
        body.append(page_markdown(page, standalone=False,
                                  assets=by_page.get(page["number"], ())))
    common.write_text(os.path.join(destination, "document.md"),
                      "\n".join(body).rstrip() + "\n")

    for page in pages:
        stem = "%03d" % page["number"]
        common.write_text(
            os.path.join(destination, "page", stem + ".md"),
            page_markdown(page, standalone=True,
                          assets=by_page.get(page["number"], ())).rstrip()
            + "\n")
    return assets, descriptions, coverage


def page_entry(page, assets):
    entry = {"number": page["number"], "geometry": page["geometry"],
             "markdown": "page/%03d.md" % page["number"],
             "text_source": page.get("text_source",
                                     "file" if page["file_text"] else None),
             "figures": page.get("figures"),
             "rendered": page.get("rendered", False),
             "assets": [a["asset"] for a in assets
                        if a["page"] == page["number"]]}
    if page.get("reading") is not None:
        summary = page["reading"].summary(page["ocr_path"])
        summary["render_dpi"] = page["ocr_scale"]
        entry["ocr"] = summary
    return entry


def write_manifest(destination, source, reader, pages, assets, gaps, options,
                   console, descriptions=None, coverage=None, settled=None,
                   ocr_reader=None):
    descriptions = descriptions or {}
    empty = [p["number"] for p in pages if not p["file_text"]]
    shapes = sorted(set(p["geometry"]["shape"] for p in pages))
    manifest = common.manifest_core(PROG, __version__, source, NATIVE, gaps,
                                    BODY, libraries=LIBRARIES)
    block = {
        "page_count": len(pages),
        "pages_without_text": len(empty),
        "pages_read_by_ocr": sum(1 for p in pages
                                 if p.get("text_source") == "ocr"),
        "pages_rendered": sum(1 for p in pages if p.get("rendered")),
        "figures": sum(p.get("figures") or 0 for p in pages),
        "render": {"enabled": bool(options.render),
                   "dpi": (settled or {}).get("dpi")},
        "shapes": shapes,
        "encrypted": bool(getattr(reader, "is_encrypted", False)),
        "information": information(reader, options.redact, console),
    }
    if ocr_reader is not None:
        block["ocr"] = {"engine": ocr_reader.provenance()["engine"],
                        "models": ocr_reader.provenance()["models"],
                        "language": ocr_reader.language,
                        "floor": (settled or {}).get("floor"),
                        "render_dpi": drawing.OCR_DPI,
                        "coverage_read": reading.COVERAGE_READ}
    entries = [page_entry(p, assets) for p in pages]
    # After the tree, before the manifest: the files have to exist to be
    # measured.  The block's count is the sum of its units, so a reader
    # budgeting for the whole document and one budgeting per page are
    # reading the same number.
    block["characters"] = common.measure_units(destination, entries)
    manifest.update({
        "document": block,
        "pages": entries,
        "assets": assets,
        "descriptions": descriptions,
        "descriptions_owed": common.descriptions_owed(descriptions,
                                                      coverage or {}),
    })
    common.write_json(os.path.join(destination, "manifest.json"), manifest)
    return manifest


def extract_one(source, options, console):
    from pypdf import PdfReader

    if not os.path.isfile(source):
        raise SourceError(f"{source}: no such file")

    # Settled before the document is opened, so --if-changed can leave a
    # current tree alone without paying for the parse.  The slug is a
    # function of the filename, so nothing here needs the PDF.
    destination = os.path.join(
        options.output or os.path.dirname(os.path.abspath(source)),
        common.slugify(os.path.splitext(os.path.basename(source))[0]))
    current = common.current_tree(source, destination, MARKER, PROG,
                                  __version__, options, console)
    if current is not None:
        return current

    settled = settle(options)
    ocr_reader = None
    if options.ocr:
        ocr_reader = reading.Reader(reading.find_tesseract(options.tesseract),
                                    options.tessdata, options.ocr_language)
    console.info(os.path.basename(source))

    gaps = common.Gaps()
    try:
        reader = PdfReader(source)
        if reader.is_encrypted:
            # An owner password with an empty user password is common on
            # documents marked read-only, and those open fine.
            reader.decrypt("")
        pages = read_pages(reader, console,
                           common.ceiling(options, "max_pages", MAX_PAGES),
                           gaps)
    except Exception as error:                                # noqa: BLE001
        raise SourceError(f"{source}: {error}", common.EXIT_PARSE)
    for page in pages:
        page["file_text"] = bool(page["text"])

    if options.dry_run:
        console.info(f"  would write {destination}: {len(pages)} pages")
        return {"source": source, "destination": destination,
                "pages": len(pages), "dry_run": True}

    common.prepare_destination(destination, MARKER, PROG, __version__,
                               options.force, console, BODY)
    assets, descriptions, coverage = write_tree(
        destination, source, reader, pages, gaps, options, console, settled,
        ocr_reader)
    manifest = write_manifest(destination, source, reader, pages, assets,
                              gaps, options, console, descriptions, coverage,
                              settled, ocr_reader)

    block = manifest["document"]
    empty = block["pages_without_text"]
    images = sum(1 for a in assets if a["kind"] == "image")
    console.info("  %d pages, %d pictures, %d drawings, %d gaps%s"
                 % (len(pages), images, block["figures"], len(gaps),
                    ", %d with no extractable text" % empty if empty else ""))
    for row in gaps:
        console.detail("gap: %s %s: %s on %s -- %s"
                       % (row["unit"].get("kind"), row["unit"].get("number"),
                          row["object"], row["access"], row["detail"]))
    if gaps:
        console.warn("%s: %d gap%s; manifest.json says what was not read"
                     % (os.path.basename(source), len(gaps),
                        "" if len(gaps) == 1 else "s"))
    unread = [p for p in pages if not p["text"]]
    if unread:
        console.warn("%s: %d of %d pages carry no text in this tree; they "
                     "are scans or drawings%s"
                     % (os.path.basename(source), len(unread), len(pages),
                        "" if options.ocr else ", and --ocr would read the "
                        "scans"))
    return {
        "source": source,
        "destination": destination,
        "pages": len(pages),
        "pages_without_text": empty,
        "pages_read_by_ocr": block["pages_read_by_ocr"],
        "images": images,
        "figures": block["figures"],
        "gaps": len(gaps),
        "sha256": manifest["source"]["sha256"],
    }


def main(argv=None):
    return common.run(PROG, __version__, ENV_PREFIX, __doc__, "<document>",
                      extract_one,
                      requires=(("pypdf", "pypdf"),
                                ("pypdfium2", "pypdfium2")),
                      flags_on=("images", "render"),
                      flags_off=("source", "ocr"),
                      values=VALUES, argv=argv)


if __name__ == "__main__":
    sys.exit(main())
