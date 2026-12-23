# What is public, and what it promises

Read when: you are deciding whether to depend on something in this package.

## The three interfaces, ranked by how much they promise

**The tree on disk** promises the most, to the most callers, in any
language. Its rules are in `../tree/compatibility.md`, and `format_version`
is how a consumer knows what it holds.

**The console scripts** — their options, their environment counterparts and
their exit codes — promise next most. The suite drives every tool as a
subprocess through its wrapper, so that surface is certified rather than
described.

**The Python modules** are public and documented here. Import them, call
them, build on them. They are certified less directly than the other two, and
the paragraph below says exactly how far that goes.

## What the Python surface promises

Within a major version, the names on these pages keep their meaning:

    extract_for_ai.__version__
    extract_for_ai.<format>_extract.main(argv=None)
    extract_for_ai.<format>_extract.extract_one(source, options, console)
    extract_for_ai.common.run and everything it composes from
    extract_for_ai.common.Gaps, unit, ABSENT, SourceError
    extract_for_ai.common.manifest_core and the layer-1 helpers
    extract_for_ai.common.FORMAT_VERSION and the EXIT_* constants

A name may gain an optional keyword argument. A name will not change meaning,
lose a parameter, or move module without the major version moving with it.

Anything not on these pages is internal, whatever its spelling. A leading
underscore is a strong signal and its absence is not a promise: the format
opinion inside each extractor module — `read_pages`, `walk_shapes`,
`recover_embedding` and their neighbors — is layer 3, changes with the
format, and is not part of this.

## Where the certification actually lives

The suite never imports a tool to assert on a return value. It drives each
one as a subprocess, so what is checked is the exit code and the tree on
disk. That is deliberate and it stays: a case that imports a function and
asserts on its return certifies something a caller cannot hold the tool to,
and it passes cheerfully while the wrapper, the option parsing or the tree is
broken.

One exception, and it is the relevant one here: `common` is the shared half
rather than a tool, and `test/test_gaps.py` imports it directly.

So the honest statement is this. The `common` facilities are exercised
directly. Each extractor's `main` and `extract_one` are exercised through the
process boundary, which certifies their behavior and not their signatures.
A caller depending on the signatures is depending on this document, which is
maintained, rather than on a test, which would be stronger.

## Version numbers

`extract_for_ai.__version__` is the package version, and it lives in
`__init__.py` and nowhere else. Six files setting it independently agreed by
luck once, and `--version` reporting seven numbers that can disagree is a
diagnosis problem waiting for its first bug report.

`common.FORMAT_VERSION` is the tree format's version, shared by all seven
tools. The two are independent; `../index.md` says why.

## Dependencies

The base install has none. Each format's libraries come from its extra, and a
tool checks its imports before touching a document, exiting 1 with the
`pip install` line when one is missing. A caller importing
`extract_for_ai.pdf_extract` does not pull `pypdf` in at import time — the
import happens inside `extract_one`.
