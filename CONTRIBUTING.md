# Contributing

What a patch has to satisfy, and why each thing is on the list.

## The one rule everything else serves

A tree never implies content it did not read. Whatever a tool could not
recover is named in the manifest rather than silently absent.

Every convention below exists because it protects that sentence, and a change
that weakens it will not be taken however much else it improves.

## Before you write anything

Read `doc/design/Tree-Format.md` and `doc/design/Command-Line.md`. They are
the two things a stranger integrates against, and they are short.

If the change is expensive to undo — a manifest key, an exit code, an option
that ships — it wants a proposal before it wants code. `doc/proposal/` holds
the ones this project has taken, and they are worth reading as examples of
the form: context, goals, non-goals, the design, alternatives considered,
verification criteria, and the decisions with the reasoning that settled
them.

## Running the suite

    python -m pytest test -q

On a checkout, each case drives the wrapper in `bin/`, which builds a
per-tool virtualenv on first use and runs the package from `src/`. The first
run wants the network; later runs do not, until a requirements file changes.

To run the same cases against an installed distribution instead:

    pip install ".[all]"
    EXTRACT_FOR_AI_ENTRY=console python -m pytest test -q

Both must pass. The second is the one a user actually gets.

## What a patch must carry

**A case that failed before it.** Not a case that passes afterwards — one
that was watched failing against the code as it stood, so that what it
asserts is known to be the thing the change fixed. A test written after a fix
tests the fix; a test written before it tests the defect.

**A fix at the root.** Not a wrapper around the symptom, not a re-check of a
guarantee a lower layer already owes, not a special case for a dependency's
bug. Reaching for one of those is a sign the diagnosis stopped early.

**No new option without a line in the tool's `Usage:` block.** A test asserts
that the documented set and the accepted set are identical, in both
directions: an option accepted and undocumented is undiscoverable, and one
documented and unaccepted is a lie.

**Conformance.** `test/test_conformance.py` holds every tool to the
manifest core. If a change makes a tool stop conforming, that is the change
being wrong rather than the test.

## Style

The tools are written for a reader who has met the format before and not this
code. Comments explain why a line is there, never what it does. A comment
that restates the code is deleted on sight; a comment naming the failure a
line prevents is kept even when the line looks obvious.

Prose in documents and commit messages is plain. No decorative adjectives, no
summary that repeats the section above it, no apologies.

Commit bodies say what changed and what it cost. A body that could have been
written without reading the diff is not a body.

## Releasing

The release gate is one sentence, and it is the only one that matters:

> For a folder of mixed documents, every tool produces a tree, and anything
> not recovered is named in the manifest rather than silently absent.

The steps:

1. The suite passes on the designated host, against the checkout and against
   an installed distribution, with the run logged.
2. CI is green on Linux and Windows for the commit about to be tagged.
3. `CHANGELOG.md` has an entry for the version, and the version in
   `src/extract_for_ai/__init__.py` matches it.
4. `python -m build` and `python -m twine check dist/*` pass, and the sdist
   carries nothing it should not.
5. Publish to TestPyPI first, install from there into a clean virtualenv, and
   run every console script.
6. Tag `vX.Y.Z`. The tag is what publishes to PyPI; there is no manual
   upload and no API token anywhere, because the workflow authenticates to
   PyPI by its own identity.

A release cannot be unpublished, only yanked. Step 5 is the one that is
skipped when somebody is in a hurry and the one that catches metadata
mistakes.

## Things that will be refused

A dependency in the base install. Each format's libraries live in that
format's extra; a user who reads one format pays for one format.

A model, a network call, or anything that needs weights. The positioning is
deliberate: deterministic output, pinned dependencies, nothing that phones
anywhere. It is what makes the family installable where the alternatives are
not permitted at all.

Inline output from a model in the body of a tree, under any arrangement. What
a machine guessed and what a document said do not share a field.

A silent fallback. If a tool cannot read something, the tree says so.
