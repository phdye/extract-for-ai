"""What every extractor in this directory does the same way.

`docx-extract`, `pptx-extract` and `xlsx-extract` each carry their own copy
of this, which is roughly two hundred lines repeated three times.  They are
not migrated onto it here: the first two have no tests, and refactoring
working tools with nothing to catch a mistake is the wrong order.  New tools
start here, and the older three follow once they are certified.

Nothing in this module is specific to one document format.  It is the
console, the option plumbing and the configuration files behind it, the path
translation Cygwin needs, the rule that an output tree is reseeded rather
than merged into, and the test of an Office file's container that three of
the tools share.
"""

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import tomllib

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_USAGE = 2
EXIT_CONVERT = 3
EXIT_PARSE = 4
EXIT_GAPS = 5

# The version of the tree format, written into every manifest.
#
# Not the tool's version.  `generator.version` already carries that, and it
# answers a different question in both directions: two tools at different
# versions write the same shape, and one tool can change shape without its
# version moving.  A reader wanting to know whether a manifest has the field
# it is about to read would otherwise need a table mapping seven version
# histories onto format changes.
#
# One number for the family, not one per tool.  Independent numbers over one
# shared contract are how the shared parts drift, and a reader would have to
# learn which of them governs the field in front of it.  So a change to any
# tool's block advances this for all seven.
#
# It advances when a reader written against the previous shape would be
# wrong, and not when a field is added that such a reader ignores.
FORMAT_VERSION = 1

# The head of a table, where showing the whole of it is not what a reader
# wants: accdb-extract samples every table, and xlsx-extract samples a sheet
# with more rows than a reader can afford.  One constant for the family,
# because two copies of a number that means the same thing drift.
SAMPLE_ROWS = 5

QUIET, TERSE, NORMAL, VERBOSE, DEBUG = 0, 1, 2, 3, 4

LEVEL_NAMES = {QUIET: "quiet", TERSE: "terse", NORMAL: "normal",
               VERBOSE: "verbose", DEBUG: "debug"}

TRUE_WORDS = {"1", "true", "yes", "on"}
FALSE_WORDS = {"0", "false", "no", "off"}


class Console:
    """Diagnostics to stderr, at a volume level.  Results go to stdout."""

    COLORS = {"warn": "\033[33m", "error": "\033[31m", "debug": "\033[90m"}
    RESET = "\033[0m"

    def __init__(self, prog, level=NORMAL, color="auto"):
        self.prog = prog
        self.level = level
        if color == "always":
            self.color = True
        elif color == "never":
            self.color = False
        else:
            self.color = sys.stderr.isatty() and not os.environ.get("NO_COLOR")

    def _say(self, kind, message):
        text = f"{self.prog}: {message}" if kind != "info" else message
        if self.color and kind in self.COLORS:
            text = f"{self.COLORS[kind]}{text}{self.RESET}"
        print(text, file=sys.stderr)

    def error(self, message):
        self._say("error", message)

    def warn(self, message):
        if self.level >= TERSE:
            self._say("warn", f"warning: {message}")

    def info(self, message):
        if self.level >= NORMAL:
            self._say("info", message)

    def detail(self, message):
        if self.level >= VERBOSE:
            self._say("info", f"  {message}")

    def debug(self, message):
        if self.level >= DEBUG:
            self._say("debug", f"debug: {message}")


class SourceError(Exception):
    """A failure attributable to one input, carrying its own exit code."""

    def __init__(self, message, code=EXIT_FAIL):
        super().__init__(message)
        self.code = code


# --------------------------------------------------------------------------
# Office containers: which reader the bytes call for
# --------------------------------------------------------------------------
#
# An Office file is one of two containers, and the extension says which only
# by convention.  A zip is OOXML and is read directly.  An OLE2 compound file
# is either a legacy binary, which LibreOffice converts, or an encrypted OOXML
# package: Office writes a password-protected .xlsx, .docx or .pptx as a
# compound file holding an EncryptedPackage stream, under the same extension.
# LibreOffice converts that too, without the password, into a document made
# of the container's own bytes, and a tree built from it looks like a clean
# run over a real document.  So the bytes decide, and an encrypted package is
# refused before any converter sees it.

CFB_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
ZIP_MAGIC = b"PK\x03\x04"

# Sector numbers at or above this are markers (end of chain, free, FAT,
# DIFAT), never a place to read.
_CFB_MAXREGSECT = 0xFFFFFFFA


def compound_names(path):
    """The entry names in a compound file's directory.

    Returns None where the file does not open as one: no magic, a sector
    size the format does not allow, or a chain that leaves the file or
    loops.  Only the directory is read, never a stream, so the cost is a
    few sectors whatever the file's size.  The names are UTF-16 on disk,
    which is why a byte-wise search for them finds nothing."""
    try:
        with open(path, "rb") as handle:
            return _compound_names(handle)
    except (OSError, ValueError, IndexError, struct.error):
        return None


def _compound_names(handle):
    header = handle.read(512)
    if len(header) < 512 or not header.startswith(CFB_MAGIC):
        return None
    (shift,) = struct.unpack_from("<H", header, 30)
    if shift not in (9, 12):
        return None
    size = 1 << shift
    per_sector = size // 4
    fat_count, directory_start = struct.unpack_from("<II", header, 44)
    difat_start, difat_count = struct.unpack_from("<II", header, 68)
    difat = list(struct.unpack_from("<109I", header, 76))

    def sector(number):
        handle.seek((number + 1) * size)
        block = handle.read(size)
        if len(block) != size:
            raise ValueError("sector %d lies past the end of the file" % number)
        return struct.unpack("<%dI" % per_sector, block), block

    following, walked = difat_start, 0
    while following < _CFB_MAXREGSECT and walked < difat_count:
        numbers, _ = sector(following)
        difat.extend(numbers[:-1])
        following, walked = numbers[-1], walked + 1

    fat = []
    for number in difat[:fat_count]:
        if number >= _CFB_MAXREGSECT:
            break
        fat.extend(sector(number)[0])

    names, current, visited = [], directory_start, set()
    while current < _CFB_MAXREGSECT:
        if current in visited or current >= len(fat):
            raise ValueError("the directory chain loops or leaves the FAT")
        visited.add(current)
        _, block = sector(current)
        for offset in range(0, size, 128):
            (length,) = struct.unpack_from("<H", block, offset + 64)
            kind = block[offset + 66]
            if kind in (1, 2, 5) and 2 <= length <= 64:
                names.append(block[offset:offset + length - 2]
                             .decode("utf-16-le", "replace"))
        current = fat[current]
    return names


def office_container(source, noun, streams):
    """Which reader `source`'s leading bytes call for.

    Returns "ooxml" for a zip, "legacy" for a compound file holding one of
    `streams` (the names the legacy binary keeps its content under), and
    None for anything else, which the caller leaves to its extension.
    Raises SourceError, exit 4, for an encrypted package, and for a
    compound file that holds none of `streams`: either way a converter
    would produce a document out of bytes that are not one."""
    try:
        with open(source, "rb") as handle:
            head = handle.read(len(CFB_MAGIC))
    except OSError as error:
        raise SourceError(f"{source}: {error.strerror or error}") from error
    if head.startswith(ZIP_MAGIC):
        return "ooxml"
    if not head.startswith(CFB_MAGIC):
        return None
    names = compound_names(source)
    if names is None:
        # A directory that does not parse is damage, and what the converter
        # makes of damage is the same question it always was.
        return "legacy"
    present = {name.lower() for name in names}
    if "encryptedpackage" in present:
        raise SourceError(
            f"{source}: encrypted: a password-protected Office {noun} (a "
            "compound file holding an EncryptedPackage stream), and nothing "
            "in it can be read without the password; remove the password in "
            "Office, save, and extract the saved copy", EXIT_PARSE)
    if not present & {name.lower() for name in streams}:
        raise SourceError(
            f"{source}: not a {noun}: a compound file with no "
            f"{' or '.join(streams)} stream", EXIT_PARSE)
    return "legacy"



# --------------------------------------------------------------------------
# Gaps: what a tool could not read, as rows rather than log lines
# --------------------------------------------------------------------------

class _Absent(object):
    """What a probe returns when the library refused the access.

    Distinct from None, which is what a library returns when it read the
    document and found nothing there.  Falsy, so a caller can test it, and
    never written to a tree: a value recovered by falling back cannot be
    told from one that was read.
    """

    __slots__ = ()

    def __bool__(self):
        return False

    def __repr__(self):
        return "ABSENT"


ABSENT = _Absent()


def unit(kind, number=None, name=None):
    """The unit of meaning a gap belongs to, structured rather than a
    sentence, because the tree exists to be read by something that wants
    slide four without parsing English."""
    where = {"kind": kind}
    if number is not None:
        where["number"] = number
    if name is not None:
        where["name"] = name
    return where


class Gaps(object):
    """Everything the tree did not capture, counted in one place.

    Two kinds share the array.  A declared gap is an omission the tool
    intends -- embedded media it does not extract -- and an unintended one
    is a library refusing an access nobody could have enumerated in
    advance.  Both are things a reader will not find in the tree, so both
    are counted; the `kind` field keeps them apart without making every
    consumer merge two arrays.
    """

    def __init__(self):
        self.rows = []

    def __len__(self):
        return len(self.rows)

    def __iter__(self):
        return iter(self.rows)

    def record(self, where, obj, access, error, scope="shape"):
        """An access the library refused."""
        self.rows.append({
            "unit": where,
            "object": obj,
            "access": access,
            "error": type(error).__name__,
            "detail": str(error),
            "scope": scope,
            "kind": "unintended",
        })
        return self.rows[-1]

    def declare(self, where, obj, access, detail, scope="shape"):
        """An omission the tool intends, recorded so the count is honest."""
        self.rows.append({
            "unit": where,
            "object": obj,
            "access": access,
            "error": None,
            "detail": detail,
            "scope": scope,
            "kind": "declared",
        })
        return self.rows[-1]

    # Two omissions every tool in the family meets, spelled here rather
    # than at each call site.  The access string is what a consumer filters
    # on, so a vocabulary written out five times is a vocabulary that
    # drifts -- which is how the private `notes` arrays came about.
    def uninterpreted(self, where, obj, detail, scope="shape"):
        """Content whose bytes the tree carries and whose meaning it does
        not: an image nobody described.  A later pass can act on this."""
        return self.declare(where, obj, "interpretation", detail, scope=scope)

    def unextracted(self, where, obj, detail, scope="shape"):
        """Content the tree does not carry at all: a movie, or an image the
        document only points at.  A later pass can do nothing with it, which
        is why it is a different access and not a different sentence."""
        return self.declare(where, obj, "extraction", detail, scope=scope)

    def probe(self, where, obj, path, name=None, scope="shape"):
        """Read a dotted attribute path off a library object.

        The path is a string walked with getattr, which is not decoration:
        a string cannot carry logic belonging to this repository, so this
        helper is structurally incapable of swallowing a defect in a tool.
        The same string is the label in the gap row, so the record cannot
        drift out of step with the access it describes.
        """
        value = obj
        try:
            for attribute in path.split("."):
                value = getattr(value, attribute)
            return value
        except Exception as error:                        # noqa: BLE001
            self.record(where, name_of(obj, name), path, error, scope)
            return ABSENT

    def probe_call(self, where, label, thunk, name=None, scope="shape"):
        """The escape hatch for an access a dotted path cannot spell:
        indexing, iteration, a call.  The thunk holds library reads and
        nothing else, and every use is read on that basis."""
        try:
            return thunk()
        except Exception as error:                        # noqa: BLE001
            self.record(where, name_of(None, name), label, error, scope)
            return ABSENT


def name_of(obj, given=None):
    """What to call the object a gap happened to."""
    if given is not None:
        return given
    for attribute in ("name", "title"):
        try:
            value = getattr(obj, attribute)
        except Exception:                                 # noqa: BLE001
            continue
        if isinstance(value, str) and value:
            return value
    return type(obj).__name__


# --------------------------------------------------------------------------
# What a later pass is owed
# --------------------------------------------------------------------------

# The fields a describer fills, per decision 0004 and the reading-pixels
# proposal.  A run writes all of them, null, so that a reader can tell a
# record nobody has filled from a field nobody defined.
DESCRIBED = ("text", "writer", "written", "model", "kind",
             "transcribed_text", "entities", "relationships", "data",
             "summary")
OWED_STATES = ("never_attempted", "failed")

CONTEXT_DIR = "context"
EVIDENCE_DIR = "ocr"


def description_record(asset, context=None):
    """A description record in its never-attempted state.

    `context` is the pointer `write_context` returned, or None where the
    tool wrote no bundle.  Nothing here fills the record: a description
    enters the tree from outside the run.
    """
    record = {"asset": asset, "state": "never_attempted"}
    for field in DESCRIBED:
        record[field] = None
    record["context"] = context
    return record


def _one_file(name):
    if not name or name in (".", "..") or os.path.basename(name) != name \
            or "/" in name or "\\" in name:
        raise ValueError("%r is not the name of one file" % (name,))
    return name


def write_context(destination, asset, bundle):
    """Write what a describer of `asset` is shown, and return the pointer
    its description record carries: the path within the tree and the
    digest of the bytes written."""
    stem = _one_file(os.path.splitext(_one_file(asset))[0])
    relative = "%s/%s.json" % (CONTEXT_DIR, stem)
    folder = os.path.join(destination, CONTEXT_DIR)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, stem + ".json")
    write_json(path, bundle)
    return {"path": relative, "sha256": sha256_of(path)}


def write_evidence(destination, name, payload):
    """Write one region's OCR lines, boxes and confidences under `ocr/`,
    and return the path within the tree."""
    name = _one_file(name)
    folder = os.path.join(destination, EVIDENCE_DIR)
    os.makedirs(folder, exist_ok=True)
    write_json(os.path.join(folder, name + ".json"), payload)
    return "%s/%s.json" % (EVIDENCE_DIR, name)


def descriptions_owed(descriptions, coverage):
    """The digests whose record is not written, where the most is missing
    first: an asset nobody measured, then the lowest coverage, then by
    asset name."""
    owed = [digest for digest, record in descriptions.items()
            if record.get("state") in OWED_STATES]

    def order(digest):
        share = coverage.get(digest)
        return (share is not None, share or 0.0,
                descriptions[digest].get("asset") or "")
    return sorted(owed, key=order)


def library_versions(*packages):
    """The versions actually imported, because an exception surface belongs
    to a pinned release and not to the format."""
    found = {}
    for package in packages:
        try:
            from importlib import metadata
            found[package] = metadata.version(package)
        except Exception:                                 # noqa: BLE001
            found[package] = None
    return found


def slugify(text, fallback="document"):
    """Filename-safe, lowercase, no runs of separators.

    `fallback` is what a name that slugifies to nothing becomes.  It is the
    tool's own noun -- deck, workbook, document -- because a directory called
    `document` next to a file called `.pptx-extract` is a small lie about
    what was read.
    """
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or fallback


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def md_escape_cell(text):
    return text.replace("|", r"\|").replace("\n", "<br>")


def asset_prefix(standalone):
    """Where `asset/` sits relative to the markdown that links it.

    A tree holds its text twice: whole, at the root, and split by unit one
    directory down.  The same link cannot serve both, and the one that is
    wrong is silent -- a relative path resolves to a file that is not there
    and the reader concludes the picture was never extracted.
    """
    return "../asset/" if standalone else "asset/"


def asset_link(name, standalone, alt=None, embed=True):
    """One asset, linked from the prose that is the tree's front door.

    An asset the body never mentions is reachable only by a reader who opens
    the manifest, and the contract is that the body is the document.  So
    every file written under `asset/` is named by the markdown for the unit
    it came from, whatever wrote it.
    """
    return "%s[%s](%s%s)" % ("!" if embed else "", alt or name,
                             asset_prefix(standalone), name)


def iso(value):
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return value.isoformat()
    return value


# A conversion is the only thing here that runs another program, and it is
# the only thing that can hang.  The budget is generous because a legitimate
# hundred-megabyte deck on a slow machine is a real thing and losing it to an
# impatient ceiling would be worse than the hang; it exists so that a wedged
# converter becomes a recorded gap rather than a process nobody can get out
# of without a signal.
CONVERT_TIMEOUT = 300

# Path translation is a local call that either answers at once or is broken.
CYGPATH_TIMEOUT = 10


def ceiling(options, name, default):
    """A numeric limit from the command line, or its documented default.

    Zero means no limit, following `--rows`, which is the precedent here and
    the reason these are options rather than constants: the operator who
    knows their own document is the one who should be able to lift a bound
    the tool cannot know is safe.
    """
    raw = getattr(options, name, None)
    if raw in (None, ""):
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise SourceError("--%s %r is not a number"
                          % (name.replace("_", "-"), raw), EXIT_USAGE)
    if value < 0:
        raise SourceError("--%s may not be negative"
                          % name.replace("_", "-"), EXIT_USAGE)
    return value


def run_command(command, timeout, what, soft=False):
    """Start a program, with a budget it cannot exceed.

    The only `subprocess.run` in the distribution.  Every caller passes a
    list, so there is no shell to quote for, and every caller passes a
    timeout, because the failure this prevents -- a converter that wedges
    and takes the run with it -- has no recovery from outside but a signal.

    `soft` is for a call whose failure has a defined fallback: it returns
    None instead of raising, and the caller carries on without the answer.
    """
    # Decoded as UTF-8, whatever the console's code page.  With `text=True`
    # alone a Windows interpreter decodes in cp1252, and a program writing
    # UTF-8 -- Tesseract, for one -- makes the reader thread raise on the
    # first curly quote.  subprocess swallows that and hands back no output
    # at all, so the loss was silent.  A byte that is not UTF-8 becomes a
    # replacement character rather than an exception.
    try:
        return subprocess.run(command, capture_output=True, text=True,
                              encoding="utf-8", errors="replace",
                              check=False, timeout=timeout)
    except subprocess.TimeoutExpired:
        if soft:
            return None
        raise SourceError(
            "%s did not finish within %d seconds" % (what, timeout),
            EXIT_CONVERT)


def native_path(path):
    """Translate a POSIX path a Cygwin shell handed us into the native form
    this interpreter can resolve.  Only when the path does not already
    resolve, so an ordinary relative path is left untouched."""
    if not path or os.path.exists(path) or not sys.platform.startswith("win"):
        return path
    cygpath = shutil.which("cygpath")
    if not cygpath:
        return path
    result = run_command([cygpath, "-w", path], CYGPATH_TIMEOUT,
                         "cygpath", soft=True)
    if result is None:
        return path
    candidate = result.stdout.strip()
    return candidate if candidate and os.path.exists(candidate) else path


def to_windows_path(path):
    """LibreOffice on Windows wants a native path even when invoked from a
    POSIX-emulating shell."""
    if sys.platform.startswith("win") or not shutil.which("cygpath"):
        return path
    result = run_command(["cygpath", "-w", path], CYGPATH_TIMEOUT,
                         "cygpath", soft=True)
    if result is None:
        return path
    return result.stdout.strip() or path


def soffice_convert(source, destination, extension, soffice, console, prog,
                    timeout=None):
    """Convert `source` to `extension` at `destination`, with LibreOffice.

    One implementation for the three tools that convert, because the three
    things that make this safe are easy to get right once and easy to omit
    in a copy.

    The binary is validated here rather than by the caller.  A named
    converter that is not there is a converter that is missing, which is
    exit 3; without the check the call raises FileNotFoundError and reaches
    the caller as exit 1, which sends a reader looking for a defect in the
    document.

    The conversion runs against a profile directory of its own.  Sharing the
    invoking user's profile is a hazard on its own account and also the
    documented reason a headless conversion misbehaves while that user has
    LibreOffice open, which on a Windows desktop is most of the time.

    The staging directory is a context manager and the converted file is
    moved out of it before the block exits, so no copy of the source's
    contents outlives the run.  What LibreOffice names the file is its
    business: the directory holds nothing else.
    """
    if not (os.path.isfile(soffice) or shutil.which(soffice)):
        raise SourceError(
            "--soffice %r is not an executable; install LibreOffice or "
            "point it at the binary" % soffice, EXIT_CONVERT)

    console.detail("converting %s with %s"
                   % (os.path.basename(source), soffice))
    with tempfile.TemporaryDirectory(prefix=prog + "-") as staging:
        profile = os.path.join(staging, "profile")
        os.makedirs(profile)
        command = [
            soffice,
            "-env:UserInstallation=file:///" + to_windows_path(profile)
            .replace("\\", "/").lstrip("/"),
            "--headless", "--norestore", "--convert-to", extension,
            "--outdir", to_windows_path(staging), to_windows_path(source),
        ]
        console.debug(" ".join(command))
        result = run_command(command, timeout or CONVERT_TIMEOUT,
                             "converting %s" % os.path.basename(source))
        produced = sorted(name for name in os.listdir(staging)
                          if name.lower().endswith("." + extension))
        if result.returncode != 0 or not produced:
            detail = (result.stderr or result.stdout or "").strip()
            raise SourceError(
                "%s: LibreOffice conversion failed: %s"
                % (source, detail or "no output produced"), EXIT_CONVERT)
        shutil.move(os.path.join(staging, produced[0]), destination)
    return destination


def prepare_destination(destination, marker, prog, version, force, console,
                        body="document.md", legacy=(), noun="document"):
    """The tree is derived, so reseed it.  Refuse to delete a directory this
    tool did not create unless told to.

    `legacy` names markers a previous name of this tool wrote.  A tree
    carrying one is ours to replace, and is replaced with the current marker,
    so the old name leaves on the first run rather than lingering.
    """
    if os.path.islink(destination):
        # rmtree follows the link and deletes what is on the other end.  The
        # destination derives from the source filename rather than from
        # document content, so this is not demonstrably reachable; it is two
        # lines on the function whose whole job is deleting a tree.
        raise SourceError(
            f"{destination} is a symbolic link; refusing to replace it")
    if os.path.exists(destination):
        if not os.path.isdir(destination):
            raise SourceError(f"{destination} exists and is not a directory")
        ours = any(os.path.exists(os.path.join(destination, name))
                   for name in (marker,) + tuple(legacy))
        if not ours and not force:
            raise SourceError(
                f"{destination} exists but was not written by {prog}; "
                "pass --force to replace it"
            )
        console.detail(f"replacing existing tree {destination}")
        shutil.rmtree(destination)
    os.makedirs(destination)
    write_text(os.path.join(destination, marker),
               marker_text(prog, version, body, noun))


def write_json(path, payload):
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False, default=str)
        handle.write("\n")


def write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


# --------------------------------------------------------------------------
# The timestamp a manifest carries
# --------------------------------------------------------------------------

# `generator.generated` is the one field that cannot be a function of the
# source, so until this existed two runs over an unchanged document differed
# in exactly one file and an extracted tree could not be committed without
# noise.  `Requirements.md` claimed SOURCE_DATE_EPOCH was honored; no line of
# this package read it.
#
# Settled once, in `settle`, and read here rather than threaded through seven
# tools' manifest builders.  A tool that forgot to pass it would revert to the
# clock silently, which is the failure this replaces.
_PINNED = None


def pin_timestamp(when):
    """What `generator.generated` says for the rest of this process."""
    global _PINNED
    _PINNED = when


def pinned_timestamp():
    return _PINNED


def parse_timestamp(text, where):
    """Seconds since the epoch, or ISO 8601, as a datetime.

    Epoch seconds are read as UTC rather than local time, so a tree pinned
    to a number is the same tree on every host; an ISO 8601 value is kept
    exactly as the caller wrote it, offset and all, because a caller who
    spelled a zone meant it.  Microseconds go either way, as they do on the
    clock path, so the field has one shape.
    """
    raw = str(text).strip()
    if not raw:
        return None
    if re.fullmatch(r"[+-]?\d+", raw):
        return dt.datetime.fromtimestamp(int(raw), dt.timezone.utc)
    try:
        return dt.datetime.fromisoformat(raw).replace(microsecond=0)
    except ValueError:
        raise SourceError(
            f"{where}={raw!r} is not seconds since the epoch nor an "
            "ISO 8601 date and time", EXIT_USAGE)


# --------------------------------------------------------------------------
# What this run would write, and whether a tree already holds it
# --------------------------------------------------------------------------

# Options that do not change what a tree holds.  Volume and color govern
# what the run says, not what it writes; --output names where the tree goes
# and not what is in it; --force, --dry-run and --json are about the run;
# the two configuration options decide where the other options came from,
# which the settled values already answer.  --strict is here because its own
# help text says so: the gaps reach the manifest either way and it decides
# only the exit status.
SETTINGS_NEVER = ("force", "dry_run", "json", "strict", "output", "color",
                  "config", "config_stop", "sources", "help", "version",
                  "verbose", "terse", "quiet", "debug",
                  "no_verbose", "no_terse", "no_quiet", "no_debug")

# Metavars whose value is recorded as a digest rather than written down.  A
# redaction pattern is often the secret it is there to remove, and a path is
# a fact about the extracting machine: `source.path` is left out of every
# manifest for that reason, and a path smuggled back in under another key
# would be the same lie.  The digest still discriminates, which is all
# --if-changed asks of it -- at the cost of rebuilding a tree when a
# converter moves, which is an unnecessary rebuild rather than a wrong one.
SETTINGS_HIDDEN = ("PATH", "REGEX")

_SETTINGS = {}


def pin_settings(record):
    global _SETTINGS
    _SETTINGS = dict(record)


def pinned_settings():
    return dict(_SETTINGS)


def digest_of(text):
    return "sha256:" + hashlib.sha256(str(text).encode("utf-8")).hexdigest()


def settings_record(options, flags_off=(), flags_on=(), values=(),
                    repeated=()):
    """Every option that changes what a tree holds, where this run did not
    leave it at its default.

    Only the differences: a manifest listing every option at its default
    would grow with the option set and say nothing, and a tree written by a
    later release that gained an option would compare unequal to one written
    by this release for no reason a reader could act on.
    """
    record = {}
    for name in flags_off:
        if name not in SETTINGS_NEVER and getattr(options, name, False):
            record[name] = True
    for name in ("redact",) + tuple(flags_on):
        if name not in SETTINGS_NEVER and not getattr(options, name, True):
            record[name] = False
    for entry in values:
        name, metavar = (entry if isinstance(entry, tuple) else (entry, "PATH"))
        if name in SETTINGS_NEVER:
            continue
        value = getattr(options, name, None)
        if value not in (None, ""):
            record[name] = (digest_of(value) if metavar in SETTINGS_HIDDEN
                            else str(value))
    for name, metavar in repeated:
        if name in SETTINGS_NEVER:
            continue
        listed = getattr(options, name, None) or []
        if listed:
            record[name] = [digest_of(v) if metavar in SETTINGS_HIDDEN
                            else str(v) for v in listed]
    when = getattr(options, "timestamp", None)
    if when is not None:
        record["timestamp"] = when.isoformat()
    return record


UNCHANGED = "unchanged"


def tree_is_current(destination, marker, prog, version, source, settings,
                    legacy=()):
    """Whether the tree already there is the one this run would write.

    Four questions, and all four are needed.  The marker says the tree is
    this tool's rather than another's or a person's.  The digest says the
    source has not moved under it.  The version says the tool that wrote it
    is the tool running now, without which every tree looks current across
    an upgrade that changed what a tree holds.  And the settings say the
    options that decide the tree's contents have not changed, without which
    a run with different options skips the document it was asked to
    re-render.

    Anything unreadable is not current.  A manifest that will not parse is
    a tree to rebuild, not a tree to reason about.
    """
    if not os.path.isdir(destination) or os.path.islink(destination):
        return False
    if not any(os.path.exists(os.path.join(destination, name))
               for name in (marker,) + tuple(legacy)):
        return False
    try:
        with open(os.path.join(destination, "manifest.json"),
                  encoding="utf-8") as handle:
            manifest = json.load(handle)
    except (OSError, ValueError):
        return False
    made = manifest.get("generator") or {}
    if made.get("name") != prog or made.get("version") != version:
        return False
    if (made.get("settings") or {}) != settings:
        return False
    try:
        if (manifest.get("source") or {}).get("sha256") != sha256_of(source):
            return False
    except OSError:
        return False
    return manifest


def current_tree(source, destination, marker, prog, version, options,
                 console, legacy=()):
    """The record for a document this run need not extract, or None.

    Called as soon as the destination is settled and before the document is
    opened, which is what makes a second run over an unchanged folder a walk
    rather than a re-parse that writes nothing.  A tool that calls it late
    still writes no file; it just pays for the parse.  --force wins over
    --if-changed, as the proposal says.
    """
    if not getattr(options, "if_changed", False) or options.force:
        return None
    if getattr(options, "dry_run", False):
        return None
    found = tree_is_current(destination, marker, prog, version, source,
                            pinned_settings(), legacy)
    if not found:
        return None
    console.info("  %s is current; leaving it alone" % destination)
    return unchanged_record(source, destination, found)


def unchanged_record(source, destination, manifest):
    """What a tool returns for a document it did not re-extract.

    The gap count comes off the manifest already there rather than being
    reported as zero, so --strict still fires for a tree whose gaps were
    recorded by an earlier run: a skipped document must not look clean.
    """
    return {"source": source, "destination": destination, "unchanged": True,
            "gaps": len(manifest.get("gaps") or []),
            "sha256": (manifest.get("source") or {}).get("sha256")}


def generator(prog, version, body=None, libraries=()):
    """Who wrote this tree, and which file in it is the whole document.

    `body` is the reason this is worth recording.  A tree holds the text
    twice, once whole and once split, and a reader that takes both counts
    every claim twice.  Which file is the whole one differs per tool --
    `document.md`, `deck.md`, `workbook.md` -- so a reader that does not
    want a table of every tool that has ever existed needs the tree to say.
    """
    when = pinned_timestamp() or dt.datetime.now().replace(microsecond=0)
    made = {"name": prog, "version": version, "generated": when.isoformat(),
            "settings": pinned_settings()}
    if body is not None:
        made["body"] = body
    if libraries:
        made["libraries"] = library_versions(*libraries)
    return made


def measure_units(destination, *groups, key="markdown"):
    """Fill `characters` on every unit entry, and return their sum.

    The length of the file as written, not of the text that went into it.
    A retrieval layer deciding what to pull into a context window is going
    to open that file, headings, links, notes and all, so the number it
    budgets against is the file's.  Characters and not bytes: a checkout
    that converts line endings changes the byte count of every unit in
    every tree, and nothing about what a reader pays.

    Called after the tree is written and before the manifest is, which is
    the only order in which the files exist to be measured.
    """
    total = 0
    for entries in groups:
        for entry in entries:
            name = entry.get(key)
            if not name:
                continue
            try:
                with open(os.path.join(destination, name),
                          encoding="utf-8") as handle:
                    count = len(handle.read())
            except OSError:
                # A unit entry naming a file the tree does not hold is a
                # defect in the tool, and the conformance suite says so.
                # Here it must not cost the manifest.
                continue
            entry["characters"] = count
            total += count
    return total


def manifest_core(prog, version, source, native, gaps, body=None,
                  libraries=(), converted=None):
    """The four keys every manifest carries, written in one place.

    A tool starts here and adds its own blocks.  The point is not that four
    dictionary entries are hard: it is that a tool cannot omit one without
    going out of its way, so the core is true by construction and the
    conformance suite drops from holding the line alone to catching a tool
    that walked around this function.

    `gaps` is a `Gaps`.  Passing None omits the key, which is not a
    convenience: a tool that records nothing must not publish an empty array,
    because an empty array says "nothing was lost" and absence says
    "unknown".  Three tools pass None today and each says so at the call
    site; the day one of them grows the machinery, that argument goes and the
    key arrives with it.

    `converted`, where the tool knows it, overrides the guess from `native`;
    see `source_record`.
    """
    core = {
        "format_version": FORMAT_VERSION,
        "generator": generator(prog, version, body, libraries),
        "source": source_record(source, native, converted),
    }
    if gaps is not None:
        core["gaps"] = list(gaps)
    return core


def marker_text(prog, version, body, noun="document"):
    """What goes in the marker file.

    The body filename appears here as well as in the manifest, because the
    marker is the one file a tree is guaranteed to have: the tools write it
    first and use it to decide whether a directory is theirs to replace, and
    a manifest can be absent or unparseable.
    """
    return ("Written by %s %s. Everything here is derived from the source "
            "%s and is replaced wholesale on each run.\nbody: %s\n"
            % (prog, version, noun, body))


CORE_PART = "docProps/core.xml"


def carries_core_properties(package):
    """Whether an OOXML package really holds a core-properties part.

    Measured on 2026-09-17, reproduced on demand: python-pptx synthesizes a
    default core-properties part on first access, stamped with the clock,
    so a deck carrying none was recorded in the manifest as modified at the
    moment it was read.  python-docx and openpyxl do the same.  Two runs
    over one document then differ, which is how this was found; but the
    field was wrong before it was unstable, because the manifest was
    reporting as the document's own a time the document never carried.

    Asked of the package rather than of the library, since the library is
    the thing doing the inventing.
    """
    import zipfile
    try:
        with zipfile.ZipFile(package) as archive:
            return CORE_PART in archive.namelist()
    except (OSError, zipfile.BadZipFile, ValueError):
        # Not a readable package: the caller has bigger problems, and this
        # is not the function that reports them.
        return False


def source_record(source, native_extensions, converted=None):
    """Provenance for one input.

    The filename, never the path.  A path is relative to wherever the tool
    ran and does not resolve against the tree, so a manifest carrying one
    tells a later reader something false about a machine it cannot see.

    `converted` is read off the extension unless the caller says.  A tool
    that chose its reader from the bytes says, since a workbook named .xls
    that is really a zip was read directly, not converted.
    """
    if converted is None:
        converted = not source.lower().endswith(tuple(native_extensions))
    return {
        "filename": os.path.basename(source),
        "sha256": sha256_of(source),
        "size_bytes": os.path.getsize(source),
        "converted": bool(converted),
    }


# --------------------------------------------------------------------------
# Configuration files
# --------------------------------------------------------------------------

STOP_DEFAULT = "ownership,home"
STOP_MODES = ("ownership", "mount", "project", "group", "home", "root")
STOP_SPELLING = "ownership, mount, project, group, home, depth:N, root"
PROJECT_MARKERS = (".git", ".hg")

# Keys a file may carry and is not obeyed on.  A file cannot change the walk
# that found it, and a user file saying `config_stop = "root"` would turn the
# ownership check off everywhere from inside the directory it guards.
NOT_FROM_A_FILE = ("config", "config_stop")

KIND_NAMES = {"flag": "a boolean", "text": "a string or an integer",
              "path": "a string",
              "list": "an array of strings", "paths": "an array of strings",
              "color": 'one of "auto", "always", "never"'}


# What every extractor carries, and the kind each takes.  A command above
# the tools has its own set: the map writes MAP.md in place and opens no
# document, so `output`, `timestamp` and the four that are about extracting
# one are not keys a file may set for it.  Naming the difference is what
# keeps a file from setting a key the tool would ignore, since an unknown
# key is exit 2 and an ignored one is silence.
SHARED_OPTIONS = {"force": "flag", "dry_run": "flag", "json": "flag",
                  "if_changed": "flag", "redact": "flag",
                  "output": "path", "timestamp": "text"}


def config_keys(flags_off=(), flags_on=(), values=(), gaps=True,
                repeated=(), shared=None):
    """Every key a configuration file may set, and the kind it takes.

    The keys are the parser's destinations, which are the environment
    variables' spelling in lower case, so a key and its variable can be
    read off each other without a table.  A value option whose metavar is
    PATH is a path, and a path in a file is resolved against that file.

    `shared` is the set every extractor has; a command that is not an
    extractor passes its own, `{}` for none of them.
    """
    keys = dict(SHARED_OPTIONS if shared is None else shared)
    for name in ((("strict",) if gaps else ()) + tuple(flags_off)
                 + tuple(flags_on)
                 + ("verbose", "terse", "quiet", "debug")):
        keys[name] = "flag"
    keys["color"] = "color"
    for entry in values:
        name, metavar_of = entry if isinstance(entry, tuple) else (entry, "PATH")
        keys[name] = "path" if metavar_of == "PATH" else "text"
    for name, metavar_of in repeated:
        keys[name] = "paths" if metavar_of == "PATH" else "list"
    return keys


def stop_modes(text, source="--config-stop"):
    """The set a `--config-stop` value names, as (modes, depth).

    `depth` is None unless a `depth:N` token was given; given twice, the
    smaller bound is the one reached first.  `root` combined with anything
    is refused rather than ignored: whoever wrote `ownership,root` believed
    it switched the ownership check off, and it would not have.
    """
    modes, depth = set(), None
    for token in text.split(","):
        token = token.strip()
        count = re.fullmatch(r"depth:([0-9]+)", token)
        if count:
            depth = int(count.group(1)) if depth is None \
                else min(depth, int(count.group(1)))
        elif token in STOP_MODES:
            modes.add(token)
        else:
            raise SourceError(f"{source} {text!r}: {token!r} is not one of "
                              f"{STOP_SPELLING}", EXIT_USAGE)
    if "root" in modes and (len(modes) > 1 or depth is not None):
        raise SourceError(f"{source} {text!r}: root walks to the filesystem "
                          "root and cannot be combined with another mode",
                          EXIT_USAGE)
    return modes, depth


def home_directory():
    """`$HOME` when it is set, and the interpreter's idea of home otherwise.

    Not `expanduser` first.  A Windows interpreter started from a Cygwin
    shell is handed the shell's home in `HOME` and answers `expanduser`
    with the profile directory, which is a different directory from the
    one the caller's shell calls `~`.
    """
    return native_path(os.environ.get("HOME") or os.path.expanduser("~"))


def untrusted(status, uid, groups):
    """Why a directory's files cannot be trusted by `uid`, or None.

    World-writable always, group-writable only by a group the user is not
    in: a shared project directory with a proper group is ordinary team
    practice, and refusing it would fire in exactly the setups that most
    rely on shared configuration.
    """
    if status.st_mode & stat.S_IWOTH:
        return "writable by anyone"
    if status.st_mode & stat.S_IWGRP and status.st_gid not in groups:
        return "writable by group %d, which you are not in" % status.st_gid
    if status.st_uid != uid:
        return "owned by %s" % owner_name(status.st_uid)
    return None


def owner_name(uid):
    try:
        import pwd
        return "%s (uid %d)" % (pwd.getpwuid(uid).pw_name, uid)
    except (ImportError, KeyError):
        return "uid %d" % uid


class Stop(object):
    """Where a walk ended, and which mode ended it."""

    def __init__(self, mode, directory, reason=None):
        self.mode = mode
        self.directory = directory
        self.reason = reason

    def __repr__(self):
        return "Stop(%r, %r)" % (self.mode, self.directory)


class Walk(object):
    """The directories a project file may come from, root-most first.

    `unchecked` says the ownership mode was asked for and could not be
    applied, which the caller owes the user when the walk contributes a
    file.  `notices` are (level, message) pairs for a console that does not
    exist yet when the walk runs.
    """

    def __init__(self, directories, stopped, unchecked=False, notices=()):
        self.directories = directories
        self.stopped = stopped
        self.unchecked = unchecked
        self.notices = list(notices)


def has_any(directory, names):
    return any(os.path.lexists(os.path.join(directory, name))
               for name in names)


def ascend(start, modes, depth, home, sentinel, uid, groups):
    """One walk upward from `start`, stopping at the first condition met.

    The path is resolved first.  A symbolic link the user owns, pointing
    into a tree somebody else owns, is a plain bypass of the ownership
    check if the walk follows the link's parents instead of the target's.

    A directory that cannot be read is a stop like an unowned one: its
    files are exactly what the walk cannot vouch for.
    """
    current = os.path.realpath(start)
    home = os.path.normcase(os.path.realpath(home)) if home else None
    found, below, level = [], None, 0
    while True:
        try:
            status = os.stat(current)
        except OSError as error:
            return found, Stop("unreadable", current, error.strerror)
        if "ownership" in modes and uid is not None:
            reason = untrusted(status, uid, groups)
            if reason:
                return found, Stop("ownership", current, reason)
        if "mount" in modes and below is not None \
                and status.st_dev != below:
            return found, Stop("mount", current)
        found.append(current)
        if "project" in modes and has_any(current, PROJECT_MARKERS):
            return found, Stop("project", current)
        if "group" in modes and has_any(current, (sentinel,)):
            return found, Stop("group", current)
        if "home" in modes and os.path.normcase(current) == home:
            return found, Stop("home", current)
        if depth is not None and level >= depth:
            return found, Stop("depth", current)
        parent = os.path.dirname(current)
        if parent == current:
            return found, Stop("root", current)
        below, current, level = status.st_dev, parent, level + 1


def walk_ancestors(prog, start, modes, depth=None, home=None, uid=None,
                   groups=None):
    """The directories whose `.<prog>.toml` a run reads, and why no more.

    `modes` and `depth` are what `stop_modes` returns.  `uid` and `groups`
    default to the invoking user's; a caller passes them to ask what the
    walk would do for somebody else.

    Under uid 0 the ownership check does not apply: root is treated as
    owning everything, since a literal comparison either fires everywhere
    or nowhere.  Where the interpreter has no user ids at all, which is
    every Windows one, the check is dropped and the walk says so, because
    `st_uid` reads 0 there and a naive port would pass every directory
    while looking exactly like a check that ran.
    """
    modes, notices, unchecked = set(modes), [], False
    sentinel = "." + prog + "-root"
    if "ownership" in modes:
        if uid is None and hasattr(os, "getuid"):
            uid = os.getuid()
        if uid is None:
            modes.discard("ownership")
            unchecked = True
        elif uid == 0:
            modes.discard("ownership")
        elif groups is None:
            groups = set(os.getgroups()) | {os.getegid()}
    found, stopped = ascend(start, modes, depth, home, sentinel, uid, groups)
    if "group" in modes and stopped.mode != "group":
        # No sentinel within reach: a standalone project should behave as
        # a project rather than fall through to whatever bound is left.
        modes = (modes - {"group"}) | {"project"}
        found, stopped = ascend(start, modes, depth, home, sentinel, uid,
                                groups)
    in_force = sorted(modes) + ([] if depth is None else ["depth:%d" % depth])
    notices.append(("debug", "config: the project walk stops at %s; it "
                    "stopped at %s (%s)" % (",".join(in_force) or "nothing",
                                            stopped.directory, stopped.mode)))
    if unchecked:
        notices.append(("debug", "config: the ownership check is not in "
                        "force on this platform"))
    if stopped.mode == "ownership":
        notices.append(("detail", "config: the project walk stopped below "
                        "%s, which is %s, and you are uid %d; "
                        "--config-stop root, or a narrower mode, reads past "
                        "it" % (stopped.directory, stopped.reason, uid)))
        above = stopped.directory
        while True:
            if has_any(above, (sentinel,)):
                # The one stop that defeats a feature rather than guarding
                # it.  Stopping at a boundary is the normal outcome, so
                # without this line a group's shared file goes unread and
                # nothing says why.
                notices.append(("info", "config: %s holds %s, but the "
                                "project walk stopped below %s, which is "
                                "%s; pass --config-stop group to read it"
                                % (above, sentinel, stopped.directory,
                                   stopped.reason)))
                break
            parent = os.path.dirname(above)
            if parent == above:
                break
            above = parent
    found.reverse()
    return Walk(found, stopped, unchecked, notices)


def search_path(raw):
    """The absolute entries of an XDG search path.

    Colon-separated by the specification, which a Windows interpreter
    started from a Cygwin shell receives as written.  A native Windows
    list is separated by semicolons, and a drive letter's colon is not a
    separator in either.  A relative entry is ignored, as the
    specification requires.
    """
    pieces = []
    for chunk in raw.split(";") if sys.platform.startswith("win") \
            else [raw]:
        parts = chunk.split(":")
        index = 0
        while index < len(parts):
            part = parts[index]
            if len(part) == 1 and part.isalpha() and index + 1 < len(parts) \
                    and parts[index + 1][:1] in ("/", "\\"):
                part, index = part + ":" + parts[index + 1], index + 1
            pieces.append(part)
            index += 1
    return [piece for piece in pieces
            if piece.startswith(("/", "\\")) or os.path.isabs(piece)]


def directory_files(directory):
    """A configuration directory: `config.toml`, then its fragments.

    Fragments are for what an installer drops in without editing a file it
    does not own, and they override the primary, in lexical order.
    """
    found = [os.path.join(directory, "config.toml")]
    fragments = os.path.join(directory, "conf.d")
    if os.path.isdir(fragments):
        found.extend(os.path.join(fragments, name)
                     for name in sorted(os.listdir(fragments))
                     if name.endswith(".toml"))
    return found


def stacked_files(prog, home):
    """The system and user files, least specific first, found or not."""
    found = [os.path.join(native_path("/etc"), prog + ".conf")]
    # The XDG search path runs the other way from every other list here:
    # its first entry is the most important, so it is merged last.
    for base in reversed(search_path(os.environ.get("XDG_CONFIG_DIRS")
                                     or "/etc/xdg")):
        found.extend(directory_files(os.path.join(native_path(base), prog)))
    found.append(os.path.join(home, "." + prog + ".toml"))
    user = native_path(os.environ.get("XDG_CONFIG_HOME") or "")
    if not (user and os.path.isabs(user)):
        user = os.path.join(home, ".config")
    found.extend(directory_files(os.path.join(user, prog)))
    return found


def beside(directory, value):
    """A path from a file, resolved against the file's directory.

    A path spelled from the root without a drive is absolute to the shell
    that wrote it, though a Windows interpreter disagrees; `native_path`
    translates it later, and joining it here would glue a drive onto it.
    """
    if not value or os.path.isabs(value) or value.startswith(("/", "\\")) \
            or re.match(r"[A-Za-z]:", value):
        return value
    return os.path.join(directory, value)


def type_name(value):
    for kind, name in ((bool, "a boolean"), (int, "an integer"),
                       (float, "a number"), (str, "a string"),
                       (list, "an array"), (dict, "a table")):
        if isinstance(value, kind):
            return name
    return "a date or time"


class Settings(object):
    """What the configuration files said, merged, and what to say about it.

    `files` is every file read, in merge order.  `values` holds each key
    the files set, the nearest file's value winning, with paths already
    resolved against the file that gave them.  `notices` wait for the
    console, which cannot be built until the files have had their say on
    the volume.
    """

    def __init__(self):
        self.files = []
        self.values = {}
        self.notices = []

    def get(self, name, default=None):
        return self.values.get(name, default)

    def say(self, console):
        for level, message in self.notices:
            getattr(console, level)(message)

    def merge(self, path, keys):
        """Read one file and lay it over what is already here.

        Every key is checked before any is taken, so a file refused is a
        file that contributed nothing.
        """
        try:
            with open(path, "rb") as handle:
                table = tomllib.load(handle)
        except tomllib.TOMLDecodeError as error:
            raise SourceError(f"{path}: not valid TOML: {error}", EXIT_USAGE)
        except OSError as error:
            raise SourceError(f"{path}: cannot be read: {error.strerror}",
                              EXIT_USAGE)
        directory = os.path.dirname(os.path.abspath(path))
        taken = {}
        self.notices.append(("detail", f"config: read {path}"))
        for key, value in table.items():
            if key in NOT_FROM_A_FILE:
                self.notices.append((
                    "warn", f"{path}: {key} is ignored in a configuration "
                    "file; it is set only on the command line or in the "
                    "environment"))
                continue
            kind = keys.get(key)
            if kind is None:
                raise SourceError(f"{path}: unknown key {key!r}", EXIT_USAGE)
            taken[key] = checked(path, directory, key, kind, value)
        self.values.update(taken)
        self.files.append(path)


def checked(path, directory, key, kind, value):
    """One value from a file, of the kind its key takes, or exit 2."""
    wrong = SourceError(f"{path}: {key} must be {KIND_NAMES[kind]}, not "
                        f"{type_name(value)}", EXIT_USAGE)
    if kind == "flag":
        if not isinstance(value, bool):
            raise wrong
        return value
    if kind in ("list", "paths"):
        if not (isinstance(value, list)
                and all(isinstance(item, str) for item in value)):
            raise wrong
        if kind == "paths":
            return [beside(directory, item) for item in value]
        return value
    if kind == "text" and isinstance(value, int) \
            and not isinstance(value, bool):
        # `max_pages = 50` is how anyone writes a count in TOML.  The option
        # takes text, as the environment and the command line hand it over,
        # so the decimal spelling is what every later check already reads.
        # A float is refused: `50.0` handed to a count fails later, naming
        # the option and not the file that set it.
        return str(value)
    if not isinstance(value, str):
        raise wrong
    if kind == "color" and value not in ("auto", "always", "never"):
        raise SourceError(f"{path}: {key} must be {KIND_NAMES[kind]}, not "
                          f"{value!r}", EXIT_USAGE)
    return beside(directory, value) if kind == "path" else value


def configure(prog, prefix, options, keys):
    """Read the configuration files a run is owed, into a `Settings`.

    `--config`, or the `CONFIG` variable, is the whole configuration: the
    stack is not read at all, rather than read underneath it as git's `-c`
    would, so what the named file omits falls to the default.  Either is
    named at normal volume, because a run that ignores every file the user
    keeps should say why.

    Otherwise the system and user files are read, then `.<prog>.toml` in
    each directory the walk reaches, nearest last.  The stop set is read
    from the command line and the environment only, and is checked even
    when `--config` makes it moot, so a typo is not waiting for the day it
    matters.

    Every failure is a `SourceError` with exit 2, raised before any source
    is touched.
    """
    settings = Settings()
    stop, source = options.config_stop, "--config-stop"
    if stop is None:
        stop, source = os.environ.get(prefix + "CONFIG_STOP"), \
            prefix + "CONFIG_STOP"
    if stop is None:
        stop = STOP_DEFAULT
    modes, depth = stop_modes(stop, source)

    named, source = options.config, "--config"
    if not named:
        named, source = env_value(prefix, "CONFIG"), prefix + "CONFIG"
    if named:
        path = native_path(named)
        if not os.path.isfile(path):
            raise SourceError(f"{source} {named!r} is not a file", EXIT_USAGE)
        settings.notices.append((
            "info", f"config: reading only {path}, named by {source}"))
        settings.merge(path, keys)
        return settings

    home = home_directory()
    read = set()
    for path in stacked_files(prog, home):
        if os.path.isfile(path):
            settings.merge(path, keys)
            read.add(os.path.normcase(os.path.realpath(path)))
    walk = walk_ancestors(prog, os.getcwd(), modes, depth, home)
    settings.notices.extend(walk.notices)
    # The walk reaches the home directory whenever it may, and the project
    # file there is the user's dotfile under the same name.  Read once, in
    # the user layer, or its keys would override the XDG file above it.
    project = [path for path in
               (os.path.join(directory, "." + prog + ".toml")
                for directory in walk.directories)
               if os.path.isfile(path)
               and os.path.normcase(os.path.realpath(path)) not in read]
    for path in project:
        settings.merge(path, keys)
    if project and walk.unchecked:
        bounds = sorted(modes - {"ownership"}) \
            + ([] if depth is None else ["depth:%d" % depth])
        settings.notices.append((
            "info", "config: the ownership check is not in force on this "
            "platform, so %s was found by a walk bounded by %s alone; "
            "--config-stop project, or depth:N, bounds it further"
            % (", ".join(project),
               ",".join(bounds) or "the filesystem root")))
    return settings


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------

def env_flag(prefix, name):
    """Tri-state: True, False, or None when the variable is unset."""
    raw = os.environ.get(prefix + name)
    if raw is None:
        return None
    lowered = raw.strip().lower()
    if lowered in TRUE_WORDS:
        return True
    if lowered in FALSE_WORDS:
        return False
    raise SourceError(
        f"{prefix}{name}={raw!r} is not a boolean; "
        f"use one of {sorted(TRUE_WORDS | FALSE_WORDS)}",
        EXIT_USAGE,
    )


def env_value(prefix, name):
    return os.environ.get(prefix + name) or None


def build_parser(prog, doc, metavar, flags_off=(), flags_on=(), values=(),
                 gaps=True, repeated=()):
    """The option set every extractor shares, plus the ones it names.

    `flags_off` default to false and `flags_on` to true; each gets its
    --no- counterpart, because a default-on flag is unturnoffable without
    one and the environment can set either way.

    `gaps` says whether the tool records what it could not read.  --strict
    turns a gap into exit 5, so a tool with no gap machinery must not offer
    it: an option that can never fire is a promise the tool cannot keep.
    """
    parser = argparse.ArgumentParser(
        prog=prog, description=doc, add_help=False,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sources", nargs="*", metavar=metavar)
    parser.add_argument("-o", "--output", metavar="DIR")
    # No --no- form: the absence of a pinned time is the clock, and
    # `--timestamp ""` spells that.
    parser.add_argument("--timestamp", metavar="WHEN")
    # Neither has a --no- form.  An empty --config is no file named, and the
    # stop set's own vocabulary already spells every bound, including none.
    parser.add_argument("--config", metavar="FILE")
    parser.add_argument("--config-stop", metavar="MODE")
    for entry in values:
        # A value option may name its own metavar.  Labelling every one PATH
        # made `accdb-extract --rows N` document one thing and argparse's own
        # usage line say another.
        name, metavar_of = entry if isinstance(entry, tuple) else (entry, "PATH")
        parser.add_argument("--" + name.replace("_", "-"), metavar=metavar_of)
    for name, metavar_of in repeated:
        # A value that may be given more than once.  Every occurrence is
        # kept, in order; none replaces another.
        parser.add_argument("--" + name.replace("_", "-"), metavar=metavar_of,
                            action="append")

    always = ("force", "dry_run", "json", "if_changed") \
        + (("strict",) if gaps else ())
    for name in always + tuple(flags_off):
        flag = "--" + name.replace("_", "-")
        short = {"force": "-f", "dry_run": "-n"}.get(name)
        arguments = [short, flag] if short else [flag]
        parser.add_argument(*arguments, dest=name, action="store_true",
                            default=None)
        parser.add_argument("--no-" + name.replace("_", "-"), dest=name,
                            action="store_false")
    for name in ("redact",) + tuple(flags_on):
        flag = "--" + name.replace("_", "-")
        arguments = ["-r", flag] if name == "redact" else [flag]
        parser.add_argument(*arguments, dest=name, action="store_true",
                            default=None)
        parser.add_argument("--no-" + name.replace("_", "-"), dest=name,
                            action="store_false")

    parser.add_argument("-v", "--verbose", action="count", default=0)
    parser.add_argument("-t", "--terse", action="store_true")
    parser.add_argument("-q", "--quiet", action="store_true")
    parser.add_argument("-d", "--debug", action="store_true")
    # One --no- per level.  Without the whole set, a level the environment
    # supplies cannot be turned off from the command line at all, which is
    # the position a caller is left in by a wrapper that exports one.  Spelt
    # out rather than looped, so the option strings are literals a reader --
    # and the contract test -- can find without running anything.
    parser.add_argument("--no-verbose", dest="no_verbose", action="store_true")
    parser.add_argument("--no-terse", dest="no_terse", action="store_true")
    parser.add_argument("--no-quiet", dest="no_quiet", action="store_true")
    parser.add_argument("--no-debug", dest="no_debug", action="store_true")
    parser.add_argument("--color", choices=("auto", "always", "never"))
    parser.add_argument("--no-color", dest="color", action="store_const",
                        const="never")
    parser.add_argument("-h", "--help", action="store_true")
    parser.add_argument("-V", "--version", action="store_true")
    return parser


def resolve_volume(prefix, options, settings=None):
    """Loudest wins within one source; a later source supplies a level only
    where every earlier one neither named one nor refused it.

    The sources are the command line, the environment and the configuration
    files, in that order.  Loudest-wins does not cross them: `--quiet`
    beats `verbose = true`, because the command line is the nearer
    statement, not the quieter one.

    Each --no- flag refuses exactly its own level, and a refusal is not
    itself a level.  `--no-quiet` alone leaves NORMAL; `--no-quiet` with
    DEBUG set in the environment leaves DEBUG, because the caller said what
    they did not want and nothing about what they did.  A level named and
    refused in the same command line is refused: the negation is the more
    specific statement, and argparse does not report which came last.  A
    level the environment sets false is refused in the files the same way.
    """
    if options.debug and not options.no_debug:
        return DEBUG
    if options.verbose and not options.no_verbose:
        return DEBUG if options.verbose > 1 else VERBOSE
    if options.quiet and not options.no_quiet:
        return QUIET
    if options.terse and not options.no_terse:
        return TERSE
    refused = {"debug": options.no_debug, "verbose": options.no_verbose,
               "quiet": options.no_quiet, "terse": options.no_terse}
    levels = (("debug", DEBUG), ("verbose", VERBOSE), ("quiet", QUIET),
              ("terse", TERSE))
    sources = [lambda name: env_flag(prefix, name.upper())]
    if settings is not None:
        sources.append(settings.get)
    for said in sources:
        stated = {name: said(name) for name, _ in levels}
        for name, level in levels:
            if not refused[name] and stated[name]:
                return level
        for name, _ in levels:
            refused[name] = refused[name] or stated[name] is False
    return NORMAL


def settle_repeated(prefix, options, repeated, settings=None):
    """Fill every repeatable option nothing on the command line set.

    The environment carries one value per line, since a value such as a
    regular expression may contain any other separator.  The command line
    replaces the environment rather than adding to it, as every other
    option does, and the environment replaces a file's array.

    Apart from `settle`, which calls this for an extractor, the caller is a
    command whose other options are not an extractor's and which therefore
    settles the rest itself.
    """
    settings = settings or Settings()
    for name, metavar_of in repeated:
        if getattr(options, name) is None:
            raw = env_value(prefix, name.upper())
            if raw is None:
                listed = list(settings.get(name, []))
            else:
                listed = [line for line in raw.splitlines() if line]
            setattr(options, name,
                    [native_path(item) for item in listed]
                    if metavar_of == "PATH" else listed)


def settle(prefix, options, flags_off, flags_on, values, gaps=True,
           repeated=(), settings=None):
    """Fill every unset option from the environment, then from the
    configuration files `settings` carries, then its default."""
    settings = settings or Settings()
    always = ("force", "dry_run", "json", "if_changed") \
        + (("strict",) if gaps else ())
    for name in always + tuple(flags_off):
        if getattr(options, name) is None:
            from_env = env_flag(prefix, name.upper())
            setattr(options, name, bool(settings.get(name, False)
                                        if from_env is None else from_env))
    for name in ("redact",) + tuple(flags_on):
        if getattr(options, name) is None:
            from_env = env_flag(prefix, name.upper())
            setattr(options, name, settings.get(name, True)
                    if from_env is None else from_env)
    options.output = native_path(options.output
                                 or env_value(prefix, "OUTPUT")
                                 or settings.get("output"))
    # The family's rule gives every environment setting an option of its
    # own; SOURCE_DATE_EPOCH sits below all three because it is the variable
    # other build tools already export, and a caller who set it meant it for
    # whatever ran, not for this tool in particular.
    for raw, where in ((options.timestamp, "--timestamp"),
                       (env_value(prefix, "TIMESTAMP"),
                        prefix + "TIMESTAMP"),
                       (settings.get("timestamp"), "timestamp"),
                       (os.environ.get("SOURCE_DATE_EPOCH"),
                        "SOURCE_DATE_EPOCH")):
        if raw is not None:
            options.timestamp = parse_timestamp(raw, where)
            break
    else:
        options.timestamp = None
    options.sources = [native_path(name) for name in options.sources]
    for entry in values:
        # The metavar says whether the value is a path.  D24 and D26: all
        # three converting tools took --soffice straight from the command
        # line, so a Cygwin path reached a Windows interpreter untranslated
        # and was reported either as [WinError 2] or, worse, as "is not an
        # executable" -- true about the path, misleading about the binary.
        # native_path is a no-op on anything that already resolves, so
        # translating every PATH-shaped value here costs nothing.
        name, metavar_of = entry if isinstance(entry, tuple) else (entry, "PATH")
        settled = (getattr(options, name) or env_value(prefix, name.upper())
                   or settings.get(name))
        setattr(options, name,
                native_path(settled) if metavar_of == "PATH" else settled)
    settle_repeated(prefix, options, repeated, settings)
    options.color = (options.color or env_value(prefix, "COLOR")
                     or settings.get("color") or "auto")
    if options.color not in ("auto", "always", "never"):
        raise SourceError(f"--color {options.color!r} is not one of "
                          "auto, always, never", EXIT_USAGE)


def run(prog, version, prefix, doc, metavar, extract_one, requires=(),
        flags_off=(), flags_on=(), values=(), argv=None, extra=None,
        json_key="results", gaps=True, repeated=()):
    """The whole of every extractor's main(), given its per-source worker.

    `json_key` is the envelope key of --json output.  It is the tool's own
    plural -- decks, workbooks, documents -- because that is what shipped and
    a caller parsing it should not have to care that the loop moved here.

    The configuration files are read before anything else the run does,
    and a file that is refused ends the run with exit 2 before any source
    is opened.

    `extra` names the install extra to suggest when a library is missing.
    It defaults to the tool's own prefix because the extension, the console
    script, the extra and the module are one token apiece by design; a tool
    whose console name stops matching its extension passes its own.
    """
    extra = extra or prog.split("-")[0]
    parser = build_parser(prog, doc, metavar, flags_off, flags_on, values,
                          gaps, repeated)
    try:
        options = parser.parse_args(argv)
    except SystemExit:
        return EXIT_USAGE

    if options.help:
        print(doc.rstrip())
        return EXIT_OK
    if options.version:
        print(f"{prog} {version}")
        return EXIT_OK

    try:
        settings = configure(prog, prefix, options,
                             config_keys(flags_off, flags_on, values, gaps,
                                         repeated))
        settle(prefix, options, flags_off, flags_on, values, gaps, repeated,
               settings)
        level = resolve_volume(prefix, options, settings)
        pin_timestamp(options.timestamp)
        pin_settings(settings_record(options, flags_off, flags_on, values,
                                     repeated))
    except SourceError as error:
        print(f"{prog}: {error}", file=sys.stderr)
        return error.code

    console = Console(prog, level, options.color)
    # The level this run settled on, said out loud.  A caller who has to
    # work out why a wrapper's exported level is still in force has nothing
    # else to look at, which is the position the --no- flags exist to fix.
    console.debug("volume: %s" % LEVEL_NAMES[level])
    settings.say(console)

    if not options.sources:
        console.error(f"no {metavar.strip('<>')} given; see --help")
        return EXIT_USAGE
    if options.output and not os.path.isdir(options.output):
        console.error(f"--output {options.output!r} is not a directory")
        return EXIT_USAGE

    for module, package in requires:
        try:
            __import__(module)
        except ImportError:
            console.error(f"{package} is not installed; "
                          f"pip install extract-for-ai[{extra}], or run the "
                          f"{prog} wrapper, which builds the venv")
            return EXIT_FAIL

    results, worst = [], EXIT_OK
    for name in options.sources:
        try:
            outcome = extract_one(name, options, console)
            results.append(outcome)
            if gaps and isinstance(outcome, dict) \
                    and not outcome.get("dry_run") \
                    and "gaps" not in outcome:
                # The gate below reads a count the record is not otherwise
                # obliged to carry.  A tool that records gaps and forgets
                # to report them here would accept --strict and never exit
                # 5, and nothing in its run would say so; accdb-extract
                # shipped that way.  A missing key is a defect in the tool,
                # not in the file, and it is refused on every run so the
                # first run finds it.
                console.error(f"{name}: the tool's record carries no gap "
                              f"count, so --strict cannot be honored; this "
                              f"is a defect in {prog}, not in the file")
                worst = max(worst, EXIT_FAIL)
            elif gaps and options.strict and isinstance(outcome, dict) \
                    and outcome.get("gaps"):
                worst = max(worst, EXIT_GAPS)
        except SourceError as error:
            console.error(str(error))
            worst = max(worst, error.code)
        except Exception as error:                            # noqa: BLE001
            console.error(f"{name}: {error}")
            if level >= DEBUG:
                raise
            worst = max(worst, EXIT_FAIL)

    if options.json:
        # The files beside the results: a run whose options came partly
        # from files can be reproduced only by someone told which.
        json.dump({json_key: results, "config": settings.files}, sys.stdout,
                  indent=2, ensure_ascii=False, default=str)
        sys.stdout.write("\n")
    return worst
