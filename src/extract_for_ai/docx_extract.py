#!/usr/bin/env python3
"""Render a Word document into a file tree an AI agent can read.

Usage:
  docx-extract [options] <document>...
  docx-extract -h | --help
  docx-extract -V | --version

Arguments:
  <document>                A .docx or .dotx file.  Legacy binary .doc is
                            converted to .docx with LibreOffice first.

Options:
  -o, --output DIR          Parent directory for the per-document output
                            trees.  [default: the directory holding
                            <document>]
  -f, --force               Replace an existing output tree not written by
                            this tool.
      --no-force            Refuse to touch such a tree.  [default]
  -n, --dry-run             Report what would be written; write nothing.
      --no-dry-run          Write.  [default]
  -r, --redact              Omit person-naming document metadata (author,
                            last-modified-by) from manifest.json.  [default]
      --no-redact           Keep it.  The names stay recoverable from the
                            source document either way.
      --keep-toc            Keep the generated table of contents.
      --no-keep-toc         Drop it; the headings already index the tree.
                            [default]
      --strict              Exit 5 when the run recorded any gap.
      --no-strict           A gap does not change the exit code.  [default]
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
      --soffice PATH        LibreOffice binary used for .doc conversion.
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
  many <document> arguments and each gets its own tree, named for the document, so an
  option naming a single destination could not express the ordinary case.

Environment:
  Every option above has a DOCX_EXTRACT_<OPTION> counterpart, uppercased with
  dashes as underscores (DOCX_EXTRACT_OUTPUT, DOCX_EXTRACT_SOFFICE, ...).
  Precedence: command line, environment, configuration file, built-in default.
  DOCX_EXTRACT_CONFIG and DOCX_EXTRACT_CONFIG_STOP are --config and
  --config-stop.

Configuration files:
  Read least specific first; each overrides only the keys it sets.

    /etc/docx-extract.conf
    <dir>/docx-extract/config.toml
    <dir>/docx-extract/conf.d/*.toml
        for each <dir> in $XDG_CONFIG_DIRS, the first entry last
        [default: /etc/xdg]
    ~/.docx-extract.toml
    $XDG_CONFIG_HOME/docx-extract/config.toml
    $XDG_CONFIG_HOME/docx-extract/conf.d/*.toml
        [default: ~/.config]
    .docx-extract.toml in the working directory and each parent the
        walk reaches, the nearest last

  Each file is TOML, keyed by the option names with underscores:

    soffice = "/opt/libreoffice/program/soffice"
    keep_toc = true

  A flag takes true or false, a path a string, and every other option a string
  or an integer.  A relative path is taken from the directory of the file that
  sets it.  An unknown key, or a value of the wrong type, is exit 2 naming the
  file.  ~ is $HOME when it is set.

  --config FILE, or DOCX_EXTRACT_CONFIG, replaces the whole stack rather than
  adding to it: the named file is the entire configuration, unlike git's -c.
  Either is named on stderr whenever it takes effect.

  --config-stop MODE, or DOCX_EXTRACT_CONFIG_STOP, bounds the walk for project
  files: a comma-separated set, stopping at the first reached.  ownership
  stops below a directory someone else could write; mount below a change of
  filesystem; project at a .git or .hg; group at a .docx-extract-root
  sentinel, or as project where there is none; home at $HOME; depth:N N levels
  up; root nowhere, and only alone.  config_stop cannot be set from a file,
  and one there is ignored with a warning.  A Windows interpreter cannot check
  ownership, and says so whenever a project file is read.

  -v names each file as it is read; --json lists them under "config".

Exit codes:
  0  success                      2  usage error
  1  general failure              3  LibreOffice conversion failed
                                  4  a document could not be parsed
                                  5  gaps were recorded, under --strict

Output tree, one directory per document:

  <slug>/
    source.docx        the parsed artifact (converted, when input was .doc)
    document.md        whole-document linear text: the file to read first
    manifest.json      provenance, core properties, section index, asset map
    section/NNN.md     one top-level section, retrieval sized
    section/NNN.json   blocks, styles, list levels, links, asset references
    asset/*.png|.emf   extracted pictures, named by originating section
    asset/*.pdf|...    embedded attachments recovered to their native form
    asset/*.csv        tables as data, not pictures of data

Word buries two things that plain text extraction drops on the floor, and
recovering them is most of what this tool is for.  An embedded attachment is
stored as an OLE compound file whose visible form on the page is an icon; the
payload is pulled out whole and written to asset/ under the filename Word
recorded for it.  A table is stored as a grid; it is written to asset/ as CSV
as well as rendered inline, so a reader can compute with the figures instead
of squinting at a picture of them.

The tree is wholly derived.  Each run reseeds it from the source, so hand
edits inside it do not survive.
"""

import csv
import datetime as dt
import json
import os
import re
import shutil
import struct
import sys
import zipfile


# The format version only.  This tool still carries its own Console, option
# plumbing and per-document loop; consolidating those is a later phase.
from . import __version__
from . import common
from .common import SourceError


PROG = "docx-extract"
ENV_PREFIX = "DOCX_EXTRACT_"
MARKER = ".docx-extract"
BODY = "document.md"

# What this tool reads without a converter.
NATIVE = (".docx", ".dotx")

# What this tool reads by converting it first.  Declared beside NATIVE
# because the dispatcher builds its extension table off the tools rather
# than off a list of its own: a second list is a list that drifts, and the
# failure it produces is a file reported as unreadable by a command that
# holds the tool which reads it.
LEGACY = (".doc",)
EMU_PER_INCH = 914400

EXIT_CONVERT = common.EXIT_CONVERT
EXIT_PARSE = common.EXIT_PARSE



# Explicit Clark notation rather than python-docx's qn(), because the VML and
# Office namespaces that carry embedded objects are not in every version of
# its prefix map, and a missing prefix fails as a silent no-match.
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
V = "{urn:schemas-microsoft-com:vml}"
O = "{urn:schemas-microsoft-com:office:office}"












def iso(value):
    if isinstance(value, dt.datetime):
        return value.replace(microsecond=0).isoformat()
    return value


def collapse(text):
    """Word emits soft hyphens, non-breaking spaces and stray tabs that read
    as corruption once the formatting is gone."""
    text = text.replace("­", "").replace(" ", " ").replace("\t", " ")
    return re.sub(r"[ ]{2,}", " ", text).strip()


# --------------------------------------------------------------------------
# Legacy .doc conversion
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
        "no LibreOffice found, and legacy .doc cannot be read without it; "
        "install it or pass --soffice PATH (env DOCX_EXTRACT_SOFFICE)",
        EXIT_CONVERT,
    )








# --------------------------------------------------------------------------
# Embedded objects
# --------------------------------------------------------------------------
#
# An attachment in a Word document is an OLE object: a compound file stored as
# word/embeddings/oleObjectN.bin, drawn on the page as an icon.  The icon is
# what plain extraction sees, and it is worthless.  What matters is the
# payload, which sits in one of a handful of streams depending on which
# application owns the object.

CFB_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

# ProgID prefix to file extension.  Longest match wins, so the versioned
# ProgIDs (Excel.Sheet.12, AcroExch.Document.DC) fall through to their family.
PROGID_EXTENSION = (
    ("AcroExch.Document", ".pdf"),
    ("Excel.SheetBinaryMacroEnabled", ".xlsb"),
    ("Excel.SheetMacroEnabled", ".xlsm"),
    ("Excel.Sheet", ".xls"),
    ("Excel.Chart", ".xls"),
    ("Word.DocumentMacroEnabled", ".docm"),
    ("Word.Document", ".doc"),
    ("Word.OpenDocumentText", ".odt"),
    ("PowerPoint.ShowMacroEnabled", ".pptm"),
    ("PowerPoint.Show", ".ppt"),
    ("Visio.Drawing", ".vsd"),
    ("Outlook.FileAttach", ".msg"),
    ("MailMsgAtt", ".msg"),
    ("Package", ""),                 # filename comes out of Ole10Native
    ("Packager Shell Object", ""),
)

# Stream name to extension, for a compound file whose CompObj is missing or
# unhelpful.  Checked in order.
STREAM_EXTENSION = (
    ("Workbook", ".xls"),
    ("Book", ".xls"),
    ("WordDocument", ".doc"),
    ("PowerPoint Document", ".ppt"),
    ("VisioDocument", ".vsd"),
)

MAGIC_EXTENSION = (
    (b"%PDF", ".pdf"),
    (b"PK\x03\x04", ".zip"),
    (b"\x89PNG", ".png"),
    (b"\xff\xd8\xff", ".jpg"),
    (b"{\\rtf", ".rtf"),
)

FILENAME_IN_PREVIEW = re.compile(
    r"[\w][\w \-.,()&']{0,80}\.(?:pdf|docx?|xlsx?|xlsm|pptx?|msg|txt|csv|"
    r"vsdx?|zip|rtf|eml|htm|html)",
    re.IGNORECASE,
)


def progid_of(ole):
    """The owning application, from the \\x01CompObj stream.

    The stream is a fixed header followed by length-prefixed ANSI strings:
    user type, clipboard format, ProgID.  Rather than trust those lengths,
    which vary between writers, take the printable runs and keep the last one
    shaped like a ProgID."""
    if not ole.exists("\x01CompObj"):
        return None
    raw = ole.openstream("\x01CompObj").read()
    candidates = [
        piece.decode("latin-1")
        for piece in re.findall(rb"[\x20-\x7e]{4,}", raw)
    ]
    for text in reversed(candidates):
        if "." in text and " " not in text:
            return text
    return candidates[-1] if candidates else None


def parse_ole10native(blob):
    """Unwrap the generic packager stream, which carries the original file
    name alongside its bytes.  Returns (filename, payload) or (None, None)
    when the layout does not hold; a malformed package is worth reporting,
    not worth crashing over."""
    try:
        cursor = 4                                    # total size, unreliable
        (flags,) = struct.unpack_from("<H", blob, cursor)
        cursor += 2
        for _ in range(2):                            # label, then full path
            end = blob.index(b"\x00", cursor)
            text = blob[cursor:end]
            cursor = end + 1
            name = text.decode("latin-1")
        cursor += 2                                   # flags2
        (temp_length,) = struct.unpack_from("<I", blob, cursor)
        cursor += 4 + temp_length                     # temp path, discarded
        (size,) = struct.unpack_from("<I", blob, cursor)
        cursor += 4
        payload = blob[cursor:cursor + size]
    except (ValueError, struct.error):
        return None, None
    if not payload:
        return None, None
    return os.path.basename(name.replace("\\", "/")) or None, payload


def extension_for(progid, streams, payload):
    for prefix, extension in PROGID_EXTENSION:
        if progid and progid.startswith(prefix) and extension:
            return extension
    for magic, extension in MAGIC_EXTENSION:
        if payload.startswith(magic):
            return extension
    for stream, extension in STREAM_EXTENSION:
        if stream in streams:
            return extension
    return ".bin"


def label_from_preview(blob):
    """Best effort at the attachment's original name, read off the icon.

    Word draws the icon as a metafile whose caption is the file name, stored
    as UTF-16.  There is no supported way to ask for that name, and when the
    guess is wrong the cost is a slightly worse asset filename."""
    if not blob:
        return None
    for encoding in ("utf-16-le", "latin-1"):
        text = blob.decode(encoding, errors="ignore")
        found = FILENAME_IN_PREVIEW.findall(text)
        if found:
            # The caption is drawn wrapped, so "Tables by Schema.pdf" appears
            # as the fragment "Schema.pdf" before it appears whole. Every
            # fragment is a suffix of the real name, so the longest wins.
            return max(found, key=len).strip()
    return None


def recover_embedding(blob, preview=None):
    """Pull the real file out of an embedded OLE object.

    Returns a record describing what was found and, when recovery worked, the
    bytes to write.  Newer Office embeds an OOXML file directly rather than
    wrapping it, so a part that is not a compound file is passed through."""
    import olefile

    record = {"container": None, "progid": None, "streams": [],
              "filename": None, "payload": None, "note": None}

    if not blob.startswith(CFB_MAGIC):
        record["container"] = "raw"
        record["payload"] = blob
        for magic, extension in MAGIC_EXTENSION:
            if blob.startswith(magic):
                record["filename"] = "attachment" + extension
                break
        return record

    record["container"] = "ole"
    ole = olefile.OleFileIO(blob)
    try:
        record["streams"] = ["/".join(entry) for entry in ole.listdir()]
        record["progid"] = progid_of(ole)

        if ole.exists("\x01Ole10Native"):
            name, payload = parse_ole10native(ole.openstream("\x01Ole10Native").read())
            if payload:
                record["filename"] = name
                record["payload"] = payload
                return record
            record["note"] = "packager stream present but could not be parsed"

        for stream in ("CONTENTS", "Package"):
            if ole.exists(stream):
                record["payload"] = ole.openstream(stream).read()
                break
        else:
            record["note"] = (
                "no payload stream; the object is a live link or an "
                "application-private format"
            )
            return record
    finally:
        ole.close()

    name = label_from_preview(preview)
    extension = extension_for(record["progid"], record["streams"], record["payload"])
    if name and (not extension or name.lower().endswith(extension)):
        record["filename"] = name
    else:
        record["filename"] = (os.path.splitext(name)[0] if name else "attachment") + extension
    return record


# --------------------------------------------------------------------------
# Body walking
# --------------------------------------------------------------------------

HEADING_STYLE = re.compile(r"^heading ?(\d)$", re.IGNORECASE)
TOC_STYLE = re.compile(r"^toc ?\d$", re.IGNORECASE)


class SectionContext:
    """Per-section accumulator: asset counters and the bytes still to write."""

    def __init__(self, number, gaps=None):
        self.number = number
        self.counters = {}
        self.csv_assets = []
        self.blob_assets = []
        self.notes = []
        # The tool has always known what it dropped and has always written
        # it down -- as a sentence, in this list, which no reader of another
        # tool's tree would know to look for.  `lost` records the same thing
        # in the shared shape at the same moment, so the two cannot drift.
        self.gaps = gaps if gaps is not None else common.Gaps()

    def lost(self, obj, access, detail, error=None):
        """One thing this section does not hold, as a note and as a row."""
        self.notes.append("section %d: %s" % (self.number, detail))
        where = common.unit("section", self.number)
        if error is None:
            self.gaps.declare(where, obj, access, detail, scope="section")
        else:
            self.gaps.record(where, obj, access, error, scope="section")

    def next(self, kind):
        self.counters[kind] = self.counters.get(kind, 0) + 1
        return self.counters[kind]

    def name(self, kind, extension):
        return f"{self.number:03d}-{kind}-{self.next(kind):02d}{extension}"

    def mark(self):
        return (len(self.csv_assets), len(self.blob_assets), len(self.notes),
                dict(self.counters), len(self.gaps.rows))

    def rollback(self, mark):
        """Undo the assets a paragraph registered, for a paragraph that turns
        out to be discarded.  A contents entry can carry a copy of the very
        attachment the body already holds, and writing it twice under two
        names would be worse than not writing it."""
        csv_count, blob_count, note_count, counters, gap_count = mark
        del self.csv_assets[csv_count:]
        del self.blob_assets[blob_count:]
        del self.notes[note_count:]
        del self.gaps.rows[gap_count:]
        self.counters = counters


class Numbering:
    """numId to list format, so a bullet renders as a bullet and an ordered
    list renders as one.  Word keeps the two a full indirection apart."""

    def __init__(self, document):
        self.formats = {}
        try:
            root = document.part.numbering_part.element
        except (AttributeError, KeyError, ValueError, NotImplementedError):
            # A document with no list in it has no numbering part, and
            # python-docx answers that by trying to build one and giving up.
            return
        abstract = {}
        for node in root.findall(W + "abstractNum"):
            levels = {}
            for level in node.findall(W + "lvl"):
                fmt = level.find(W + "numFmt")
                levels[level.get(W + "ilvl")] = (
                    fmt.get(W + "val") if fmt is not None else None
                )
            abstract[node.get(W + "abstractNumId")] = levels
        for node in root.findall(W + "num"):
            link = node.find(W + "abstractNumId")
            if link is not None:
                self.formats[node.get(W + "numId")] = abstract.get(
                    link.get(W + "val"), {}
                )

    def format_of(self, num_id, level):
        return self.formats.get(num_id, {}).get(str(level))


def style_names(document):
    """styleId to display name.  The body references the id; every rule worth
    writing is about the name."""
    names = {}
    for node in document.styles.element.findall(W + "style"):
        label = node.find(W + "name")
        if label is not None:
            names[node.get(W + "styleId")] = label.get(W + "val")
    return names


def run_marks(run):
    rpr = run.find(W + "rPr")
    if rpr is None:
        return set()
    marks = set()
    for tag, mark in (("b", "bold"), ("i", "italic"), ("strike", "strike")):
        node = rpr.find(W + tag)
        if node is not None and node.get(W + "val") not in ("0", "false", "none"):
            marks.add(mark)
    vertical = rpr.find(W + "vertAlign")
    if vertical is not None:
        marks.add(vertical.get(W + "val"))
    style = rpr.find(W + "rStyle")
    if style is not None and "code" in (style.get(W + "val") or "").lower():
        marks.add("code")
    return marks


def decorate(text, marks):
    """Wrap the trimmed text and put the surrounding space back, because
    `** bold **` is not bold in any markdown renderer."""
    body = text.strip()
    if not body or not marks:
        return text
    left = text[:len(text) - len(text.lstrip())]
    right = text[len(text.rstrip()):]
    if "code" in marks:
        body = f"`{body}`"
    elif "bold" in marks and "italic" in marks:
        body = f"***{body}***"
    elif "bold" in marks:
        body = f"**{body}**"
    elif "italic" in marks:
        body = f"*{body}*"
    if "superscript" in marks:
        body = f"<sup>{body}</sup>"
    elif "subscript" in marks:
        body = f"<sub>{body}</sub>"
    return left + body + right


def part_for(part, rid):
    try:
        return part.related_parts[rid]
    except (KeyError, AttributeError):
        return None


def capture_image(part, rid, context, alt=None):
    """Write the picture out and describe it.  A missing relationship means a
    linked image: the document points at a file that was never in it."""
    image = part_for(part, rid)
    if image is None:
        context.lost("image", "bytes",
                     "linked image, no bytes in the file")
        return None
    extension = "." + getattr(image, "ext", None) if getattr(image, "ext", None) \
        else os.path.splitext(str(image.partname))[1] or ".bin"
    name = context.name("img", extension)
    context.blob_assets.append((name, image.blob))
    return {"asset": name, "alt": alt or None,
            "content_type": getattr(image, "content_type", None),
            "size_bytes": len(image.blob)}


def capture_object(part, node, context):
    """Recover an embedded attachment, using its icon only to guess a name."""
    ole = node.find(O + "OLEObject")
    if ole is None:
        return None
    embedded = part_for(part, ole.get(R + "id"))
    if embedded is None:
        context.lost(ole.get("ProgID") or "embedded object", "bytes",
                     "embedded object is a link, not a copy")
        return {"progid": ole.get("ProgID"), "note": "linked object, no bytes in the file"}

    preview = None
    image = node.find(V + "shape/" + V + "imagedata")
    if image is not None:
        icon = part_for(part, image.get(R + "id"))
        preview = icon.blob if icon is not None else None

    found = recover_embedding(embedded.blob, preview)
    record = {"progid": found["progid"] or ole.get("ProgID"),
              "container": found["container"], "streams": found["streams"],
              "original_name": found["filename"]}
    if found["payload"] is None:
        record["note"] = found["note"] or "no payload recovered"
        context.lost(record["progid"] or "embedded object", "payload",
                     "attachment %r not recovered (%s)"
                     % (record["progid"], record["note"]))
        return record

    stem, extension = os.path.splitext(found["filename"] or "attachment.bin")
    name = context.name("embed", extension or ".bin")
    context.blob_assets.append((name, found["payload"]))
    record["asset"] = name
    record["size_bytes"] = len(found["payload"])
    if found["note"]:
        record["note"] = found["note"]
    return record


def inline(container, part, context, links, images, objects):
    """Markdown and plain text for the runs under one paragraph or hyperlink.

    Word does not nest a line break inside a run's text; w:br is a sibling,
    and joining the w:t values alone welds two lines into one."""
    marked, plain = [], []
    for node in container:
        tag = node.tag
        if tag == W + "hyperlink":
            inner_marked, inner_plain = inline(node, part, context, links,
                                               images, objects)
            target = node.get(R + "id")
            anchor = node.get(W + "anchor")
            if target:
                relationship = part.rels.get(target)
                url = relationship.target_ref if relationship is not None else None
                links.append({"text": inner_plain, "url": url})
                marked.append(f"[{inner_marked}]({url})" if url else inner_marked)
            else:
                # An internal jump. The heading it points at is in this same
                # tree, so the link is noise; keep the record, drop the markup.
                links.append({"text": inner_plain, "anchor": anchor})
                marked.append(inner_marked)
            plain.append(inner_plain)
            continue
        if tag != W + "r":
            continue

        marks = run_marks(node)
        for child in node:
            if child.tag == W + "t":
                text = child.text or ""
                marked.append(decorate(text, marks))
                plain.append(text)
            elif child.tag in (W + "br", W + "cr"):
                marked.append("\n")
                plain.append("\n")
            elif child.tag == W + "tab":
                marked.append(" ")
                plain.append(" ")
            elif child.tag == W + "noBreakHyphen":
                marked.append("-")
                plain.append("-")
            elif child.tag == W + "drawing":
                for blip in child.iter(A + "blip"):
                    # Only the author's own description. Word's generated
                    # shape names ("Picture 2137606216") are worse than
                    # nothing as alt text.
                    description = None
                    for prop in child.iter():
                        if prop.tag.endswith("}docPr"):
                            description = prop.get("descr")
                            break
                    picture = capture_image(part, blip.get(R + "embed"), context,
                                            description)
                    if picture:
                        images.append(picture)
                        marked.append(
                            f"\n\n![{picture['alt'] or 'figure'}]"
                            f"(../asset/{picture['asset']})\n\n"
                        )
            elif child.tag == W + "object":
                found = capture_object(part, child, context)
                if found:
                    objects.append(found)
                    if found.get("asset"):
                        label = found.get("original_name") or found["asset"]
                        marked.append(
                            f"\n\n**Embedded attachment:** "
                            f"[{label}](../asset/{found['asset']})\n\n"
                        )
                    else:
                        marked.append(
                            f"\n\n**Embedded attachment**, {found.get('progid')}, "
                            f"not recovered.\n\n"
                        )
            elif child.tag == W + "pict":
                image = child.find(V + "shape/" + V + "imagedata")
                if image is not None:
                    picture = capture_image(part, image.get(R + "id"), context)
                    if picture:
                        images.append(picture)
                        marked.append(f"\n\n![figure](../asset/{picture['asset']})\n\n")
    return "".join(marked), "".join(plain)


def paragraph_record(node, part, context, styles, numbering):
    style_id = None
    properties = node.find(W + "pPr")
    if properties is not None:
        style = properties.find(W + "pStyle")
        if style is not None:
            style_id = style.get(W + "val")
    style_name = styles.get(style_id, style_id or "Normal")

    links, images, objects = [], [], []
    marked, plain = inline(node, part, context, links, images, objects)
    text = collapse(plain)

    record = {"kind": "paragraph", "style": style_name, "text": text,
              "links": links}
    if images:
        record["images"] = images
    if objects:
        record["objects"] = objects

    heading = HEADING_STYLE.match(style_name or "")
    if heading and text:
        record["kind"] = "heading"
        record["level"] = int(heading.group(1))
        record["markdown"] = "#" * record["level"] + " " + text
        return record

    if TOC_STYLE.match(style_name or "") or _is_toc_field(node):
        record["kind"] = "toc"
        record["markdown"] = ""
        return record

    listing = properties.find(W + "numPr") if properties is not None else None
    if listing is not None and text:
        level_node = listing.find(W + "ilvl")
        num_node = listing.find(W + "numId")
        level = int(level_node.get(W + "val")) if level_node is not None else 0
        num_id = num_node.get(W + "val") if num_node is not None else None
        fmt = numbering.format_of(num_id, level)
        record["list"] = {"level": level, "format": fmt or "bullet"}
        bullet = "- " if (fmt in (None, "bullet")) else "1. "
        record["markdown"] = "  " * level + bullet + marked.strip()
        return record

    if style_name in ("Quote", "Intense Quote") and text:
        record["markdown"] = "> " + marked.strip()
        return record

    record["markdown"] = marked.strip()
    return record


def _is_toc_field(node):
    for instruction in node.iter(W + "instrText"):
        if instruction.text and instruction.text.strip().upper().startswith("TOC"):
            return True
    return False


def cell_text(cell, part, context):
    pieces = []
    for child in cell:
        if child.tag == W + "p":
            _, plain = inline(child, part, context, [], [], [])
            pieces.append(collapse(plain))
        elif child.tag == W + "tbl":
            pieces.append("[nested table]")
    return "\n".join(piece for piece in pieces if piece)


def table_record(node, part, context, caption=None):
    """A table becomes both a rendering and a data file.  The CSV is the point:
    a markdown grid is for reading, and nobody sums a column by reading it."""
    rows = []
    for row in node.findall(W + "tr"):
        rows.append([cell_text(cell, part, context)
                     for cell in row.findall(W + "tc")])
    if not rows:
        return None

    width = max(len(row) for row in rows)
    rows = [row + [""] * (width - len(row)) for row in rows]

    name = context.name("table", ".csv")
    context.csv_assets.append((name, rows))

    header, body = rows[0], rows[1:]
    lines = ["| " + " | ".join(common.md_escape_cell(cell) for cell in header) + " |",
             "|" + "---|" * width]
    for row in body:
        lines.append("| " + " | ".join(common.md_escape_cell(cell) for cell in row) + " |")
    lines.append("")
    lines.append(f"[{name}](../asset/{name})")

    return {"kind": "table", "asset": name, "rows": len(rows), "columns": width,
            "caption": caption, "data": rows, "markdown": "\n".join(lines)}


def has_text(node):
    return any(child.text and child.text.strip() for child in node.iter(W + "t"))


def heading_level_of(node, styles):
    properties = node.find(W + "pPr")
    if properties is None:
        return None
    style = properties.find(W + "pStyle")
    if style is None:
        return None
    match = HEADING_STYLE.match(styles.get(style.get(W + "val"), "") or "")
    return int(match.group(1)) if match else None


def read_sections(document, keep_toc, console, gaps):
    """Split the body at every Heading 1.

    Whatever precedes the first one — title block, revision history, the
    generated contents — becomes section 000, so nothing is silently lost."""
    styles = style_names(document)
    numbering = Numbering(document)
    part = document.part

    context = SectionContext(0, gaps)
    sections = [{"number": 0, "title": "Front matter", "blocks": [],
                 "context": context}]
    dropped = 0

    for node in document.element.body:
        if node.tag == W + "p":
            # Word uses an empty Heading 1 as a page-break spacer. Starting a
            # section on one produces a titleless, contentless directory entry.
            if heading_level_of(node, styles) == 1 and has_text(node):
                context = SectionContext(len(sections), gaps)
                sections.append({"number": context.number, "title": None,
                                 "blocks": [], "context": context})
            mark = context.mark()
            record = paragraph_record(node, part, context, styles, numbering)
            if record["kind"] == "toc":
                dropped += 1
                if not keep_toc:
                    context.rollback(mark)
                    continue
                record["markdown"] = record["text"]
            if record["kind"] == "heading" and record["level"] == 1:
                sections[-1]["title"] = record["text"]
            if record["kind"] != "heading" and not record["markdown"] \
                    and not record.get("images") and not record.get("objects"):
                continue
            sections[-1]["blocks"].append(record)

        elif node.tag == W + "tbl":
            record = table_record(node, part, context)
            if record:
                sections[-1]["blocks"].append(record)

    if dropped:
        console.detail(
            f"{dropped} contents entries "
            + ("kept" if keep_toc else "dropped; the headings index the tree")
        )
    if not sections[0]["blocks"]:
        sections.pop(0)
    return sections, dropped


def read_notes(docx_path):
    """Footnotes, endnotes and comments, which live in their own parts and
    never appear in a naive body walk."""
    import xml.etree.ElementTree as ET

    out = {"footnotes": [], "endnotes": [], "comments": []}
    wanted = {"word/footnotes.xml": ("footnotes", W + "footnote"),
              "word/endnotes.xml": ("endnotes", W + "endnote"),
              "word/comments.xml": ("comments", W + "comment")}
    with zipfile.ZipFile(docx_path) as archive:
        present = set(archive.namelist())
        for name, (key, tag) in wanted.items():
            if name not in present:
                continue
            root = ET.fromstring(archive.read(name))
            for node in root.findall(tag):
                identifier = node.get(W + "id")
                kind = node.get(W + "type")
                if kind in ("separator", "continuationSeparator"):
                    continue
                text = collapse(" ".join(t.text or "" for t in node.iter(W + "t")))
                if not text:
                    continue
                entry = {"id": identifier, "text": text}
                if key == "comments":
                    entry["date"] = node.get(W + "date")
                out[key].append(entry)
    return out


def read_headers(document):
    seen, out = set(), []
    for section in document.sections:
        for label, frame in (("header", section.header), ("footer", section.footer)):
            for paragraph in frame.paragraphs:
                text = collapse(paragraph.text)
                if text and (label, text) not in seen:
                    seen.add((label, text))
                    out.append({"kind": label, "text": text})
    return out


def section_markdown(section, standalone):
    lines = []
    blocks = section["blocks"]
    # A section that opens with its own Heading 1 already carries a title.
    # Only the front matter, which opens with whatever the title page held,
    # needs one supplied.
    if standalone and not (blocks and blocks[0]["kind"] == "heading"
                           and blocks[0].get("level") == 1):
        lines.append(f"# {section['title'] or 'Section ' + str(section['number'])}")
        lines.append("")
    for block in blocks:
        text = block.get("markdown", "")
        if text:
            lines.append(text)
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


# --------------------------------------------------------------------------
# Writing the tree
# --------------------------------------------------------------------------

PERSON_FIELDS = ("author", "last_modified_by")

CORE_FIELDS = ("title", "subject", "category", "keywords", "comments",
               "created", "modified", "last_printed", "revision", "version",
               "content_status", "identifier", "language")


def core_properties(document, package, redact, console):
    if not common.carries_core_properties(package):
        # The document carries no core-properties part.  The library will
        # invent one, stamped with the clock, if asked; a manifest saying a
        # document was modified at the moment it was read is worse than one
        # that says nothing about it.
        console.detail("the document carries no core properties")
        return {}
    properties = document.core_properties
    out = {}
    for field in CORE_FIELDS:
        value = iso(getattr(properties, field, None))
        if value not in (None, "", 0):
            out[field] = value
    if redact:
        console.detail("withholding author names from the manifest")
    else:
        for field in PERSON_FIELDS:
            value = getattr(properties, field, None)
            if value:
                out[field] = value
    return out


def write_tree(destination, source, docx_path, document, sections, notes,
               headers, gaps, console):
    os.makedirs(os.path.join(destination, "section"), exist_ok=True)
    asset_dir = os.path.join(destination, "asset")
    os.makedirs(asset_dir, exist_ok=True)

    if os.path.abspath(docx_path) != os.path.abspath(
            os.path.join(destination, "source.docx")):
        shutil.copy2(docx_path, os.path.join(destination, "source.docx"))

    assets = []
    for section in sections:
        context = section["context"]
        for name, rows in context.csv_assets:
            with open(os.path.join(asset_dir, name), "w", newline="",
                      encoding="utf-8") as handle:
                # LF, not the RFC 4180 CRLF: every consumer of this tree is a
                # Unix-shaped reader, and CRLF churns in version control.
                csv.writer(handle, lineterminator="\n").writerows(rows)
            assets.append({"asset": name, "section": section["number"],
                           "kind": "data"})
        for name, blob in context.blob_assets:
            with open(os.path.join(asset_dir, name), "wb") as handle:
                handle.write(blob)
            kind = "image" if "-img-" in name else "attachment"
            assets.append({"asset": name, "section": section["number"],
                           "kind": kind})
            gaps.uninterpreted(
                common.unit("section", section["number"]), name,
                "an image; its content is not in the body" if kind == "image"
                else "an embedded object; its content is not in the body",
                scope="section")

    title = document.core_properties.title or os.path.basename(source)
    body = [f"# {title}", "",
            f"Source: `{os.path.basename(source)}` — {len(sections)} sections. "
            "Derived by docx-extract; do not hand edit.", ""]
    for section in sections:
        body.append(section_markdown(section, standalone=False))
        body.append("")

    if notes["footnotes"] or notes["endnotes"]:
        body.append("## Notes")
        body.append("")
        for key, label in (("footnotes", "Footnote"), ("endnotes", "Endnote")):
            for note in notes[key]:
                body.append(f"{label} {note['id']}: {note['text']}")
                body.append("")
    if notes["comments"]:
        body.append("## Review comments")
        body.append("")
        for note in notes["comments"]:
            body.append(f"Comment {note['id']}: {note['text']}")
            body.append("")

    text = "\n".join(body).rstrip() + "\n"
    # Asset links are written relative to section/, which is where most of
    # them are read from; document.md sits one level up.
    text = text.replace("](../asset/", "](asset/")
    with open(os.path.join(destination, "document.md"), "w", encoding="utf-8",
              newline="\n") as handle:
        handle.write(text)

    for section in sections:
        stem = f"{section['number']:03d}"
        with open(os.path.join(destination, "section", f"{stem}.md"), "w",
                  encoding="utf-8", newline="\n") as handle:
            handle.write(section_markdown(section, standalone=True))
        payload = {"number": section["number"], "title": section["title"],
                   "blocks": section["blocks"],
                   "notes": section["context"].notes}
        with open(os.path.join(destination, "section", f"{stem}.json"), "w",
                  encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
    return assets


def write_manifest(destination, source, document, sections, notes, headers,
                   assets, dropped_toc, redact, console, gaps,
                   converted=None):
    external = []
    for section in sections:
        for block in section["blocks"]:
            for link in block.get("links", []):
                if link.get("url"):
                    external.append({"section": section["number"], **link})

    manifest = common.manifest_core(PROG, __version__, source, NATIVE, gaps,
                                    BODY, converted=converted)
    entries = [
        {
            "number": section["number"],
            "title": section["title"],
            "blocks": len(section["blocks"]),
            "tables": sum(1 for b in section["blocks"]
                          if b["kind"] == "table"),
            "markdown": f"section/{section['number']:03d}.md",
            "json": f"section/{section['number']:03d}.json",
            "assets": [a["asset"] for a in assets
                       if a["section"] == section["number"]],
        }
        for section in sections
    ]
    characters = common.measure_units(destination, entries)
    manifest.update({
        "document": {
            "characters": characters,
            "section_count": len(sections),
            "contents_entries_dropped": dropped_toc,
            "footnotes": len(notes["footnotes"]),
            "endnotes": len(notes["endnotes"]),
            "comments": len(notes["comments"]),
            "headers_and_footers": headers,
            "core_properties": core_properties(
                document, os.path.join(destination, "source.docx"),
                redact, console),
        },
        "sections": entries,
        "assets": assets,
        "external_links": external,
    })
    with open(os.path.join(destination, "manifest.json"), "w",
              encoding="utf-8", newline="\n") as handle:
        json.dump(manifest, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    return manifest




def extract_one(source, options, console):
    from docx import Document

    if not os.path.isfile(source):
        raise SourceError(f"{source}: no such file")
    extension = os.path.splitext(source)[1].lower()
    if extension not in (".doc", ".docx", ".dotx"):
        raise SourceError(f"{source}: not a Word file", common.EXIT_USAGE)
    # The bytes choose the reader where they and the extension disagree, and
    # an encrypted package is refused here rather than converted.
    container = common.office_container(source, "document",
                                        ("WordDocument",))
    legacy = (container == "legacy"
              or (container is None and extension == ".doc"))

    parent = options.output or os.path.dirname(os.path.abspath(source))
    slug = common.slugify(os.path.splitext(os.path.basename(source))[0])
    destination = os.path.join(parent, slug)
    console.info(f"{os.path.basename(source)} -> {destination}")

    if options.dry_run:
        console.info("  dry run: nothing written")
        return {"source": source, "destination": destination, "dry_run": True}

    current = common.current_tree(source, destination, MARKER, PROG,
                                  __version__, options, console)
    if current is not None:
        return current

    common.prepare_destination(destination, MARKER, PROG, __version__,
                               options.force, console, BODY)
    docx_path = os.path.join(destination, "source.docx")
    if legacy:
        common.soffice_convert(source, docx_path, "docx",
                               find_soffice(options.soffice), console, PROG,
                               convert_timeout(options))
    else:
        shutil.copy2(source, docx_path)

    try:
        document = Document(docx_path)
    except Exception as error:                           # noqa: BLE001
        raise SourceError(f"{source}: cannot parse: {error}",
                            EXIT_PARSE) from error

    gaps = common.Gaps()
    sections, dropped = read_sections(document, options.keep_toc, console,
                                      gaps)
    notes = read_notes(docx_path)
    headers = read_headers(document)
    assets = write_tree(destination, source, docx_path, document, sections,
                        notes, headers, gaps, console)
    manifest = write_manifest(destination, source, document, sections, notes,
                              headers, assets, dropped, options.redact,
                              console, gaps, converted=legacy)

    tables = sum(1 for a in assets if a["kind"] == "data")
    attachments = sum(1 for a in assets if a["kind"] == "attachment")
    images = sum(1 for a in assets if a["kind"] == "image")
    console.info(f"  {len(sections)} sections, {tables} tables, "
                 f"{images} images, {attachments} attachments recovered")
    for note in [n for section in sections
                 for n in section["context"].notes]:
        console.warn(note)
    return {
        "source": source,
        "destination": destination,
        "sections": len(sections),
        "tables": tables,
        "images": images,
        "attachments": attachments,
        "sha256": manifest["source"]["sha256"],
        "gaps": len(gaps),
    }


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------













def main(argv=None):
    return common.run(PROG, __version__, ENV_PREFIX, __doc__, "<document>",
                      extract_one,
                      requires=(("docx", "python-docx"),
                                ("olefile", "olefile")),
                      flags_off=("keep_toc",), values=("soffice", ("convert_timeout", "SECONDS")),
                      json_key="documents", argv=argv)


if __name__ == "__main__":
    sys.exit(main())
