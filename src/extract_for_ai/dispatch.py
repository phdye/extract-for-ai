#!/usr/bin/env python3
"""One command, from a folder of mixed documents to trees a reader can route.

Usage:
  extract-for-ai [options] <path>...
  extract-for-ai -h | --help
  extract-for-ai -V | --version

Arguments:
  <path>                    A file, or a directory.  A directory is walked in
                            sorted order; symbolic links are not followed, a
                            directory whose name begins with a dot is not
                            entered, and neither is one that already holds an
                            extracted tree.

Options:
  -o, --output DIR          Root of the mirrored output.  A file found at
                            <path>/sub/x.docx gets its tree at DIR/sub/x/.
                            [default: each tree lands beside its source]
  -j, --jobs N              Run up to N tool processes at once.  [default: 1]
      --tool-timeout SECONDS
                            Give up on a tool that has not finished, per
                            document in its batch.  0 lifts the ceiling;
                            each tool already bounds its own converter.
                            [default: 0]
      --exclude NAME        Skip a directory with this name, at any depth:
                            nothing under it is extracted and no map is
                            written inside it.  Repeatable.  Not passed to
                            the tools, which do not have it.
      --map                 Write MAP.md above the trees.  [default]
      --no-map              Extract without it.
  -f, --force               Replace an existing tree not written by its tool.
      --no-force            Refuse to touch such a tree.  [default]
  -n, --dry-run             Report what would be written; write nothing.
      --no-dry-run          Write.  [default]
  -r, --redact              Passed to every tool.  [default]
      --no-redact           Passed to every tool.
      --if-changed          Leave a tree alone when it was written by this
                            version of this tool, from a source with this
                            digest, under these options.  --force wins.
      --no-if-changed       Re-extract regardless.  [default]
      --strict              Exit 5 when a tool records a gap, or when a file
                            no tool claims was found.
      --no-strict           Report both and exit 0.  [default]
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
      --timestamp WHEN      What generator.generated says: seconds since the
                            epoch, or an ISO 8601 date and time.  Pin it and
                            two runs over an unchanged folder write identical
                            trees.  Below this option sits SOURCE_DATE_EPOCH,
                            and below that the clock.  [default: the clock]
      --config FILE         Read this configuration file and no other.
      --config-stop MODE    Where the search for project files stops.
                            [default: ownership,home]
  -h, --help                This text; exit 0.
  -V, --version             Version; exit 0.

What this command is, and is not:
  It does nothing the eight tools cannot do one at a time.  What it buys is
  the case none of them handles: a folder holding a deck, two workbooks, a
  mail archive and fifteen files that are already text.  Each file goes to
  the tool that reads it, by extension; a file no tool claims is reported as
  `no extractor` rather than passed over in silence, because the output does
  not hold it.

  Options that belong to one tool are not passed through and need not be:
  every tool reads its own layered configuration files and its own
  environment, which is what those were built for.

Exit status:
  0 success.  1 a tool failed, or two files would land on one tree.  2 usage.
  5 --strict, and a gap was recorded or a file was left unread.  Otherwise
  the worst exit status any tool returned.

Environment:
  Every option above has an EXTRACT_FOR_AI_<OPTION> counterpart, uppercased
  with dashes as underscores.  EXTRACT_FOR_AI_EXCLUDE takes one name per
  line, since the command line replaces its list rather than adding to it.
  Precedence: command line, environment, configuration file, built-in
  default.
"""

import concurrent.futures
import json
import os
import sys

from . import __version__
from . import common
from .common import SourceError

PROG = "extract-for-ai"
ENV_PREFIX = "EXTRACT_FOR_AI_"

# Shared with the map, which keeps the same list under its own prefix.  A
# name rather than a path: it is matched against a directory's name at any
# depth, so resolving it against the file that set it would match nothing.
REPEATED = (("exclude", "NAME"),)

# Set by `bin/extract-for-ai` to the directory it sits in.  In a checkout
# each tool has a virtualenv of its own with its own pins, so nothing can
# import two of them into one interpreter and the dispatcher's only way to
# reach a tool is the sibling wrapper.  An installed distribution has no
# wrappers and runs the modules.
WRAPPERS = "EXTRACT_FOR_AI_WRAPPERS"

# What a wrapper's own start-up may cost.  Generous, because the first run of
# a wrapper in a fresh checkout builds a virtualenv from the network.
WARM_TIMEOUT = 900

# What one document may cost the tool reading it, in seconds, with 0 for no
# ceiling -- which is the default.  The thing that actually wedges is a
# converter, and every tool already bounds its own with --convert-timeout; a
# wall-clock default here would instead kill honest work, since a recording
# legitimately takes minutes and a batch takes that many times over.  The
# option is here for a caller who wants the bound anyway, and it is
# multiplied by the size of the batch.
TOOL_TIMEOUT = 0


def settled_timeout(options):
    raw = getattr(options, "tool_timeout", None)
    if raw in (None, ""):
        return TOOL_TIMEOUT
    try:
        return max(0, int(raw))
    except (TypeError, ValueError):
        raise SourceError("--tool-timeout %r is not a number" % raw,
                          common.EXIT_USAGE)

# The tools, in the order a report lists them when nothing else decides.
# The module is named here and its extensions are read off it, so a ninth
# tool joins the table by existing rather than by being added to a list
# somebody has to remember.
TOOLS = (
    ("docx-extract", "docx_extract"),
    ("pptx-extract", "pptx_extract"),
    ("xlsx-extract", "xlsx_extract"),
    ("pdf-extract", "pdf_extract"),
    ("msg-extract", "msg_extract"),
    ("accdb-extract", "accdb_extract"),
    ("screencast-extract", "screencast_extract"),
)


def table():
    """Extension to tool, lowercased, built from the tools themselves.

    A second list is a list that drifts, and the failure it produces is a
    file silently reported as unreadable by a command that holds the tool
    which reads it.  Every module declares NATIVE; the three that convert
    also declare LEGACY.
    """
    found = {}
    for tool, module in TOOLS:
        loaded = __import__("extract_for_ai." + module, fromlist=["NATIVE"])
        for extension in (tuple(getattr(loaded, "NATIVE", ()))
                          + tuple(getattr(loaded, "LEGACY", ()))):
            lowered = extension.lower()
            if lowered in found:
                raise SourceError(
                    "%s and %s both claim %s; the table cannot be built"
                    % (found[lowered], tool, lowered), common.EXIT_FAIL)
            found[lowered] = tool
    return found


def is_a_tree(directory):
    """A directory holding any tool's marker is output, not input."""
    try:
        names = os.listdir(directory)
    except OSError:
        return False
    return any(name == "." + tool for name in names for tool, _ in TOOLS)


def walk(paths, console, exclude=()):
    """Every file to consider, in the order a reader would list them.

    Sorted, so two runs over one folder report in the same order and a
    diff of two reports is about the documents.  Links are not followed:
    a walk that does leaves the paths it was given, and one that loops
    never finishes.
    """
    found = []
    for path in paths:
        if os.path.islink(path):
            console.warn("%s is a symbolic link; not followed" % path)
            continue
        if os.path.isfile(path):
            found.append((os.path.dirname(os.path.abspath(path)), path))
            continue
        if not os.path.isdir(path):
            raise SourceError("%s: no such file or directory" % path)
        root = os.path.abspath(path)
        for base, directories, names in os.walk(root, followlinks=False):
            directories[:] = sorted(
                d for d in directories
                if not d.startswith(".")
                and d not in exclude
                and not os.path.islink(os.path.join(base, d))
                and not is_a_tree(os.path.join(base, d)))
            for name in sorted(names):
                whole = os.path.join(base, name)
                if os.path.islink(whole) or name.startswith("."):
                    continue
                found.append((root, whole))
    return found


class Work(object):
    """One file, the tool that reads it, and where its tree goes."""

    def __init__(self, source, tool, parent, slug):
        self.source = source
        self.tool = tool
        self.parent = parent
        self.slug = slug
        self.record = None
        self.code = None
        self.refused = False

    @property
    def destination(self):
        return os.path.join(self.parent, self.slug)


def plan(found, extensions, output):
    """Work and unhandled files, and refuse a collision before writing.

    Two files that would land on one tree are both refused by name.  Either
    alternative -- last writer wins, or an invented second slug -- puts a
    tree where a reader of the other source expects to find theirs.  The
    tools derive the slug and this does not guess a second one.
    """
    work, unhandled = [], []
    for root, source in found:
        tool = extensions.get(os.path.splitext(source)[1].lower())
        if tool is None:
            unhandled.append(source)
            continue
        if output:
            inside = os.path.relpath(os.path.dirname(os.path.abspath(source)),
                                     root)
            parent = os.path.normpath(os.path.join(output, inside))
        else:
            parent = os.path.dirname(os.path.abspath(source))
        slug = common.slugify(os.path.splitext(os.path.basename(source))[0])
        work.append(Work(source, tool, parent, slug))

    claimed = {}
    for item in work:
        claimed.setdefault(item.destination, []).append(item)
    collisions = {where: items for where, items in claimed.items()
                  if len(items) > 1}
    return work, unhandled, collisions


# Options the dispatcher hands every tool it starts.  Its own --output is
# not among them: the mirrored parent is computed per file and passed as the
# tool's --output.  --jobs and --map belong to this command alone.
PASSED_FLAGS = (("force", "--force", "--no-force"),
                ("dry_run", "--dry-run", "--no-dry-run"),
                ("strict", "--strict", "--no-strict"),
                ("redact", "--redact", "--no-redact"),
                ("if_changed", "--if-changed", "--no-if-changed"))


def passed(options, level):
    """The shared options, settled here and stated to the tool outright.

    Stated rather than left unset: a tool reads its own environment and its
    own configuration files, and a run whose settled value came from this
    command's files must not be overridden by the tool's.
    """
    out = []
    for name, yes, no in PASSED_FLAGS:
        out.append(yes if getattr(options, name) else no)
    out.append("--color")
    out.append(options.color)
    if options.timestamp is not None:
        out.append("--timestamp")
        out.append(options.timestamp.isoformat())
    out.append({common.QUIET: "--quiet", common.TERSE: "--terse",
                common.NORMAL: "--no-quiet", common.VERBOSE: "--verbose",
                common.DEBUG: "--debug"}[level])
    return out


def command_for(tool):
    wrappers = os.environ.get(WRAPPERS)
    if wrappers:
        return ["bash", os.path.join(wrappers, tool)]
    module = dict(TOOLS)[tool]
    return [sys.executable, "-m", "extract_for_ai." + module]


def warm(tools, console):
    """Run each wrapper once, alone, before anything runs in parallel.

    A wrapper builds its virtualenv on first use.  Two first runs of one
    wrapper would both build the same one, into the same directory, at the
    same time.
    """
    if not os.environ.get(WRAPPERS):
        return
    for tool in tools:
        console.detail("warming %s" % tool)
        # Soft: a wrapper that cannot be warmed is a failure the run will
        # report against the documents it was going to read, with the
        # tool's own message, rather than here without one.
        common.run_command(command_for(tool) + ["--version"],
                           WARM_TIMEOUT, "warming " + tool, soft=True)


def invoke(tool, items, options, level, console):
    """One tool, one batch, read back through its --json report.

    The batch shares a --output, so it is one mirrored directory's worth of
    one format.  Returns (exit code, {source: record}); a record missing for
    a document the batch was given is what tells the caller to rerun it
    alone.
    """
    parent = items[0].parent
    if not options.dry_run:
        os.makedirs(parent, exist_ok=True)
    argv = (command_for(tool) + ["--json", "--output", parent]
            + passed(options, level) + [item.source for item in items])
    console.debug("run: %s" % " ".join(argv))
    # Through the one runner in the distribution, which is the only thing
    # that makes a timeout impossible to forget.  The budget is per
    # document, so a batch of twelve gets twelve times one; soft, because a
    # batch that ran out of time is a batch with no result for its
    # documents, which is the case the single rerun below already covers --
    # and there each document gets a budget of its own, so the one that
    # hangs is the one that is lost.
    per_document = options.tool_timeout or 0
    budget = per_document * len(items) if per_document else None
    process = common.run_command(argv, budget,
                                 "%s on %d document(s)" % (tool, len(items)),
                                 soft=True)
    if process is None:
        console.error("%s did not finish within %d seconds"
                      % (tool, budget))
        return common.EXIT_FAIL, {}
    # The tool's diagnostics are its own and belong on this run's stderr.
    # Written whole here rather than streamed, so two tools running under
    # --jobs do not interleave mid-line.
    if process.stderr:
        sys.stderr.write(process.stderr)
        sys.stderr.flush()
    try:
        payload = json.loads(process.stdout)
    except ValueError:
        # A process that died mid-batch wrote no report, or half of one.
        # Not an error here: the caller reruns what is missing.
        return process.returncode, {}
    records = {}
    for key, value in payload.items():
        if key == "config" or not isinstance(value, list):
            continue
        for record in value:
            if isinstance(record, dict) and record.get("source"):
                records[os.path.abspath(record["source"])] = record
    return process.returncode, records


def settle_batch(tool, items, options, level, console):
    """A batch, then whatever it did not account for, one to a process.

    So a document that kills its tool costs that document and not the
    eleven it was batched with.
    """
    worst, seen = invoke(tool, items, options, level, console)
    missing = [i for i in items
               if os.path.abspath(i.source) not in seen]
    if missing and len(items) > 1:
        console.detail("%s returned no result for %d of %d; rerunning them "
                       "one to a process" % (tool, len(missing), len(items)))
        for item in missing:
            code, alone = invoke(tool, [item], options, level, console)
            worst = max(worst, code)
            seen.update(alone)
    for item in items:
        item.record = seen.get(os.path.abspath(item.source))
        if item.record is None:
            item.code = common.EXIT_FAIL
            console.error("%s: %s returned no result; the process did not "
                          "finish" % (item.source, tool))
        else:
            item.code = common.EXIT_OK
    return worst


def batches(work):
    """One batch per tool per mirrored directory, in input order."""
    order, grouped = [], {}
    for item in work:
        key = (item.tool, item.parent)
        if key not in grouped:
            grouped[key] = []
            order.append(key)
        grouped[key].append(item)
    return [(key[0], grouped[key]) for key in order]


def status_of(item):
    if item.record is None:
        return "refused" if item.code == common.EXIT_FAIL and item.refused \
            else "failed"
    if item.record.get("unchanged"):
        return "unchanged"
    if item.record.get("dry_run"):
        return "would write"
    return "extracted"


def report(work, unhandled, console):
    for item in work:
        console.info("%s  %s  %s"
                     % (status_of(item), item.tool, item.source))
    for source in unhandled:
        console.warn("no extractor  %s" % source)


def roots_for(paths, output):
    """Where the maps go: the output root, or every directory that got a
    tree when the trees landed beside their sources."""
    if output:
        return [output]
    found = []
    for path in paths:
        where = os.path.abspath(path if os.path.isdir(path)
                                else os.path.dirname(path))
        if where not in found:
            found.append(where)
    return found


def write_maps(roots, options, console):
    from . import mapper
    worst = common.EXIT_OK
    for root in roots:
        worst = max(worst, mapper.write(root, console, force=options.force,
                                        exclude=options.exclude))
    return worst


def main(argv=None):
    parser = common.build_parser(PROG, __doc__, "<path>",
                                 flags_on=("map",),
                                 values=(("jobs", "N"),
                                         ("tool_timeout", "SECONDS")),
                                 repeated=REPEATED)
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

    try:
        settings = common.configure(
            PROG, ENV_PREFIX, options,
            common.config_keys(flags_on=("map",),
                               values=(("jobs", "N"),
                                       ("tool_timeout", "SECONDS")),
                               repeated=REPEATED))
        common.settle(ENV_PREFIX, options, (), ("map",),
                      (("jobs", "N"), ("tool_timeout", "SECONDS")),
                      repeated=REPEATED, settings=settings)
        level = common.resolve_volume(ENV_PREFIX, options, settings)
    except SourceError as error:
        print("%s: %s" % (PROG, error), file=sys.stderr)
        return error.code

    console = common.Console(PROG, level, options.color)
    console.debug("volume: %s" % common.LEVEL_NAMES[level])
    settings.say(console)

    if not options.sources:
        console.error("no <path> given; see --help")
        return common.EXIT_USAGE
    if options.output and not os.path.isdir(options.output):
        console.error("--output %r is not a directory" % options.output)
        return common.EXIT_USAGE
    try:
        jobs = max(1, int(options.jobs or 1))
    except ValueError:
        console.error("--jobs %r is not a number" % options.jobs)
        return common.EXIT_USAGE
    try:
        budget = settled_timeout(options)
    except SourceError as error:
        console.error(str(error))
        return error.code
    options.tool_timeout = budget

    try:
        extensions = table()
        found = walk(options.sources, console, options.exclude)
    except SourceError as error:
        console.error(str(error))
        return error.code

    work, unhandled, collisions = plan(found, extensions, options.output)
    worst = common.EXIT_OK
    if collisions:
        # Refused, and the rest of the run proceeds: one pair of names must
        # not cost a folder of five hundred documents.
        refused = set()
        for where, items in sorted(collisions.items()):
            console.error("%s would be written from %s; refusing all of them"
                          % (where, ", ".join(sorted(i.source
                                                     for i in items))))
            refused.update(id(item) for item in items)
        for item in work:
            if id(item) in refused:
                item.code = common.EXIT_FAIL
                item.refused = True
        every = list(work)
        work = [item for item in work if id(item) not in refused]
        worst = common.EXIT_FAIL
    else:
        every = list(work)
    prepared = batches(work)
    warm(sorted(set(tool for tool, _ in prepared)), console)
    if jobs > 1 and len(prepared) > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            running = [pool.submit(settle_batch, tool, items, options, level,
                                   console)
                       for tool, items in prepared]
            for future in running:
                worst = max(worst, future.result())
    else:
        for tool, items in prepared:
            worst = max(worst, settle_batch(tool, items, options, level,
                                            console))

    report(every, unhandled, console)

    if options.map and not options.dry_run and work:
        worst = max(worst, write_maps(roots_for(options.sources,
                                                options.output),
                                      options, console))

    if options.strict and unhandled:
        worst = max(worst, common.EXIT_GAPS)

    if options.json:
        json.dump({"documents": [
            {"source": item.source, "tool": item.tool,
             "destination": item.destination, "status": status_of(item),
             "result": item.record} for item in every],
            "unhandled": list(unhandled),
            "config": settings.files}, sys.stdout, indent=2,
            ensure_ascii=False, default=str)
        sys.stdout.write("\n")
    return worst


if __name__ == "__main__":
    sys.exit(main())
