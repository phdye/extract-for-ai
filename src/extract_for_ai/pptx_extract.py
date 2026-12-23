#!/usr/bin/env python3
"""Render a PowerPoint deck into a file tree an AI agent can read.

Usage:
  pptx-extract [options] <deck>...
  pptx-extract -h | --help
  pptx-extract -V | --version

Arguments:
  <deck>                    A .ppt, .pptx or .potx file.  Legacy binary .ppt
                            is converted to .pptx with LibreOffice first.

Options:
  -o, --output DIR          Parent directory for the per-deck output trees.
                            [default: the directory holding <deck>]
  -f, --force               Replace an existing output tree not written by
                            this tool.
      --no-force            Refuse to touch such a tree.  [default]
  -n, --dry-run             Report what would be written; write nothing.
      --no-dry-run          Write.  [default]
  -r, --redact              Omit person-naming deck metadata (author,
                            last-modified-by) from manifest.json.  [default]
      --no-redact           Keep it.  The names stay recoverable from the
                            source deck either way.
      --json                Emit the run report as JSON on stdout.
      --no-json             Human-readable report.  [default]
      --strict              Exit 5 when the run recorded any gap.
      --no-strict           A gap does not change the exit code.  [default]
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
      --max-slides N        Stop after N slides.  The loss is recorded as
                            a gap.  0 means no ceiling.  [default: 5000]
      --soffice PATH        LibreOffice binary used for .ppt conversion.
      --convert-timeout SECONDS
                            Give up on a conversion that has not
                            finished.  [default: 300]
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
  many <deck> arguments and each gets its own tree, named for the deck, so an
  option naming a single destination could not express the ordinary case.

Environment:
  Every option above has a PPTX_EXTRACT_<OPTION> counterpart, uppercased with
  dashes as underscores (PPTX_EXTRACT_OUTPUT, PPTX_EXTRACT_SOFFICE, ...).
  Precedence: command line, environment, configuration file, built-in default.
  PPTX_EXTRACT_CONFIG and PPTX_EXTRACT_CONFIG_STOP are --config and
  --config-stop.

Configuration files:
  Read least specific first; each overrides only the keys it sets.

    /etc/pptx-extract.conf
    <dir>/pptx-extract/config.toml
    <dir>/pptx-extract/conf.d/*.toml
        for each <dir> in $XDG_CONFIG_DIRS, the first entry last
        [default: /etc/xdg]
    ~/.pptx-extract.toml
    $XDG_CONFIG_HOME/pptx-extract/config.toml
    $XDG_CONFIG_HOME/pptx-extract/conf.d/*.toml
        [default: ~/.config]
    .pptx-extract.toml in the working directory and each parent the
        walk reaches, the nearest last

  Each file is TOML, keyed by the option names with underscores:

    soffice = "/opt/libreoffice/program/soffice"
    max_slides = "1000"

  A flag takes true or false, a path a string, and every other option a string
  or an integer.  A relative path is taken from the directory of the file that
  sets it.  An unknown key, or a value of the wrong type, is exit 2 naming the
  file.  ~ is $HOME when it is set.

  --config FILE, or PPTX_EXTRACT_CONFIG, replaces the whole stack rather than
  adding to it: the named file is the entire configuration, unlike git's -c.
  Either is named on stderr whenever it takes effect.

  --config-stop MODE, or PPTX_EXTRACT_CONFIG_STOP, bounds the walk for project
  files: a comma-separated set, stopping at the first reached.  ownership
  stops below a directory someone else could write; mount below a change of
  filesystem; project at a .git or .hg; group at a .pptx-extract-root
  sentinel, or as project where there is none; home at $HOME; depth:N N levels
  up; root nowhere, and only alone.  config_stop cannot be set from a file,
  and one there is ignored with a warning.  A Windows interpreter cannot check
  ownership, and says so whenever a project file is read.

  -v names each file as it is read; --json lists them under "config".

Exit codes:
  0  success                      2  usage error
  1  general failure              3  LibreOffice conversion failed
                                  4  a deck could not be parsed
                                  5  --strict, and a gap was recorded

Output tree, one directory per deck:

  <slug>/
    source.pptx        the parsed artifact (converted, when input was .ppt)
    deck.md            whole-deck linear text: the file to read first
    manifest.json      provenance, deck metadata, slide index, asset map,
                       and the gaps: what the library would not read
    slide/NNN.md       one slide, retrieval sized
    slide/NNN.json     shapes, geometry, hyperlinks, z-order
    asset/*.png|.jpg   extracted pictures, named by originating slide
    asset/*.csv        tables and chart series as data, not pictures of data

The tree is wholly derived.  Each run reseeds it from the source, so hand
edits inside it do not survive.
"""

import csv
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sys


# The gap machinery only.  This tool still carries its own Console, option
# plumbing and per-deck loop; consolidating those is a later phase.
from . import __version__
from . import common
from .common import SourceError


PROG = "pptx-extract"
ENV_PREFIX = "PPTX_EXTRACT_"
EMU_PER_INCH = 914400

# Five thousand slides is longer than any deck anyone presents and short of
# what a crafted package can declare.  0 lifts it.
MAX_SLIDES = 5000
MARKER = ".pptx-extract"
# This tool was called deck-extract until 2026-09-10.  A tree it wrote
# carries the old marker, and prepare_destination refuses to replace a
# directory it does not recognise, so without this every existing tree
# would demand --force from a user who changed nothing.  One release.
LEGACY_MARKER = ".deck-extract"
BODY = "deck.md"

# What this tool reads without a converter.
NATIVE = (".pptx", ".potx")

# Read by converting first; see the note in docx_extract.py.
LEGACY = (".ppt",)

EXIT_USAGE = common.EXIT_USAGE
EXIT_CONVERT = 3
EXIT_PARSE = 4
EXIT_GAPS = common.EXIT_GAPS












def emu(value):
    """EMU to a rounded inch measure, tolerating the None python-pptx returns
    for a shape that inherits its geometry from a layout."""
    if value is None:
        return None
    return round(value / EMU_PER_INCH, 3)




def iso(value):
    if isinstance(value, dt.datetime):
        return value.replace(microsecond=0).isoformat()
    return value


# --------------------------------------------------------------------------
# Legacy .ppt conversion
# --------------------------------------------------------------------------

SOFFICE_CANDIDATES = (
    r"C:\Program Files\LibreOffice\program\soffice.exe",
    r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    "/usr/bin/soffice",
    "/usr/bin/libreoffice",
    "/Applications/LibreOffice.app/Contents/MacOS/soffice",
)


def convert_timeout(options):
    """--convert-timeout, as a number.  Absent means the shared default."""
    raw = getattr(options, "convert_timeout", None)
    if raw in (None, ""):
        return None
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise SourceError("--convert-timeout %r is not a number" % raw,
                          common.EXIT_USAGE)
    if value <= 0:
        raise SourceError("--convert-timeout must be greater than zero",
                          common.EXIT_USAGE)
    return value


def find_soffice(explicit=None):
    """Where LibreOffice is, not whether it runs.  A named binary is taken
    at its word here and validated by the converter, so the check lives in
    one place rather than in each of the three tools that convert."""
    if explicit:
        return explicit
    for candidate in SOFFICE_CANDIDATES:
        if os.path.isfile(candidate):
            return candidate
    found = shutil.which("soffice") or shutil.which("libreoffice")
    if found:
        return found
    raise SourceError(
        "no LibreOffice found, and legacy .ppt cannot be read without it; "
        "install it or pass --soffice PATH (env PPTX_EXTRACT_SOFFICE)",
        EXIT_CONVERT,
    )








# --------------------------------------------------------------------------
# Shape walking
# --------------------------------------------------------------------------

def alt_text(shape):
    """The accessibility description, which is where a deck author's own
    explanation of a diagram usually lives."""
    try:
        properties = shape._element[0].find(
            "{http://schemas.openxmlformats.org/presentationml/2006/main}cNvPr"
        )
        if properties is None:
            for child in shape._element[0]:
                if child.tag.endswith("}cNvPr"):
                    properties = child
                    break
        if properties is None:
            return None
        described = properties.get("descr") or properties.get("title")
        return described.strip() or None if described else None
    except (AttributeError, IndexError):
        return None


def soft_breaks(text, into):
    """`text` with PowerPoint's in-shape line break made into `into`.

    python-pptx reads an `a:br` as a vertical tab.  Left there, it is a
    space to a markdown renderer and a line break to `str.splitlines()`, so
    two readers of the same body disagree about where a line ends.  Where
    the text sits on one markdown line, a heading or a caption, the break
    becomes a space, which is what a renderer showed; where the format has a
    line break of its own, a table cell, it becomes that."""
    return re.sub(r"[ \t]*\v[ \t]*", into, text)


def paragraphs_of(text_frame):
    """Paragraph text with its outline level and any hyperlinks, preserving
    the indent structure that carries meaning in a bulleted deck."""
    from pptx.oxml.ns import qn

    out = []
    for paragraph in text_frame.paragraphs:
        # Not paragraph.runs: a soft line break (a:br) is a sibling of the
        # runs, not a run, and joining runs alone silently welds the end of
        # one line onto the start of the next.
        pieces = []
        for child in paragraph._p:
            if child.tag == qn("a:br"):
                pieces.append("\n")
            elif child.tag in (qn("a:r"), qn("a:fld")):
                node = child.find(qn("a:t"))
                if node is not None and node.text:
                    pieces.append(node.text)
        text = "".join(pieces).strip()
        if not text:
            continue
        links = []
        for run in paragraph.runs:
            address = getattr(run.hyperlink, "address", None)
            if address:
                links.append({"text": run.text, "url": address})
        out.append(
            {
                "level": paragraph.level,
                "text": text,
                "lines": [line.strip() for line in text.split("\n") if line.strip()],
                "links": links,
            }
        )
    return out


def table_rows(table):
    return [[soft_breaks(cell.text.strip(), "\n") for cell in row.cells]
            for row in table.rows]


def chart_data(chart, where, gaps, name):
    """Categories and series values.  This is the whole reason not to settle
    for a screenshot of a chart: the numbers are in the file.

    Every read here goes through a probe.  Office has grown chart types since
    python-pptx last extended its tag map, and a chart it cannot map refuses
    `chart_type` outright -- which is one property of one shape, not a reason
    to lose the deck.  What was refused becomes a row; the rest still comes
    out.
    """
    kind = gaps.probe(where, chart, "chart_type", name=name)

    # `plots` is empty when the xChart tag is one python-pptx does not map,
    # and an empty sequence has no first element.  Indexing it anyway would
    # be this tool's mistake rather than the library refusing an access, so
    # the emptiness is guarded and only the read itself is probed.
    plots = gaps.probe_call(where, "plots", lambda: list(chart.plots),
                            name=name)
    categories = []
    if plots:
        categories = gaps.probe_call(
            where, "plots[0].categories",
            lambda: [str(category) for category in plots[0].categories],
            name=name)

    series = gaps.probe_call(
        where, "series",
        lambda: [{"name": one.name,
                  "values": [None if v is None else float(v)
                             for v in one.values]}
                 for one in chart.series],
        name=name)

    title = gaps.probe_call(
        where, "chart_title.text_frame.text",
        lambda: ((soft_breaks(chart.chart_title.text_frame.text.strip(), " ")
                  or None)
                 if chart.has_title else None),
        name=name)

    return {
        # ABSENT is never written to the tree: a reader cannot tell a
        # recovered value from a read one, so a refused read is null here
        # and the gap row beside it says what happened.
        "type": None if kind is common.ABSENT else str(kind),
        "title": None if title is common.ABSENT else title,
        "categories": [] if categories is common.ABSENT else categories,
        "series": [] if series is common.ABSENT else series,
    }


def walk_shapes(shapes, slide_number, context, gaps, path=()):
    """Depth-first over a shape tree, flattening groups but recording the
    nesting so a reader can tell a group apart from sibling shapes."""
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    where = common.unit("slide", slide_number)
    records = []
    for index, shape in enumerate(shapes):
        record = {
            "z": list(path) + [index],
            "name": shape.name,
            "kind": str(shape.shape_type) if shape.shape_type is not None else None,
            "geometry": {
                "left_in": emu(shape.left),
                "top_in": emu(shape.top),
                "width_in": emu(shape.width),
                "height_in": emu(shape.height),
                "rotation": getattr(shape, "rotation", 0.0),
            },
            "alt_text": alt_text(shape),
        }
        if shape.is_placeholder:
            try:
                record["placeholder"] = str(shape.placeholder_format.type)
            except (ValueError, AttributeError):
                record["placeholder"] = "unknown"

        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            record["children"] = walk_shapes(
                shape.shapes, slide_number, context, gaps,
                tuple(path) + (index,)
            )
        elif shape.has_table:
            rows = table_rows(shape.table)
            name = f"{slide_number:03d}-table-{context.next('table'):02d}.csv"
            record["table"] = {"asset": name, "rows": len(rows),
                               "columns": len(rows[0]) if rows else 0,
                               "data": rows}
            context.csv_assets.append((name, rows))
        elif shape.has_chart:
            data = chart_data(shape.chart, where, gaps, shape.name)
            name = f"{slide_number:03d}-chart-{context.next('chart'):02d}.csv"
            rows = [["category"] + [s["name"] or f"series{i + 1}"
                                    for i, s in enumerate(data["series"])]]
            for row_index, category in enumerate(data["categories"]):
                row = [category]
                for one in data["series"]:
                    values = one["values"]
                    row.append(values[row_index] if row_index < len(values) else None)
                rows.append(row)
            data["asset"] = name
            record["chart"] = data
            context.csv_assets.append((name, rows))
        elif shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
            record["picture"] = capture_picture(shape, slide_number, context,
                                                gaps, where)
        elif shape.shape_type == MSO_SHAPE_TYPE.MEDIA:
            record["media"] = {"note": "embedded media not extracted"}
            gaps.unextracted(where, shape.name,
                             "embedded media is not extracted")

        if shape.has_text_frame:
            paragraphs = paragraphs_of(shape.text_frame)
            if paragraphs:
                record["paragraphs"] = paragraphs

        # A group carries no click action: PowerPoint puts the action on the
        # members, which are walked above, and python-pptx raises TypeError
        # for any group asked.  So the question is not asked.  Nothing is
        # recorded either -- a gap is an access that was refused, and this
        # one is never attempted.
        if shape.shape_type != MSO_SHAPE_TYPE.GROUP:
            try:
                # A shape with no action at all: not a refusal, and not
                # worth a row.
                click = shape.click_action.hyperlink.address
            except (AttributeError, ValueError):
                click = None
            if click:
                record["click_url"] = click
        records.append(record)
    return records


def capture_picture(shape, slide_number, context, gaps, where):
    try:
        image = shape.image
    except (AttributeError, ValueError, KeyError):
        context.notes.append(
            f"slide {slide_number}: picture {shape.name!r} is linked, not embedded"
        )
        gaps.unextracted(where, shape.name,
                         "the picture is linked; the file carries no bytes "
                         "for it")
        return {"note": "linked image, no bytes in the file"}
    name = f"{slide_number:03d}-img-{context.next('image'):02d}.{image.ext}"
    context.blob_assets.append((name, image.blob))
    return {
        "asset": name,
        "content_type": image.content_type,
        "size_bytes": len(image.blob),
        "dpi": list(image.dpi) if image.dpi else None,
    }


class SlideContext:
    """Per-slide accumulator: asset counters and the bytes still to write."""

    def __init__(self):
        self.counters = {}
        self.csv_assets = []
        self.blob_assets = []
        self.notes = []

    def next(self, kind):
        self.counters[kind] = self.counters.get(kind, 0) + 1
        return self.counters[kind]


# --------------------------------------------------------------------------
# Markdown rendering
# --------------------------------------------------------------------------

def render_shape_md(record, out, standalone=False):
    if record.get("children") is not None:
        out.append(f"**Group: {record['name']}**")
        out.append("")
        for child in record["children"]:
            render_shape_md(child, out, standalone)
        return

    for paragraph in record.get("paragraphs", []):
        indent = "  " * paragraph["level"]
        lines = list(paragraph.get("lines") or [paragraph["text"]])
        for link in paragraph["links"]:
            lines = [line.replace(link["text"],
                                  f"[{link['text']}]({link['url']})", 1)
                     for line in lines]
        out.append(f"{indent}- {lines[0]}")
        # Soft breaks stay inside their bullet as continuation lines rather
        # than becoming peers, which is what they were on the slide.
        for line in lines[1:]:
            out.append(f"{indent}  {line}")
    if record.get("paragraphs"):
        out.append("")

    table = record.get("table")
    if table:
        rows = table["data"]
        out.append(f"*Table ({table['rows']}x{table['columns']}, data: "
                   f"{common.asset_link(table['asset'], standalone, embed=False)})*")
        out.append("")
        if rows:
            header = rows[0]
            out.append("| " + " | ".join(common.md_escape_cell(c) for c in header) + " |")
            out.append("| " + " | ".join("---" for _ in header) + " |")
            for row in rows[1:]:
                out.append("| " + " | ".join(common.md_escape_cell(c) for c in row) + " |")
        out.append("")

    chart = record.get("chart")
    if chart:
        # A chart type python-pptx cannot map reads as null here rather than
        # as a plausible-looking guess; the manifest's gaps say why.
        out.append(f"*Chart: {chart['title'] or record['name']} "
                   f"({chart['type'] or 'type not recognised'}, data: "
                   f"{common.asset_link(chart['asset'], standalone, embed=False)})*")
        out.append("")
        for one in chart["series"]:
            pairs = ", ".join(
                f"{category}={value}"
                for category, value in zip(chart["categories"], one["values"])
            )
            out.append(f"- {one['name'] or 'series'}: {pairs}")
        out.append("")

    picture = record.get("picture")
    if picture:
        described = record.get("alt_text") or record["name"]
        if "asset" in picture:
            out.append(common.asset_link(picture["asset"], standalone,
                                         alt=described))
        else:
            out.append(f"*Image: {described} — {picture.get('note', 'unavailable')}*")
        out.append("")
    elif record.get("alt_text"):
        out.append(f"*Alt text: {record['alt_text']}*")
        out.append("")


def slide_markdown(slide, standalone):
    """One slide as Markdown.  `standalone` selects the heading depth so the
    per-slide file and the concatenated deck.md both read correctly."""
    out = []
    heading = "#" if standalone else "##"
    title = slide["title"] or "(untitled)"
    out.append(f"{heading} Slide {slide['number']}: {title}")
    out.append("")
    out.append(f"*Layout: {slide['layout']}*")
    out.append("")
    for record in slide["shapes"]:
        if record.get("is_title"):
            continue
        render_shape_md(record, out, standalone)
    if slide["notes"]:
        out.append(f"{heading}# Speaker notes")
        out.append("")
        out.extend(slide["notes"].splitlines())
        out.append("")
    while out and not out[-1]:
        out.pop()
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------
# Extraction
# --------------------------------------------------------------------------

def read_slides(presentation, console, gaps, ceiling=0):
    """Every slide, up to the ceiling.

    A package declares its slide list, so a small file can claim a great
    many and cost a walk apiece."""
    slides = []
    declared = len(presentation.slides._sldIdLst)
    if ceiling and declared > ceiling:
        gaps.declare(
            common.unit("deck", None), "slides",
            "slides beyond the slide ceiling",
            "%d of %d slides read; raise the ceiling with --max-slides."
            % (ceiling, declared), scope="deck")
    for number, slide in enumerate(presentation.slides, start=1):
        if ceiling and number > ceiling:
            break
        where = common.unit("slide", number)
        context = SlideContext()
        partial = False
        try:
            shapes = walk_shapes(slide.shapes, number, context, gaps)
        except Exception as error:                       # noqa: BLE001
            # The slide, not the deck.  Whatever refused the walk costs this
            # slide's shapes; the title, the notes and the other slides are
            # still worth writing, and the row says what was lost.
            gaps.record(where, f"slide {number}", "shapes", error,
                        scope="unit")
            console.warn(f"slide {number}: {type(error).__name__}: {error}; "
                         "the slide is written without its shapes")
            shapes, partial = [], True

        title = None
        try:
            if slide.shapes.title is not None:
                title = soft_breaks(slide.shapes.title.text.strip(),
                                    " ") or None
                for record in shapes:
                    if record["name"] == slide.shapes.title.name:
                        record["is_title"] = True
                        break
        except (AttributeError, ValueError):
            pass

        notes = ""
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            notes = slide.notes_slide.notes_text_frame.text.strip()

        for message in context.notes:
            console.warn(message)

        entry = {
            "number": number,
            "slide_id": slide.slide_id,
            "title": title,
            "layout": slide.slide_layout.name,
            "notes": notes,
            "shapes": shapes,
            "_csv": context.csv_assets,
            "_blobs": context.blob_assets,
        }
        if partial:
            # Present only when true, so a reader meeting the key knows the
            # slide is short of what the deck holds.
            entry["partial"] = True
        slides.append(entry)
        console.detail(f"slide {number}: {len(shapes)} shapes, "
                       f"{'notes' if notes else 'no notes'}")
    return slides


PERSON_FIELDS = ("author", "last_modified_by")

# docProps/core.xml elements holding the same two names.  Redacting the
# manifest but leaving these would be redaction in name only: the tree would
# still carry the identities, just less visibly.
PERSON_ELEMENTS = (
    "{http://purl.org/dc/elements/1.1/}creator",
    "{http://schemas.openxmlformats.org/package/2006/metadata/core-properties}"
    "lastModifiedBy",
)


FIELD_ID = re.compile(rb'(<a:fld[^>]*\bid=")\{[0-9A-Fa-f-]{36}\}(")')


def stabilize_field_ids(name, payload):
    """Replace the GUID on each slide-number-style field with one derived from
    its position.

    LibreOffice mints a fresh random GUID for these on every conversion.  The
    ids are self-contained — nothing else in the package references them — so
    they carry no information, but left alone they make two conversions of the
    same deck differ, and a committed tree churn on every regeneration.
    """
    if not name.endswith(".xml") or b"<a:fld" not in payload:
        return payload
    counter = iter(range(1, 1 << 20))

    def replace(match):
        digest = hashlib.sha1(
            f"{name}:{next(counter)}".encode("utf-8")
        ).hexdigest().upper()
        guid = (f"{digest[0:8]}-{digest[8:12]}-{digest[12:16]}"
                f"-{digest[16:20]}-{digest[20:32]}")
        return match.group(1) + b"{" + guid.encode("ascii") + b"}" + match.group(2)

    return FIELD_ID.sub(replace, payload)


def rewrite_package(path, redact, console):
    """Rewrite a converted source.pptx deterministically, optionally
    clearing the two person-naming core properties.

    Deterministic because LibreOffice stamps each conversion with the current
    time, so an otherwise identical re-run would produce a different file and
    show up as a spurious change in version control.  Every member is written
    back with a fixed timestamp, in its original order.  Never called on a
    native deck, which is carried as the bytes source.sha256 describes.
    """
    import zipfile
    from xml.etree import ElementTree

    member = "docProps/core.xml"
    with zipfile.ZipFile(path) as archive:
        entries = [(info, archive.read(info.filename))
                   for info in archive.infolist()]
        has_core = member in archive.namelist()
    if not has_core:
        redact = False

    for prefix in ("dc", "cp", "dcterms", "dcmitype", "xsi"):
        ElementTree.register_namespace(prefix, NAMESPACES[prefix])

    cleared = []
    if redact:
        for index, (info, payload) in enumerate(entries):
            if info.filename != member:
                continue
            root = ElementTree.fromstring(payload.decode("utf-8"))
            for tag in PERSON_ELEMENTS:
                element = root.find(tag)
                if element is not None and (element.text or "").strip():
                    cleared.append(element.text.strip())
                    element.text = ""
            entries[index] = (info, ElementTree.tostring(
                root, encoding="utf-8", xml_declaration=True))

    entries = [(info, stabilize_field_ids(info.filename, payload))
               for info, payload in entries]

    temporary = path + ".rewriting"
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
        for info, payload in entries:
            stable = zipfile.ZipInfo(info.filename, date_time=FIXED_TIMESTAMP)
            stable.compress_type = zipfile.ZIP_DEFLATED
            stable.external_attr = 0o644 << 16
            stable.create_system = 0
            archive.writestr(stable, payload)
    os.replace(temporary, path)
    if cleared:
        console.detail(f"cleared {len(cleared)} name(s) from {member} "
                       "of source.pptx")
    return cleared


# The zip epoch.  Any fixed value works; this one is unmistakably not a date
# anybody will read as meaningful.
FIXED_TIMESTAMP = (1980, 1, 1, 0, 0, 0)


NAMESPACES = {
    "dc": "http://purl.org/dc/elements/1.1/",
    "cp": "http://schemas.openxmlformats.org/package/2006/metadata/"
          "core-properties",
    "dcterms": "http://purl.org/dc/terms/",
    "dcmitype": "http://purl.org/dc/dcmitype/",
    "xsi": "http://www.w3.org/2001/XMLSchema-instance",
}


def core_properties(presentation, package, redact, console):
    if not common.carries_core_properties(package):
        # The document carries no core-properties part.  The library will
        # invent one, stamped with the clock, if asked; a manifest saying a
        # document was modified at the moment it was read is worse than one
        # that says nothing about it.
        console.detail("the deck carries no core properties")
        return {}
    core = presentation.core_properties
    fields = {
        "title": core.title, "subject": core.subject, "author": core.author,
        "last_modified_by": core.last_modified_by, "keywords": core.keywords,
        "comments": core.comments, "category": core.category,
        "created": iso(core.created), "modified": iso(core.modified),
        "revision": core.revision,
    }
    named = [key for key in PERSON_FIELDS if fields.get(key)]
    if named and redact:
        for key in named:
            fields.pop(key)
        fields["redacted"] = sorted(named)
        console.detail("redacted person-naming metadata: " + ", ".join(sorted(named)))
    elif named:
        console.warn(
            "deck metadata names people ("
            + ", ".join(f"{key}={fields[key]!r}" for key in named)
            + "); --no-redact wrote them to manifest.json"
        )
    return {key: value for key, value in fields.items() if value not in (None, "")}


def write_tree(destination, source, pptx_path, presentation, slides, gaps,
               console):
    os.makedirs(os.path.join(destination, "slide"), exist_ok=True)
    asset_dir = os.path.join(destination, "asset")
    os.makedirs(asset_dir, exist_ok=True)

    if os.path.abspath(pptx_path) != os.path.abspath(
            os.path.join(destination, "source.pptx")):
        shutil.copy2(pptx_path, os.path.join(destination, "source.pptx"))

    assets = []
    for slide in slides:
        for name, rows in slide["_csv"]:
            with open(os.path.join(asset_dir, name), "w", newline="",
                      encoding="utf-8") as handle:
                # LF, not the RFC 4180 CRLF: every consumer of this tree is a
                # Unix-shaped reader, and CRLF churns in version control.
                csv.writer(handle, lineterminator="\n").writerows(rows)
            assets.append({"asset": name, "slide": slide["number"], "kind": "data"})
        for name, blob in slide["_blobs"]:
            with open(os.path.join(asset_dir, name), "wb") as handle:
                handle.write(blob)
            assets.append({"asset": name, "slide": slide["number"], "kind": "image"})
            gaps.uninterpreted(common.unit("slide", slide["number"]), name,
                               "an image; its content is not in the body")

    deck_title = presentation.core_properties.title or os.path.basename(source)
    body = [f"# {deck_title}", "",
            f"Source: `{os.path.basename(source)}` — {len(slides)} slides. "
            "Derived by pptx-extract; do not hand edit.", ""]
    for slide in slides:
        body.append(slide_markdown(slide, standalone=False))
        body.append("")
    with open(os.path.join(destination, "deck.md"), "w", encoding="utf-8",
              newline="\n") as handle:
        handle.write("\n".join(body).rstrip() + "\n")

    for slide in slides:
        stem = f"{slide['number']:03d}"
        with open(os.path.join(destination, "slide", f"{stem}.md"), "w",
                  encoding="utf-8", newline="\n") as handle:
            handle.write(slide_markdown(slide, standalone=True))
        payload = {key: value for key, value in slide.items()
                   if not key.startswith("_")}
        with open(os.path.join(destination, "slide", f"{stem}.json"), "w",
                  encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
    return assets


def write_manifest(destination, source, presentation, slides, assets, gaps,
                   redact, console, converted=None):
    # The library versions, because a gap belongs to the release that
    # refused the access and not to the format.
    manifest = common.manifest_core(PROG, __version__, source, NATIVE, gaps,
                                    BODY, libraries=("python-pptx",),
                                    converted=converted)
    entries = [
        {
            "number": slide["number"],
            "title": slide["title"],
            "layout": slide["layout"],
            "has_notes": bool(slide["notes"]),
            "markdown": f"slide/{slide['number']:03d}.md",
            "json": f"slide/{slide['number']:03d}.json",
            "assets": [a["asset"] for a in assets
                       if a["slide"] == slide["number"]],
            **({"partial": True} if slide.get("partial") else {}),
        }
        for slide in slides
    ]
    characters = common.measure_units(destination, entries)
    manifest.update({
        "deck": {
            "characters": characters,
            "slide_count": len(slides),
            "slide_width_in": emu(presentation.slide_width),
            "slide_height_in": emu(presentation.slide_height),
            "core_properties": core_properties(
                presentation, os.path.join(destination, "source.pptx"),
                redact, console),
        },
        "slides": entries,
        "assets": assets,
    })
    with open(os.path.join(destination, "manifest.json"), "w",
              encoding="utf-8", newline="\n") as handle:
        json.dump(manifest, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    return manifest




def extract_one(source, options, console):
    from pptx import Presentation

    if not os.path.isfile(source):
        raise SourceError(f"{source}: no such file")
    extension = os.path.splitext(source)[1].lower()
    if extension not in (".ppt", ".pptx", ".potx"):
        raise SourceError(f"{source}: not a PowerPoint file", EXIT_USAGE)
    # The bytes choose the reader where they and the extension disagree, and
    # an encrypted package is refused here rather than converted.
    container = common.office_container(source, "presentation",
                                        ("PowerPoint Document",))
    legacy = (container == "legacy"
              or (container is None and extension == ".ppt"))

    parent = options.output or os.path.dirname(os.path.abspath(source))
    slug = common.slugify(os.path.splitext(os.path.basename(source))[0],
                          "deck")
    destination = os.path.join(parent, slug)
    console.info(f"{os.path.basename(source)} -> {destination}")

    if options.dry_run:
        console.info("  dry run: nothing written")
        return {"source": source, "destination": destination, "dry_run": True}

    current = common.current_tree(source, destination, MARKER, PROG,
                                  __version__, options, console,
                                  legacy=(LEGACY_MARKER,))
    if current is not None:
        return current

    common.prepare_destination(destination, MARKER, PROG, __version__,
                               options.force, console, BODY,
                               legacy=(LEGACY_MARKER,), noun="deck")
    pptx_path = os.path.join(destination, "source.pptx")
    if legacy:
        common.soffice_convert(source, pptx_path, "pptx",
                               find_soffice(options.soffice), console, PROG,
                               convert_timeout(options))
    else:
        shutil.copy2(source, pptx_path)

    try:
        presentation = Presentation(pptx_path)
    except Exception as error:                           # noqa: BLE001
        raise SourceError(f"{source}: cannot parse: {error}", EXIT_PARSE) from error

    gaps = common.Gaps()
    slides = read_slides(presentation, console, gaps,
                         common.ceiling(options, "max_slides", MAX_SLIDES))
    assets = write_tree(destination, source, pptx_path, presentation, slides,
                        gaps, console)
    manifest = write_manifest(destination, source, presentation, slides, assets,
                              gaps, options.redact, console,
                              converted=legacy)
    # Only a deck LibreOffice converted is rewritten, and after the manifest,
    # whose figures come from the Presentation already in memory.  A native
    # deck is carried as the input's own bytes: re-zipping it made a copy
    # whose digest disagreed with source.sha256, and whose bytes followed
    # the running interpreter's zlib.
    if legacy:
        rewrite_package(pptx_path, options.redact, console)
    notes = sum(1 for slide in slides if slide["notes"])
    console.info(f"  {len(slides)} slides, {notes} with speaker notes, "
                 f"{len(assets)} assets, {len(gaps)} "
                 f"{'gap' if len(gaps) == 1 else 'gaps'}")
    for row in gaps:
        console.detail(f"gap: {row['unit']} {row['object']!r} "
                       f"{row['access']}: {row['error'] or row['kind']}")
    return {
        "source": source,
        "destination": destination,
        "slides": len(slides),
        "slides_with_notes": notes,
        "assets": len(assets),
        "gaps": len(gaps),
        "sha256": manifest["source"]["sha256"],
    }


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------













def main(argv=None):
    return common.run(PROG, __version__, ENV_PREFIX, __doc__, "<deck>",
                      extract_one, requires=(("pptx", "python-pptx"),),
                      values=("soffice", ("convert_timeout", "SECONDS"),
                              ("max_slides", "N")), json_key="decks", argv=argv)


if __name__ == "__main__":
    sys.exit(main())
