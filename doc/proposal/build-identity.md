# A tree says which code wrote it

Status: proposal, awaiting acceptance
Date: 2026-12-23
Analyzed against: `main` at `0fcccfb`, version 1.5.1
Related: `doc/design/decisions/0002-the-tree-format-carries-a-version.md`,
`doc/proposal/pypi-readiness.md`

## Context and scope

A manifest makes two claims about where it came from. `format_version` says
which shape the envelope has. `generator.version` names the release. Neither
says which code ran, and that is the question a consumer holding a few
hundred trees asks first: which of these are behind the tools I have now?

Two reports from consumers show the gap in practice. In the first, a tool
carrying a fix reported the version that had been documented as lacking it,
so a reader working out which of two diverging copies held the fix got the
wrong answer from the only field that could have told them. In the second, a
corpus re-extracted every tree with no `format_version` and left alone every
tree that had one, and some of those it left alone were behind: written after
the envelope was versioned, before a tool began recording a kind of gap. The
field was accurate and answered a different question.

The package's own `--if-changed` makes the same mistake, mechanically.
`common.tree_is_current` (`src/extract_for_ai/common.py`, at the ref above)
treats a tree as current when the marker, the tool name, `generator.version`,
`generator.settings` and `source.sha256` all agree with the running tool. A
fix that lands without a version bump therefore leaves every tree it should
have changed in place, and says so: "is current; leaving it alone". Between
releases that is the normal case, since the version moves once per release
and the changelog's unreleased heading collects every commit in between.

This proposal settles what a manifest records about its code, how
`--if-changed` uses it, and what a consumer may rely on. It changes the
published tree format and the documented Python API's manifest contract,
both of which outlive the release that writes them, which is why it is a
proposal rather than a commit.

## Goals

1. Two trees written by different code carry different identities, whatever
   the version says, and two trees written by the same code carry the same
   one, whether the code ran from a checkout or an installed wheel, on
   Windows or POSIX.
2. `--if-changed` rebuilds a tree written by other code.
3. A consumer can decide which trees to re-extract by comparing fields,
   without re-extracting anything to find out.
4. Pinned runs stay byte-identical: two runs of one code over one document,
   with `--timestamp` or `SOURCE_DATE_EPOCH`, still write the same tree.

## Non-goals

- Telling a consumer whether new code would write different *content*. The
  identity says the code differs; only a run says whether the output does.
  A comment-only change stales every tree, and that cost is accepted below.
- Attributing a tree to a commit. Useful for a maintainer, and rejected as a
  recorded field for the reasons under "A VCS describe string".
- Declaring which gap kinds each tool can record, so that `gaps: []` from a
  tool that cannot record image gaps reads differently from the same array
  from one that can. The second report asks for it and it is worth doing; it
  is an added field that no reader is wrong to ignore, so it is a two-way
  door and does not need this proposal's weight.
- The other defects in the first report (a title promoted from a default
  document property, a line break that joins words). They are content
  defects with their own fixes.
- Exposing the identity on the command line. The Python function below
  answers the question; a `--version` form is cheap to add later and changes
  a line scripts may parse today.

## The design

### Overview

`generator` gains one key, `code`: the SHA-256 of the package's own source,
computed at run time from the files the interpreter is executing.

    "generator": {
      "name": "pdf-extract",
      "version": "1.6.0",
      "code": "sha256:3f9c...e1",
      "generated": "2027-01-04T10:12:00",
      ...
    }

`--if-changed` compares it instead of relying on `version`, and treats a tree
with no `code` as not current. `generator.version` stays, and is documented
as what it always was: the name of a release, good for reading a changelog
against, not evidence about the code. `format_version` does not move.

### What is hashed

Every file under the `extract_for_ai` package directory that the
distribution installs, which today is fifteen `.py` files and no data files;
bytecode and `__pycache__` are excluded. Each file's bytes are read with
CRLF converted to LF. The digest is taken over one line per file, sorted by
path relative to the package directory:

    <relative path> NUL <sha256 of normalized bytes> LF

and written in the `sha256:` form `settings` already uses for its digests.

The whole package rather than one tool's modules, so a change to `mapper.py`
stales a PDF tree it could not have affected. That costs a consumer some
needless re-extraction, and buys a digest that cannot miss a module imported
late, or only for some documents, which a per-tool set would have to track
by hand.

The line-ending step exists because the same code reaches disk in more than
one form. `.gitattributes` pins `*.py` to LF in a checkout, but a copy made
by another tool, or a patch applied by hand on Windows, need not honor it,
and goal 1 requires the identity to belong to the code rather than to how it
was copied.

### Where it is computed

At run time, once per process, inside `common.generator`. The development
wrappers run the package straight from `src/` with nothing built, so a
stamp written at build time would be absent there and stale in any checkout
edited since. Fifteen small files take milliseconds to hash; verification
criterion 6 measures it rather than asserting it.

`common.code_digest()` becomes public, documented beside `manifest_core`, so
a consumer can ask the installed package for the identity it would write and
compare that against its trees without running an extraction.

### `--if-changed`

`tree_is_current` compares `generator.code` with the running digest in place
of `generator.version`. A tree that has no `code` was written before this
change, and is rebuilt: absence is unknown, and unknown is not current. The
version comparison is dropped rather than kept beside the digest, since a
release bump with no code change (a changelog edit, a packaging fix) would
otherwise rebuild every tree for nothing.

### The reader-visible rule

`compatibility.md` gains a section saying how to decide what to re-extract.
A tree is current for an installation when its `generator.name`,
`generator.code`, `generator.settings` and `source.sha256` equal what that
installation would write for the same document and options. A tree missing
`code` is to be treated as stale. `generator.version` equal on two trees says
they came from builds named alike; it does not say the code was the same.

### Ladder walk

Each fork below was settled with the decision ladder, tiers in its order:
1 correctness, 2 reliability, 3 robustness, 4 battle-tested,
5 diagnosability, 6 flexibility, 7 default, 8 ask. None reached tier 8.

**What identifies the code: version discipline, a source digest, or a VCS
describe string.** Settled at tier 1, correctness, for the digest. A version
is correct only while every change to output carries a bump, and the first
report is a bump that did not happen; no check can catch a forgotten one,
which the report itself concedes. A describe string is a fact about a
repository rather than about code: absent from an installed wheel, changed
by a documentation-only commit, and marked dirty by an edit to a file the
package never reads. The digest is a function of the executed code and
nothing else.

**One digest for the package, or one per tool.** Tier 2, reliability: the
whole package. A per-tool set built from `sys.modules` varies with which
lazy imports a given document triggered, and a set maintained by hand
drifts. Over-approximating costs re-extraction; under-approximating costs a
stale tree reported current, the failure this proposal exists to remove.

**Hash the bytes, or something insensitive to comments.** Tier 1. A digest
of the parsed syntax tree would spare comment-only changes, but `ast.dump`
output differs between Python releases, so the same code would carry two
identities on two interpreters, failing goal 1. Normalized bytes it is.

**Normalize line endings.** Tier 3, robustness: the attributes file already
pins them in a checkout, so normalization only matters where something went
around it, which is exactly where an unnormalized digest would split one
code into two identities.

**Computed at run time, or stamped at build time.** Tier 1: the wrappers
run unbuilt source, where a build stamp is absent or stale.

**Record a describe string anyway, as information.** Tier 2, reliability,
against. It differs between a checkout and a wheel of the same code, and
between two checkouts of one commit when either has an unrelated edit, so a
pinned run would stop writing byte-identical trees (goal 4). Running `git`
from inside an extraction also makes a tree depend on what is on PATH.
Tier 5, diagnosability, argues for it and loses to tier 2, which ranks
above it.

**Keep comparing `version` in `--if-changed`.** Tier 1, against: the digest
already distinguishes every code change, and the version comparison adds
only false rebuilds.

**Advance `format_version`.** Tier 1, decided by the rule decision 0002
already records: the number advances when a reader written against the
previous version would be wrong, and a reader that ignores `generator.code`
is not wrong. It stays at 1.

**Name of the key.** Tier 7, default: `code`, under `generator`, which
already records who wrote the tree; the `sha256:` prefix is the form
`settings` uses for its digests, so a reader meets one convention, not two.

**A separate revision number for "same shape, new field filled".** The
second report's suggestion. Tier 2, against: it is version discipline again,
under another name, and fails the same way the first report shows. The
digest answers the question it was meant to answer.

## Alternatives considered

**Version discipline alone.** Bump the version, at least a patch or a PEP
440 development segment, in every commit that changes output. Cheap, and it
keeps manifests short. It rests on a rule nobody can check, and the reports
behind this proposal are what that rule's failures look like from outside.
The version keeps its meaning as a release name; it does not carry identity.

**A VCS describe string as the identity.** Rejected above at tier 1. It is
the natural choice for a maintainer reading one tree, and the wrong one for
a consumer comparing many, since the same code produces different strings.

**A digest of the output.** Hash the tree a run writes. It says whether two
trees differ, which a consumer can already learn with `sha256sum`; it does
not say whether a tree would differ if re-extracted, which is the question,
without re-extracting.

**A per-tool capability list in place of identity.** Answers whether a tool
can record a kind of gap, not whether its code changed in any other way. It
stays a non-goal, worth doing on its own.

## Cross-cutting concerns

**Compatibility.** An added key under `generator`; existing readers ignore
it, and `compatibility.md` already tells them to. The Python API's
`manifest_core` and `generator` keep their signatures and return one more
key; `code_digest` is new. Within a major version, so the release carrying
it is a minor one.

**Migration of trees on disk.** None of them carries `code`, so the first
`--if-changed` run after upgrading rebuilds every tree once. That is the
honest cost: no tree written so far can say which code wrote it, and nothing
the tools could do now would make that true retroactively.

**Churn in committed trees.** A tree committed beside its document now
changes whenever the package does, even where its content does not. That is
the record being accurate, and a repository that wants less of it can
re-extract less often.

**Security surface.** The digest is of public source. A private fork yields
a digest that says only that it differs. No path, host or account is
recorded, and no process is started.

**Failure.** A package file that cannot be read is a broken installation;
the tool fails at start with exit 1 rather than writing a tree with a
partial or missing identity.

**Rollback.** Removing `code` later would break a consumer that relies on it,
so removal would be a format change. That is what makes this a one-way door.

## Effect on the documents

`doc/ai/api/tree/manifest.md`: the `generator` table gains
`code  the SHA-256 of the package source that ran`, with a paragraph saying
what is hashed and that `version` names a release rather than identifying
code.

`doc/ai/api/tree/compatibility.md`: "When the version moves" is rewritten so
that `generator.version` is a release name and `generator.code` is the
identity; a new section, "Deciding which trees to re-extract", states the
rule above; "You may rely on" gains `generator.code` on trees written by the
release that introduces it, and says absence means stale.

`doc/design/Tree-Format.md` is folded to match, including its account of
what `--if-changed` compares. `doc/ai/api/python/manifest.md` documents
`code_digest`. A decision record, 0014, extracts the settlement, and
`CHANGELOG.md` carries the entry.

## Verification criteria

Each is a command or a case, run with
`python3 -m pytest test -q` on the designated host unless named otherwise.

1. A conformance case holds all seven tools: each manifest's
   `generator.code` matches `^sha256:[0-9a-f]{64}$` and equals
   `common.code_digest()` in the suite's interpreter.
2. A case imports `common` and computes the digest over a copy of the
   package: changing one byte of any module changes it; converting every
   file to CRLF does not; adding a `__pycache__` directory does not.
3. `--if-changed` cases: a tree whose `generator.code` is altered is
   rebuilt; a tree with `code` removed is rebuilt; a tree with only
   `generator.version` altered is left alone; an unaltered tree is left
   alone.
4. The existing pinned-timestamp case still finds two runs byte-identical.
5. A measurement page, `doc/design/measurement/code-digest.md`, records the
   digest from the wrapper and from a wheel built from the same checkout
   and installed into a fresh environment, with a `verdict` line that they
   are equal.
6. The same page records the digest's cost per process, with a `verdict`
   line that it is under 50 ms on the designated host.
7. `ai-docs-check doc/ai` and `test/test_design_docs.py` pass with the
   pages under "Effect on the documents" changed, and decision record 0014
   is in the index.

## Open questions

None blocks acceptance. Whether `--version` should print the digest is left
for a later, separate change, as stated under the non-goals.
