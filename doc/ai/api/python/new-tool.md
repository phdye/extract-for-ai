# Writing a new extractor

Read when: you are adding a format to the family.

Adding a tool means keeping all of the contract, not most of it. A
family where half the tools record what they lost is worth much less than
none, because a consumer cannot tell which half it is holding.

## The skeleton

    """Render a <thing> into a file tree an AI agent can read.

    Usage:
      <name>-extract [options] <thing>...
    ...
    """
    from extract_for_ai import __version__, common
    from extract_for_ai.common import SourceError

    PROG = "<name>-extract"
    ENV_PREFIX = "<NAME>_EXTRACT_"
    MARKER = ".<name>-extract"
    BODY = "<noun>.md"
    NATIVE = (".<ext>",)

    def extract_one(source, options, console):
        ...
        return {"source": source, "destination": destination,
                "units": len(units), "gaps": len(gaps),
                "sha256": manifest["source"]["sha256"]}

    def main(argv=None):
        return common.run(PROG, __version__, ENV_PREFIX, __doc__, "<thing>",
                          extract_one, requires=(("lib", "the-pypi-name"),),
                          json_key="<plural>", argv=argv)

Then a `[project.scripts]` entry and an optional-dependency extra in
`pyproject.toml`, both named for the extension.

## The naming rule

The extension, the console script, the install extra and the module are one
token apiece. A user holding a file with `.rtf` in its name can then guess
`rtf-extract`, `extract-for-ai[rtf]` and `extract_for_ai.rtf_extract` without
reading anything.

One exception stands: `screencast-extract` is named for what it reads,
because a recording has no one extension, and its extra and module are
`screencast` and `screencast_extract`. Name a new tool for its extension
unless the same is true of its format.

This rule is stated and not checked. Nothing fails when the four stop
agreeing.

## What the tool owes

One tree per document, reseeded. Use `prepare_destination`. Never merge into
an existing tree, and never replace a directory the tool did not write unless
`--force` says so.

The marker first. `prepare_destination` writes it, with the `body:` line.

The four manifest keys, through `manifest_core`. Do not assemble them by
hand; the helper is what makes the core true by construction rather than by
review.

Gaps. Whatever the format hides, the tree says so and the manifest counts it.
Silence reads as absence, and absence is a lie when the content was simply
unreachable. Every image or embedded file you write out carries an
`uninterpreted` row; anything the document holds and the tree does not
carries an `unextracted` one. `gap.md` is the producing side.

The count, in the record. `extract_one` returns `"gaps": len(gaps)` on every
record that is not a dry run, because that count is the only thing `run` can
decide exit 5 on. Omit it and your first run is refused, naming your tool as
the defect's owner. `option.md` says why the check is there, and the short
version is that the sixth tool shipped without the key and nothing noticed
for as long as it took somebody to read the loop.

The shared option set, through `build_parser` or `run`, with `--no-`
counterparts on everything and a `<NAME>_EXTRACT_` counterpart for every
option.

The exit codes, unmodified: 2 for a wrong extension, 3 for a missing
converter, 4 for a file that is what it claims and will not parse, 5 only
under `--strict`.

A ceiling, if the format can be asked for an unbounded amount of work.
Follow `--rows` — an option with a documented default, zero lifts it, and
what was not read becomes a gap naming the option that raises it.

Its own page under `doc/design/tool/`, and one apiece under
`doc/ai/cli/tool/` and `doc/ai/api/tree/format/`.

## Where the format opinion goes

Layer 3, inside your module, shared with nobody. Reuse from `common` is à la
carte: take what fits and compose the rest yourself. If a shared function
needs a new parameter whose only job is to preserve your behavior, the
abstraction is one caller behind reality; record it, and at three such
parameters split the function rather than widening it again.

## Tests

The suite drives every tool as a subprocess through its wrapper, never by
importing it. What gets certified is the exit codes and the tree on disk,
which is the whole of what a caller can hold a tool to.

Where a fixture the standard library cannot write stands between a case and
that interface, replace the third-party library underneath the tool rather
than reaching past it. Two existing tools do exactly that.

The bar, for any new tool: tree shape, marker, manifest fields, exit codes,
and reseed idempotency, which means running twice produces a byte-identical
tree.

Add one more, and do not skip it because `run` now refuses a missing gap
count. That refusal catches an absent key and nothing else; a tool returning
`"gaps": 0` unconditionally passes every check in the repository. What
catches it is a fixture that produces a gap and a case asserting exit 5 under
`--strict` and 0 without. Every tool needs its own, because the fixture is
format opinion and cannot be shared.
