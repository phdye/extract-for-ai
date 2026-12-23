#!/usr/bin/env python3
"""A layer above the trees, so a reader with a question finds the right one.

Usage:
  extract-for-ai-map [options] <directory>...
  extract-for-ai-map -h | --help
  extract-for-ai-map -V | --version

Arguments:
  <directory>               A directory holding extracted trees, or holding
                            directories that do.

Options:
      --check               Write nothing.  Exit 1 naming every map that is
                            missing, out of date, or left behind by content
                            that has gone.
  -f, --force               Replace a MAP.md this tool did not write.
      --no-force            Refuse to touch one.  [default]
      --exclude NAME        Skip a directory with this name, at any depth:
                            no map inside it, no row for it, and nothing
                            under it counted.  What is already there is
                            left alone.  Repeatable.  Nothing is excluded
                            unless this says so.
  -v, --verbose             More detail; repeatable.
  -t, --terse               Minimal output.
  -q, --quiet               Errors only.
  -d, --debug               Trace output; implies --verbose.
      --color WHEN          auto | always | never.  [default: auto]
      --no-color            Alias for --color never.
      --config FILE         Read this configuration file and no other.
      --config-stop MODE    Where the search for project files stops.
                            [default: ownership,home]
  -h, --help                This text; exit 0.
  -V, --version             Version; exit 0.

Why this exists:
  A tree says everything about one document and nothing about which document
  to open.  A manifest is often at least as large as its body, so a reader
  who opens manifests to choose pays more than a reader who opens bodies.  A
  row per tree costs far less than either, which is what this writes.

  Each row also says what the document is, in one line quoted from the body
  or copied from `<slug>.describe.md` beside the tree, whose first line says
  who wrote it.  Nothing in a map is composed: a title is most often the
  filename, which routes only a reader who knows the names.

  The counts are taken from the files, never from the manifests, so a map is
  right for a tree written by any release.  There is no clock in a map and no
  absolute path, and the rows are sorted, so a map is a function of the files
  below it and two runs write the same bytes.

Exit status:
  0 success.  1 a map could not be written, a sidecar was refused, or
  --check found a map wrong.  2 usage.

Environment:
  Every option above has an EXTRACT_FOR_AI_MAP_<OPTION> counterpart,
  uppercased with dashes as underscores.  EXTRACT_FOR_AI_MAP_EXCLUDE takes
  one name per line, since the command line replaces its list rather than
  adding to it.  Precedence: command line, environment, configuration file,
  built-in default.

Configuration files:
  Read least specific first; each overrides only the keys it sets.

    /etc/extract-for-ai-map.conf
    <dir>/extract-for-ai-map/config.toml
    <dir>/extract-for-ai-map/conf.d/*.toml
        for each <dir> in $XDG_CONFIG_DIRS, the first entry last
        [default: /etc/xdg]
    ~/.extract-for-ai-map.toml
    $XDG_CONFIG_HOME/extract-for-ai-map/config.toml
    $XDG_CONFIG_HOME/extract-for-ai-map/conf.d/*.toml
        [default: ~/.config]
    .extract-for-ai-map.toml in the working directory and each parent the
        walk reaches, the nearest last

  Each file is TOML, keyed by the option names with underscores:

    exclude = ["a"]
    force = true

  A flag takes true or false and a repeatable option an array of strings.
  A file naming a key this command does not have is exit 2, so a file
  written for an extractor is refused here rather than half obeyed.
"""

import argparse
import os
import re
import sys

from . import __version__
from . import common

PROG = "extract-for-ai-map"
ENV_PREFIX = "EXTRACT_FOR_AI_MAP_"

# The one option this command takes more than once.  A name, not a path:
# it is matched against a directory's name at any depth, so resolving it
# against the file that set it would match nothing.
REPEATED = (("exclude", "NAME"),)

MAP = "MAP.md"

# The first line of every map this tool writes.  A MAP.md without it is
# somebody's own document and is refused rather than replaced: the tool that
# reseeds trees wholesale must not treat a hand-written file as derived.
MARK = ("<!-- Written by extract-for-ai-map. Derived from the files below "
        "it; do not hand edit. -->")

PREAMBLE = (
    "Read this file, then the map in the directory you want, then the body "
    "of one tree.",
    "A tree's body is the whole document; its units are the document in "
    "parts.",
    "Characters are of the file as written; divide by four for tokens, to "
    "first order.",
)

TREE_HEAD = ("| slug | title | description | body | characters | units "
             "| largest unit | gaps |")
TREE_RULE = "| --- | --- | --- | --- | ---: | ---: | ---: | --- |"
FILE_HEAD = "| file | bytes | heading |"
FILE_RULE = "| --- | ---: | --- |"
INDEX_HEAD = "| directory | trees | files | characters |"
INDEX_RULE = "| --- | ---: | ---: | ---: |"

# What a description costs a row, at most.  The route a reader takes is
# bounded at eight thousand characters and the largest directory measured
# held 38 trees, so a hundred apiece leaves room; anything longer is the
# sidecar's to say in full.
CAP = 100

# Below this a sentence is a label, a caption or a stray cell rather than
# something that says what the document is.
FLOOR = 30

# A sidecar: `DIR/<slug>.describe.md`, beside the tree and never inside it.
DESCRIBE = ".describe.md"
PROVENANCE = "Written by "

# Lines that open a document without describing it, read off one corpus on
# 2026-09-18.  A workbook, a database and a mail message all open with one
# of these, and so does the property table a common family of documents
# writes under its first section heading.
# The excerpt steps over them to the prose below rather than stopping, so
# the list decides what is passed by and never what is published.  It is
# short on purpose and will grow; growing it is a case beside the map's
# others and nothing else.
FURNITURE = re.compile(r"""(?x)
      ^ (?: Sent | From | To | Received | Subject ) :
    | ^ Page \s+ \d+ \s* $
    | ^ \d+ [.)]? \s* $
    | ^ [|<!*`\[-]
""")

SENTENCE = re.compile(r"(.*?[.!?])(?:\s|$)")

# Every character `str.splitlines()` ends a line at.  Inside a markdown line
# all but the newline are inline whitespace, and a cell is written as one
# line, so each becomes a space there: a reader who splits the map the way
# Python does must not find a row broken in two.
BREAKS = re.compile("[\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]")


def lines_of(text):
    """The lines of a markdown body: what a newline delimits, with the
    carriage return of a CRLF ending taken off.

    Not `str.splitlines()`, which also ends a line at a vertical tab, a form
    feed and the Unicode separators.  PowerPoint writes the vertical tab as
    its in-shape line break, and a markdown renderer reads it as a space, so
    splitting there makes the tail of a heading look like prose under it.
    Every reader in this module goes through here, so the title and the
    description cannot disagree about where a heading ended."""
    return [line[:-1] if line.endswith("\r") else line
            for line in text.split("\n")]


def read_lines(path):
    """`lines_of` the file, read without newline translation, so a lone
    carriage return stays inside its line as well."""
    with open(path, encoding="utf-8", newline="") as handle:
        return lines_of(handle.read())


def cell(text):
    """A pipe in a heading would end the column it sits in.  The headings
    come out of bodies the tools wrote from documents somebody else wrote,
    so they are text and not markup."""
    return BREAKS.sub(" ", str(text).replace("|", "\\|")).strip()


def shown(path, root):
    """A path as a map spells one: relative, and with forward slashes
    whatever the interpreter's own separator is."""
    return os.path.relpath(path, root).replace(os.sep, "/")


def characters(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return len(handle.read())
    except OSError:
        return 0


def first_heading(path):
    try:
        lines = read_lines(path)
    except OSError:
        return ""
    for line in lines:
        if line.startswith("#"):
            return line.lstrip("#").strip()
    return ""


def clip(text):
    """`text` at CAP characters, cut at a word, with an ellipsis where it
    was cut.  A character cut lands mid-word and reads as damage."""
    if len(text) <= CAP:
        return text
    head = text[:CAP - 3].rsplit(" ", 1)[0].rstrip(" ,;:")
    return head + "..."


def sentence(text):
    """The first sentence of `text`, or "" where what is there is too short
    to be a description."""
    match = SENTENCE.match(text)
    found = (match.group(1) if match else text).strip()
    return "" if len(found) < FLOOR else clip(found)


def excerpt(path):
    """The sentence a body offers about itself, or "".

    The first heading is the title, and in most trees measured it is
    the source filename or the default the converting library writes, so it
    says no more than the slug does.  What describes the document is the
    prose under the heading after it, past the `Source:` preamble every
    extractor writes.  Nothing here composes: the sentence is the file's,
    cut and not rewritten.

    Furniture above that prose is stepped over, not stopped at.  Often the
    section opens with a property table and the sentence sits below it, which the rule that stopped never reached.  The scan stays
    inside the section: prose under the next heading describes that
    section, and a row that quotes it says something false about the
    document.  A body with one heading is read under that one, since a
    tool that wrote no second heading still wrote the document under the
    first.
    """
    try:
        lines = read_lines(path)
    except OSError:
        return ""
    headings = [n for n, line in enumerate(lines) if line.startswith("#")]
    if not headings:
        return ""
    found = []
    preamble = False
    for line in lines[(headings[1] if len(headings) > 1 else headings[0]) + 1:]:
        text = line.strip()
        if not text:
            if found and not lead_in(found):
                break
            # A paragraph that ends in a colon introduces what follows and
            # states nothing itself.  It is furniture that arrived as prose,
            # and the scan steps over it the way it steps over a table.
            found = []
            preamble = False
            continue
        if text.startswith("#"):
            break
        # Above the second heading the preamble is out of reach, but a body
        # with one heading is read under it, and the preamble wraps: the
        # continuation is prose by every test below and says nothing about
        # the document.  The whole paragraph goes, not the first line.
        if text.startswith("Source: "):
            preamble = True
            continue
        if preamble:
            continue
        if FURNITURE.match(text):
            # Above the prose it is skipped; below, it ends the block, the
            # way a blank line does -- unless the block was a lead-in to it.
            if found and not lead_in(found):
                break
            found = []
            continue
        found.append(text)
    return sentence(" ".join(found)) if found and not lead_in(found) else ""


def lead_in(block):
    """Whether a paragraph introduces what follows rather than saying
    anything: `The purpose of this document is:`.  Only a paragraph that
    ends there is one; a colon followed by more prose on the same paragraph
    is a sentence with a colon in it."""
    return block[-1].endswith(":")


def sidecar(directory, slug):
    """What somebody wrote about this tree, as `(prose, problem)`.

    The file is `DIR/<slug>.describe.md`, beside the tree rather than in
    it: a tree is reseeded whole on every run, so a file the tools did not
    write inside one is either destroyed by the reseed or a difference
    `--if-changed` was never built to read.

    Its first line says who wrote it and is not copied anywhere.  A map is
    the one file a reader is told to trust before opening anything else, so
    a line in it whose author is unknowable is refused rather than
    published; a reader who wants the provenance opens the sidecar, which
    the files table already lists.
    """
    path = os.path.join(directory, slug + DESCRIBE)
    if not os.path.isfile(path):
        return "", None
    try:
        lines = read_lines(path)
    except OSError:
        return "", ("unreadable", path)
    head = lines[0].strip() if lines else ""
    if not head.startswith(PROVENANCE) or head == PROVENANCE.strip():
        return "", ("refused", path)
    for line in lines[1:]:
        if line.strip():
            return clip(line.strip()), None
    return "", None


def marker_of(directory):
    """The tool that owns this tree, and the file its marker names as the
    body, or None where the directory is not a tree."""
    try:
        names = os.listdir(directory)
    except OSError:
        return None
    for name in names:
        if not name.startswith(".") or not name.endswith("-extract"):
            continue
        body = None
        try:
            with open(os.path.join(directory, name), encoding="utf-8") as fh:
                for line in fh:
                    if line.startswith("body: "):
                        body = line[len("body: "):].strip()
        except OSError:
            return None
        if body:
            return name[1:], body
    return None


def read_manifest(directory):
    import json
    try:
        with open(os.path.join(directory, "manifest.json"),
                  encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def unit_files(directory, manifest):
    """Every markdown file a manifest names as a unit, wherever it files
    them.  A unit is an entry with a `markdown` key; four tools keep one
    array of them, one keeps two and one keeps three."""
    for value in manifest.values():
        if not isinstance(value, list):
            continue
        for entry in value:
            if isinstance(entry, dict) and entry.get("markdown"):
                yield os.path.join(directory, entry["markdown"])


class Tree(object):
    """One tree, as a row.  Everything counted here is counted from the
    files; the manifest is asked only for what it alone knows."""

    def __init__(self, directory, tool, body):
        self.slug = os.path.basename(directory)
        self.tool = tool
        self.body = body
        manifest = read_manifest(directory)
        self.characters = characters(os.path.join(directory, body))
        units = [characters(path) for path in unit_files(directory, manifest)]
        self.units = len(units)
        self.largest = max(units) if units else 0
        rows = manifest.get("gaps")
        self.gaps = len(rows) if isinstance(rows, list) else None
        heading = first_heading(os.path.join(directory, body))
        # The heading is the title where it says more than the slug already
        # does.  Where a document nobody titled carries the filename as its
        # heading -- which is what Office writes -- the slug is the same
        # word twice, so the slug stands alone.  The extension has to come
        # off first: a tree is named for the stem, so `charter.docx`
        # slugifies to `charter-docx` and the comparison misses every
        # filename it was written to catch.
        self.title = "" if (not heading
                            or common.slugify(heading) == self.slug
                            or common.slugify(
                                os.path.splitext(heading)[0]) == self.slug
                            ) else heading
        # Whoever imported the document gets the last word; the body speaks
        # only where nobody did.  An empty cell is an empty cell, and the
        # sidecar is the remedy the reader has.
        prose, self.problem = sidecar(os.path.dirname(directory), self.slug)
        if self.problem and self.problem[0] == "refused":
            self.description = ""
        else:
            self.description = prose or excerpt(
                os.path.join(directory, body))

    def row(self):
        return "| %s | %s | %s | %s | %d | %d | %d | %s |" % (
            cell(self.slug), cell(self.title), cell(self.description),
            cell(os.path.join(self.slug, self.body).replace(os.sep, "/")),
            self.characters, self.units, self.largest,
            "-" if self.gaps is None else self.gaps)


class Directory(object):
    """What one directory holds, and the map it is owed."""

    def __init__(self, path, root):
        self.path = path
        self.relative = os.path.relpath(path, root).replace(os.sep, "/")
        self.trees = []
        self.files = []
        self.problems = []

    @property
    def characters(self):
        return sum(tree.characters for tree in self.trees)

    def holds_anything(self):
        return bool(self.trees or self.files)

    def tables(self):
        out = []
        if self.trees:
            out.append("## Trees")
            out.append("")
            out.append(TREE_HEAD)
            out.append(TREE_RULE)
            out.extend(tree.row() for tree in self.trees)
            out.append("")
        if self.files:
            out.append("## Files")
            out.append("")
            out.append(FILE_HEAD)
            out.append(FILE_RULE)
            for name, size, heading in self.files:
                out.append("| %s | %d | %s |" % (cell(name), size,
                                                 cell(heading)))
            out.append("")
        return out


def survey(root, exclude=()):
    """Every directory at or below `root` that holds a tree or a file, with
    what it holds.  A tree is not walked into: what is inside it is the
    tree's own business and the manifest indexes it.

    A directory whose name the caller excluded is not entered and gets no
    row.  The root itself is never tested against the list: the caller
    named it outright."""
    found = {}
    for base, directories, names in os.walk(root, followlinks=False):
        here = Directory(base, root)
        kept = []
        for name in sorted(directories):
            whole = os.path.join(base, name)
            if (name.startswith(".") or os.path.islink(whole)
                    or name in exclude):
                continue
            owner = marker_of(whole)
            if owner is None:
                kept.append(name)
                continue
            tree = Tree(whole, owner[0], owner[1])
            if tree.problem:
                here.problems.append(tree.problem)
            here.trees.append(tree)
        directories[:] = kept
        for name in sorted(names):
            whole = os.path.join(base, name)
            if name == MAP or name.startswith(".") or os.path.islink(whole):
                continue
            try:
                size = os.path.getsize(whole)
            except OSError:
                continue
            heading = first_heading(whole) if name.endswith(".md") else ""
            here.files.append((name, size, heading))
        here.trees.sort(key=lambda t: t.slug)
        found[base] = here
    return found


def index_rows(found, root):
    rows = []
    for path in sorted(found):
        here = found[path]
        if not here.holds_anything():
            continue
        rows.append("| %s | %d | %d | %d |"
                    % (cell(here.relative), len(here.trees),
                       len(here.files), here.characters))
    return rows


def head():
    return [MARK, ""] + ["%s  " % line for line in PREAMBLE] + [""]


def render(here, found=None, root=None):
    """The whole of one map.  `found` is given for the root's map, which
    carries the index of everything below as well as its own tables."""
    out = head()
    if found is not None:
        rows = index_rows(found, root)
        if rows:
            out.append("## Directories")
            out.append("")
            out.append(INDEX_HEAD)
            out.append(INDEX_RULE)
            out.extend(rows)
            out.append("")
    out.extend(here.tables())
    return "\n".join(out).rstrip() + "\n"


def wanted(root, exclude=()):
    """Every map that should exist under `root`, as path to content, and
    the directories no map is written for because a sidecar in one was
    refused.  A refused directory keeps whatever map is already there: the
    run failed, and a map rewritten or removed by a failing run is worse
    than a stale one."""
    found = survey(root, exclude)
    refused = set(path for path, here in found.items()
                  if any(kind == "refused" for kind, _ in here.problems))
    maps = {}
    for path, here in found.items():
        if path in refused:
            continue
        if path == root:
            maps[os.path.join(path, MAP)] = render(here, found, root)
        elif here.holds_anything():
            maps[os.path.join(path, MAP)] = render(here)
    return found, maps, refused


def ours(path):
    """Whether the MAP.md at `path` is one this tool wrote."""
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.readline().rstrip("\n") == MARK
    except OSError:
        return False


def existing(root, exclude=()):
    """Every map already on disk under `root`.  An excluded directory is
    not entered, so a map inside one is neither counted nor removed:
    excluded means untouched, and what is in there is the operator's."""
    for base, directories, names in os.walk(root, followlinks=False):
        directories[:] = [d for d in sorted(directories)
                          if not d.startswith(".")
                          and not os.path.islink(os.path.join(base, d))
                          and d not in exclude]
        if MAP in names:
            yield os.path.join(base, MAP)


def write(root, console, force=False, check=False, exclude=()):
    """Write, or check, every map at and below `root`.  Returns an exit
    status."""
    root = os.path.abspath(root)
    if not os.path.isdir(root):
        console.error("%s is not a directory" % root)
        return common.EXIT_USAGE
    found, maps, refused = wanted(root, exclude)
    worst = common.EXIT_OK

    for path in sorted(found):
        for kind, where in found[path].problems:
            if kind == "refused":
                console.error("%s does not open with a line naming who wrote "
                              "it; nothing was copied from it" % where)
                worst = max(worst, common.EXIT_FAIL)
            else:
                console.warn("%s could not be read; its row falls back to "
                             "the body" % where)

    for path in sorted(maps):
        text = maps[path]
        there = os.path.exists(path)
        if there and not ours(path) and not force:
            console.error("%s was not written by %s; pass --force to replace "
                          "it" % (path, PROG))
            worst = max(worst, common.EXIT_FAIL)
            continue
        current = there and open(path, encoding="utf-8").read() == text
        if check:
            if not there:
                console.error("%s is missing" % path)
                worst = max(worst, common.EXIT_FAIL)
            elif not current:
                console.error("%s is out of date" % path)
                worst = max(worst, common.EXIT_FAIL)
            continue
        if current:
            console.detail("%s is current" % path)
            continue
        common.write_text(path, text)
        console.info("wrote %s" % shown(path, root))

    for path in existing(root, exclude):
        if path in maps or not ours(path):
            continue
        if os.path.dirname(path) in refused:
            continue
        # The content under it has gone, so the map is a description of
        # nothing.  Left behind, it is the one file in the tree that lies.
        if check:
            console.error("%s describes a directory that no longer holds "
                          "anything" % path)
            worst = max(worst, common.EXIT_FAIL)
            continue
        os.remove(path)
        console.info("removed %s" % shown(path, root))
    return worst


def build_parser():
    parser = argparse.ArgumentParser(
        prog=PROG, description=__doc__, add_help=False,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sources", nargs="*", metavar="<directory>")
    parser.add_argument("--check", action="store_true", default=None)
    parser.add_argument("-f", "--force", dest="force", action="store_true",
                        default=None)
    parser.add_argument("--no-force", dest="force", action="store_false")
    parser.add_argument("--exclude", metavar="NAME", action="append")
    parser.add_argument("-v", "--verbose", action="count", default=0)
    parser.add_argument("-t", "--terse", action="store_true")
    parser.add_argument("-q", "--quiet", action="store_true")
    parser.add_argument("-d", "--debug", action="store_true")
    parser.add_argument("--color", choices=("auto", "always", "never"))
    parser.add_argument("--no-color", dest="color", action="store_const",
                        const="never")
    parser.add_argument("--config", metavar="FILE")
    parser.add_argument("--config-stop", dest="config_stop", metavar="MODE")
    parser.add_argument("-h", "--help", action="store_true")
    parser.add_argument("-V", "--version", action="store_true")
    return parser


def main(argv=None):
    parser = build_parser()
    try:
        options = parser.parse_args(argv)
    except SystemExit:
        return common.EXIT_USAGE
    if options.help:
        print(__doc__.rstrip())
        return common.EXIT_OK
    if options.version:
        print("%s %s" % (PROG, __version__))
        return common.EXIT_OK

    # Not common.settle: that one fills an extractor's options and this
    # command has none of them.  What the two share is the layered files
    # and the repeatable option, which are the pieces that would otherwise
    # be written twice and drift.
    try:
        settings = common.configure(
            PROG, ENV_PREFIX, options,
            common.config_keys(flags_off=("check", "force"), gaps=False,
                               repeated=REPEATED, shared={}))
        for name in ("force", "check"):
            if getattr(options, name) is None:
                from_env = common.env_flag(ENV_PREFIX, name.upper())
                setattr(options, name,
                        bool(settings.get(name, False) if from_env is None
                             else from_env))
        common.settle_repeated(ENV_PREFIX, options, REPEATED, settings)
        options.color = (options.color
                         or common.env_value(ENV_PREFIX, "COLOR")
                         or settings.get("color") or "auto")
        options.no_verbose = options.no_terse = False
        options.no_quiet = options.no_debug = False
        level = common.resolve_volume(ENV_PREFIX, options, settings)
    except common.SourceError as error:
        print("%s: %s" % (PROG, error), file=sys.stderr)
        return error.code
    console = common.Console(PROG, level, options.color)
    settings.say(console)

    if not options.sources:
        console.error("no <directory> given; see --help")
        return common.EXIT_USAGE
    worst = common.EXIT_OK
    for where in options.sources:
        worst = max(worst, write(common.native_path(where), console,
                                 options.force, options.check,
                                 options.exclude))
    return worst


if __name__ == "__main__":
    sys.exit(main())
