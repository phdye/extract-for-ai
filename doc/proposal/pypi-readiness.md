# Publishing Extract for AI to PyPI

Status: accepted 2026-09-08
Date: 2026-09-08
Analyzed against: the tree as it stood when this proposal was accepted
Related: `doc/proposal/gaps-not-aborts.md`

## Context and scope

Six extractors work, are consistent with each other, and are not a Python
distribution. Nothing here is packaged. There is no `pyproject.toml`, no
package directory, no `__init__.py`, no entry points. Each tool is a bash
wrapper that finds an interpreter, builds a private virtualenv from an exactly
pinned requirements file, then hands over. That design is coherent, and it is
the opposite of an installable package in every respect that matters. A self
installing program owns its environment; an installed one shares whatever
environment it lands in.

So publishing is not a matter of adding files. It changes what the repository
is for, and several of the changes are irreversible once anyone installs the
result: a distribution name, an import path, six console-script names, a
manifest schema all become promises. This proposal settles them together; it
folds in every defect a review of the code found, because two of those
defects would otherwise ship to strangers.

The defects are listed below with their dispositions. What follows is the
design, the trade-offs behind it, an ordered plan with gates.

## Goals

Someone who has never seen this repository installs one command and extracts a
document, on Windows or Linux, without knowing what a virtualenv is.

Every defect the review found is either fixed or recorded as a deliberate
exception, before the first upload rather than after.

The shared half is shared. One fix reaches all six tools.

Testing runs on the designated host, and a machine that has never run these
tools can reproduce the result.

## Non-goals

Rewriting the extractors. The parsing, the tree shape, the manifest contract
stay as they are, except where a defect forces a change.

Lowering the tools' interpreter floor to the suite's. The suite drives the
tools as subprocesses, so it may run on an older interpreter than they do;
the tools keep their own floor, and packaging does not change that.

Adding a seventh extractor, or a library API for calling the extractors in
process. A published package invites both. Neither is in scope, and the
package metadata should not imply either is supported.

Reconciling copies of these tools that have diverged in other repositories.

## The design

### The name, and one distribution

The repository is `extract-for-ai`, titled "Extract for AI", and the
distribution takes the repository's name. The local directory it happens to
sit in is nobody else's business. The import package is `extract_for_ai`.

Console scripts are named for the file extension they read, and renaming
`deck-extract` to `pptx-extract` completes that rule:

    accdb-extract   docx-extract   msg-extract
    pdf-extract     pptx-extract   xlsx-extract

The rename buys more than symmetry. `deck-extract` is already the name of an
unrelated distribution on PyPI, so the old name was the family's one
collision: a user who installed both into one environment would get whichever
wrote its console script last. `pptx-extract` is free. So are the other five
names and `extract-for-ai` itself. Checked by querying the index for each
candidate name; a name reported as having no distribution is free as far as
that query can tell, which is not the same as reserved.

One distribution, one extra per format:

    pip install extract-for-ai[pptx]        # one tool
    pip install extract-for-ai[all]         # all six

The extension, the console script, the extra and the module are one token
apiece. A user who knows the file has a `.pptx` in it can guess every name
without reading anything.

One name runs through the whole thing: the repository, the distribution, the
import package `extract_for_ai`, and, if a dispatcher is added, the command
that reads a mixed batch and hands each file to the right extractor. That
dispatcher is not called `extract`. A console script is a claim on every
user's PATH, PATH is first match wins and silent, and a single common English
verb is not a name this project is entitled to. `extract-for-ai` is typed
rarely, since anyone who knows the file type types the tool for it, so the
length falls where it costs least.

Naming for the extension does understate what each tool reads: `pptx-extract`
also takes `.potx` and `.ppt`, `docx-extract` takes `.dotx` and `.doc`,
`xlsx-extract` takes `.xlsm` and `.xls`, `accdb-extract` takes `.mdb`. The
tool is named for the modern format and converts the older ones. The README
says so per tool already; the long description repeats it.

### The rename, and what moves with it

`PROG`, `ENV_PREFIX` and `MARKER` are one constant each, side by side near
the top of the tool, so the code is a small change. Three things travel with
them.

The marker file becomes `.pptx-extract`. A tree written by the old tool
carries `.deck-extract`, and `prepare_destination` refuses to replace a
directory it did not write, so every existing deck tree would need `--force`.
Recommend the new tool accept the legacy marker as its own for one release and
write only the new one.

The environment prefix becomes `PPTX_EXTRACT_`. Nothing is published, the
audience is one person, and aliasing the old prefix would carry a dead name
into the first release. Clean break, no aliases.

The wrapper, the requirements file, the venv path, one test reference and two
README lines follow mechanically.

`BODY` stays `deck.md`. The tool is named for the format it reads; the body
file is named for what the document is, exactly as `document.md`,
`workbook.md` and `message.md` already are. `DeckError`, `read_slides` and the
`decks` key in `--json` stay as well. A `.pptx` holds a deck, and renaming the
domain vocabulary to match a filename buys nothing and changes an output
contract.

### Repository layout

    pyproject.toml
    src/extract_for_ai/
        __init__.py          version, nothing else
        common.py            what the shared extract_common.py is now
        accdb_extract.py  docx_extract.py  msg_extract.py
        pdf_extract.py    pptx_extract.py  xlsx_extract.py
    test/
    doc/
        design.md            the spec
        proposal/            this document and its successors
        decisions/           decision records, with an index
    bin/                     development wrappers, see below

`src/` rather than a flat package, so tests run against the installed
distribution instead of the working copy that happens to be on `sys.path`.
That matters more here than usual: the suite's whole method is to drive the
tools as subprocesses, and a flat layout makes it easy to test a tree that was
never installed.

Every name typed at a shell uses dashes: the six tools, the distribution, the
dispatcher. Underscores appear only where a dash is impossible — Python module
and package identifiers, and the `PPTX_EXTRACT_` style environment prefixes
that the option standard already fixes. Nothing a user types has an underscore
in it.

The module names carry the `_extract` suffix rather than the bare extension.
`import pptx` inside a file named `pptx.py` is legal under absolute imports
and reads like a defect every time somebody meets it; the same goes for `docx`
and `python-docx`. The suffix also lines the modules up with the console
scripts one for one.

The hyphenated filenames go. `docx-extract.py` is not an importable module
name, which is why three tools reach their shared code by inserting their own
directory on `sys.path` and importing `extract_common` — a trick that works
from a checkout and fails from an installed package, where `__file__` no
longer sits beside the module.

### The shared half, actually shared

`deck-extract`, `docx-extract` and `xlsx-extract` each carry their own copy of
`Console`, the option plumbing, `resolve_volume`, `prepare_destination`,
`slugify`, `sha256_of`, `native_path`, the per-source loop: roughly two
hundred lines apiece. The copies are still identical function by function.
That is luck. One has already drifted, and that drift is a defect leaking
document content.

Consolidation happens before the restructure, after those two tools have
tests. `extract_common.py` says why in its own opening comment: refactoring
working tools with nothing to catch a mistake is the wrong order. That
sequencing is the plan below.

### Dependencies

Exact pins are right for a virtualenv that owns its world and wrong for a
package that must share one. The pins become compatible ranges in package
metadata; the requirements files stay, unchanged in spirit, as the constraint
files that reproduce a known-good environment for development.

| Extra | Requires |
|---|---|
| `docx` | `python-docx>=1.1,<2`, `olefile>=0.47,<0.5` |
| `pptx` | `python-pptx>=1.0,<2` |
| `xlsx` | `openpyxl>=3.1,<4`, `pillow>=11,<12` |
| `pdf` | `pypdf>=5.1,<6`, `pillow>=11,<12` |
| `msg` | `extract-msg>=0.54,<0.55` |
| `accdb` | `pyodbc>=5.2,<6` |
| `all` | every one of the above |

The base install has no third-party dependency at all, and each console script
reports the extra to install when its library is missing. `extract-msg` gets a
narrower ceiling than the others because its API has moved inside minor
versions before.

### One version

Six files set `__version__ = "1.0.0"` independently. They agree by luck. The
version moves to `src/extract_for_ai/__init__.py`, `pyproject.toml` reads it
from there, and every tool reports it. `--version` prints the distribution
version and the tool name, not six numbers that can disagree.

### What happens to the wrappers

They stay, and stop being the installation story. A wrapper's remaining job is
development: build the per-tool venv, install the checkout into it with the
matching extra, run the tool from source. That preserves the idempotent reseed
the wrappers already implement, keeps the Cygwin path translation that the
host needs, stops the README teaching a stranger to run a bash script from a
clone.

The message four of them print when a dependency is missing tells the user to
run `scripts/<tool>`. There is no `scripts/` directory. After this change the
message names the extra to install instead.

### What cannot go in metadata

LibreOffice, for legacy `.doc`, `.ppt`, `.xls`, and a Microsoft Access ODBC
driver matching the interpreter's bitness. Neither is a pip dependency. Both
are handled well at runtime already, and both belong near the top of the long
description rather than in a line near the end of the README.

The two are not equivalent, and `doc/proposal/accdb-without-access.md`
records why: LibreOffice is a free download for every platform, while the
Access Database Engine is a Microsoft product for one, which is what makes
`accdb-extract` Windows-only, unrunnable on the Phase 8 Linux leg, and unable
to read the SQL of the queries it describes. That proposal is tabled and
builds nothing. It is cited here so the constraint is not mistaken for a
settled preference.

### The defects

Every finding, with its disposition.

| # | Defect | Where | Disposition |
|---|---|---|---|
| D1 | Converted `.xls` left in the temp directory on every legacy run | xlsx, legacy conversion | Fix first; `TemporaryDirectory`, as the siblings do |
| D2 | A group shape aborts the whole deck | deck, shape walk | Per `doc/proposal/gaps-not-aborts.md` |
| D3 | An untypeable chart aborts the whole deck | deck, chart reading | Same proposal |
| D4 | `deck-extract` and `docx-extract` have no tests | `test/` | Cases before consolidation |
| D5 | Three tools duplicate the shared module | deck, docx, xlsx | Consolidate after D4 |
| D6 | `sys.path` insertion to reach the shared module | accdb, msg, pdf | Removed by the package layout |
| D7 | Manifests write `source.path`, against `AGENTS.md` | the shared module and three copies | Drop the key; it carries a local absolute path |
| D8 | Dependency error names a directory that does not exist | the shared module, deck, docx, xlsx | Name the extra instead |
| D9 | `--quiet`, `--terse`, `--debug` have no negated form | the shared option parser | Add; the environment can set all three |
| D10 | No tool states the volume and format axes in `--help` | all six | One line per tool |
| D11 | `--output` means a parent directory, not a destination | all six | Keep; record as a deliberate exception |
| D12 | Three catches swallow with no record at any verbosity | xlsx once, pdf twice | Record through the gap mechanism |
| D13 | Three tests import a tool, against `AGENTS.md` | the extractor test module | Move those assertions to the subprocess interface |
| D14 | Exit 3 is never exercised | `test/` | Case with a stubbed converter |
| D15 | No packaging metadata; version in six places | repository root | This proposal |
| D16 | No CI, changelog, contributing guide, coverage, or fuzz corpus | repository root | Phases 7 and 8 |
| D17 | Two accdb cases fail where no ODBC runtime exists | the extractor test module | Skip marker naming the reason |
| D18 | `default=str` missing from the three copies' `json.dump` | deck, docx, xlsx | Removed by consolidation |

### Testing, and where it runs

The suite is good work. It covers four of six tools. Before anything moves,
`deck-extract` and `docx-extract` get cases at the level the other four have:
tree shape, marker, manifest fields, exit codes, reseed idempotency, the two
abort defects.

Three additions apply to all six. A case that asserts each tool's hand-written
`Usage:` block lists exactly the options its parser accepts, because the two
are separate artifacts and nothing keeps them in step. A fuzz corpus, because
all six read untrusted binary documents; that is the case where a silent wrong
answer costs the most. Branch coverage, measured rather than asserted.

CI runs the suite on Linux and Windows for every push. CI is not a substitute
for the host: every gate below is met on the designated host as well, with the
run logged.

### Documents the repository owes

`doc/` is empty. A published project needs a spec that reads as current
(`design.md` in the layout above), decision records with an index
(`decisions/` beside it), a changelog, a contributing guide that says what a
patch must satisfy. The spec comes first and absorbs this proposal once it
lands.

## Alternatives considered

**Six distributions, one per tool.** The cleanest dependency story: install
`pdf-extract`, get exactly `pypdf`. This was dead while `deck-extract` was
taken. With the rename every one of the six names is free, so the fact that
killed it is gone and it has to be argued instead. What kills it now is the
shared module. It would need a seventh distribution that the other six depend
on, so a one-line change to `common.py` becomes two releases and a version
constraint; six changelogs and six version numbers drift apart; and a user who
wants two formats installs two things that must agree about a third. One
distribution with extras costs a pair of brackets.

**One distribution, all six dependency sets required.** Simplest metadata, and
it makes a user who wants `pdf-extract` install `pyodbc`, which needs a system
ODBC runtime to build on some platforms. A failed install of an unrelated
compiled dependency is the worst first impression available.

**Keep the wrappers as the installation story and publish nothing.**
Defensible. The tools work; the review found no defect that packaging alone
fixes. It also means the audience stays at one person, and the two abort
defects stay unfixed because nobody else meets them.

**Publish first, fix the defects in 1.0.1.** Fastest to an upload. It ships a
tool that discards a whole deck when it meets one grouped diagram, which
is common enough that the first bug report writes itself; it ships a
temp-directory leak of document content, which is the kind of defect a
security-minded user will not forgive in a document tool.

**Flat package rather than `src/`.** One less directory level, and the working
copy is importable without installing. That last property is the problem: the
suite would pass against a tree nobody installed, which is the failure the
`sys.path` trick already demonstrates.

**Namespace the console scripts, for example `dx-deck`.** Avoids the
`deck-extract` collision outright. It also renames every command in the
README, every invocation in the wrappers, whatever muscle memory exists, to
prevent a collision that only bites a user who installs an unrelated package
of the same name into the same environment.

## Cross-cutting concerns

**Existing trees on disk.** Dropping `source.path` from the manifest changes
the published schema. Trees written before the change carry the key; readers
must not require it, and `generator.version` distinguishes them. This lands in
the same release as the `gaps` array from the related proposal. The manifest
changes once.

**The marker file.** Renaming the tool renames the marker, which is the one
file the tools use to decide whether a tree is theirs to replace. Open
question 1 settles whether the legacy name is honored for a release. Whichever
way it goes, it is stated in the README rather than discovered by somebody
whose next run refuses to overwrite a tree it wrote yesterday.

**Exit codes and the option surface** are a contract callers may already
depend on. Nothing in this proposal changes an existing code or removes an
option. The additions are the negated volume flags and, from the related
proposal, an opt-in `--strict`.

**The wrappers' idempotency** must survive the change: reseed from the pinned
requirements whenever they are newer than the stamp, never edit a venv in
place. Installing the checkout into the venv is an additional step in the same
reseed, not a reason to keep a venv that drifted.

**Windows and Cygwin.** The path translation through `cygpath`, the hard-coded
LibreOffice locations, the interpreter search all stay. Note for the record
that the suite may run on a Cygwin interpreter while the venvs hold a Windows
one; the tools and the harness are deliberately on different interpreters, and
the packaging must not quietly assume one.

**Rollback.** Everything before the first upload is a revert. After it, a
release cannot be withdrawn, only yanked, which is the strongest argument for
the ordering below: the irreversible step is last, and every reversible one is
proved before it.

**Housekeeping.** The working tree carries uncommitted changes and the history
has no baseline tag. Both are settled before Phase 1, so every gate below has
a clean baseline.

## Verification criteria

1. `python3 -m pytest test -q` exits 0 on the designated host, at every phase,
   with the run logged.
2. Every tool appears in at least one test module; the PowerPoint and Word
   extractors have cases for tree shape, marker, manifest fields, exit codes
   and reseed idempotency.
3. A deck holding a grouped shape and a deck holding an untypeable chart both
   extract with exit 0 and a gap row, per the related proposal.
4. After a legacy `.xls` run, no directory matching `xlsx-extract-*` remains in
   the temp directory.
5. No manifest written by any tool contains `source.path`.
6. `grep -rn "scripts/" bin/ src/` matches nothing.
7. `--no-quiet`, `--no-terse` and `--no-debug` each override the corresponding
   environment variable, asserted per tool.
8. For each tool, the options named in its `Usage:` block and the options its
   parser accepts are the same set, asserted by a test.
9. `grep -rn "deck-extract\|DECK_EXTRACT" bin/ src/ test/ README.md` matches
   nothing but the legacy-marker constant and the cases that exercise it.
   Amended 2026-09-10; see the Phase 4 addendum for why it cannot be
   absolute while criterion 10 stands.
10. `pptx-extract` replaces a tree carrying the legacy `.deck-extract` marker
    without `--force`, and writes `.pptx-extract` in its place.
11. `python -m build` produces an sdist and a wheel; `twine check` passes on
    both.
12. In a clean virtualenv on the host, `pip install dist/*.whl[all]` succeeds,
    and all six console scripts run `--version` and `--help` with exit 0.
13. `pip install dist/*.whl[pdf]` installs `pypdf` and does not install
    `pyodbc`.
14. The suite passes against the installed distribution, not only the checkout.
15. Branch coverage is measured and reported; uncovered branches are named.
16. The fuzz corpus runs against all six extractors with no crash and no exit
    outside 0, 1 and 4.
17. CI is green on Linux and Windows for the commit that is tagged.  Blocked 2026-09-11: no
    remote exists, so the workflow is written and unexercised.
18. The spec, `design.md` in the layout above, reads as current with this
    proposal unread.

## Implementation plan

Riskiest first, so it fails early if it is going to fail. Each phase is one
reviewable series, and each names its gate.

| Phase | Work | Gate |
|---|---|---|
| 0 | Settle the working tree; tag the baseline | 1 |
| 1 | Cases for the PowerPoint and Word extractors | 1, 2 |
| 2 | D1, D2, D3, D12, with their cases | 1, 3, 4 |
| 3 | D7, D8, D9, D10, D11, D13, D14, D17 | 1, 5, 6, 7, 8 |
| 4 | Rename `deck-extract` to `pptx-extract` | 1, 9, 10 |
| 5 | Consolidate the three standalone tools onto the shared module | 1, and no behavior change |
| 5b | D31, D32, D33, D34: timeouts, profile isolation, ceilings, symlink guard | 1, 19, 20, 21, 22 |
| 6 | Restructure into `src/extract_for_ai/`; one version | 1, 14 |
| 7 | `pyproject.toml`, extras, ranges, entry points | 11, 12, 13 |
| 8 | CI, coverage, fuzz corpus | 15, 16, 17 |
| 9 | Spec, decision records, changelog, contributing | 18 |
| 10 | TestPyPI, then PyPI | 11 through 17, re-run |

Phases 1 through 5 are worth doing whether or not anything is ever published.
Phase 6 is the first step that is awkward to undo. Phase 10 cannot be undone
at all.

The rename sits after the contract fixes and before consolidation. After,
because a rename on top of unfixed code makes both diffs harder to read.
Before, because consolidation moves the file this rename touches most.

## Decisions

Settled by the decision ladder. Each names
the tier that discriminated, so a later reader can disagree in the time it
takes to read one line.

**The legacy marker is honored for one release.** `pptx-extract` treats
`.deck-extract` as its own, and writes only `.pptx-extract`. Tier 2. Requiring
`--force` turns every existing deck tree into a failed run until a human
intervenes, and it teaches the reflex of reaching for a destructive flag in a
situation that is not destructive.

**`doc/proposal/` is the proposal home.** `doc/proposal/gaps-not-aborts.md`
moves there. Settled by precedence rather than by a tier: this document was
written to `doc/proposal/` on instruction, which sets the convention. Issues
and reviews stay out of it: they are working notes, not the record of a
transition.

**Console scripts only. No Python API.** Tier 3. The functions that would be
published take an argparse namespace and a `Console`, which is a
command-line-shaped internal rather than an interface; exposing it invites
callers to drive it into states it was never built to hold, and freezes that
shape forever.

**The first upload carries a `0.x` version.** Tier 6. Flexibility at no cost
to anything secured above, and the release in question renames a tool and
changes the manifest schema, which is not the shape of a settled interface.

**A bare install works, and each tool names its extra when its library is
missing.** Tier 1, on a fact rather than a preference: pip has no mechanism
for refusing an install because no extra was chosen, so the alternative could
not be built. What was really being asked is what a bare install does when a
tool runs, and the answer is the message already there, corrected to name `pip
install extract-for-ai[pptx]` rather than a directory that does not exist.

**The dispatcher exists, named `extract-for-ai`.** Tier 6. It costs nothing
secured above and it handles the mixed batch, which is the case the six tools
cannot. Subcommands were the other survivor and lose on tier 5: retiring six
names that the tests, the README and the muscle memory already use trades
working diagnosis for tidiness.

**`--strict` exits 5.** Tier 5. A caller that cannot tell "rendered, with
gaps" from "failed" has to guess, and the option standard already provides for
richer outcomes from 3 upward.

**One `gaps` array, each row carrying its kind.** Tier 5. A deliberate
omission and an unintended one are both things the tree did not capture, and
one counted place serves the rule that the manifest counts them; a `kind`
field keeps them distinguishable without making every consumer merge two
arrays it has to know the names of.

**`docx-extract` gets probes in the same phase as the others.** Tier 3. It
reads untrusted documents, `python-docx` raises `TypeError`,
`NotImplementedError` and exceptions of its own from many places, and the
absence of a live
instance today is a property of how `capture_image` happens to be written
rather than a property of the format.

**The three standalone tools import the shared module for the gap machinery at
Phase 2, and consolidate at Phase 5.** Settled by the accepted plan rather
than by a tier: tests land first, so neither step refactors a tool that has
nothing to catch a mistake.

## Still open

Nothing in this proposal. What remains across the work is scheduling and
scope, which is the operator's, and it is carried on the decision page rather
than here.

## Addendum, 2026-09-09: what the run found

Phases 0 through 2 executed under the operator's grant, and the suite grew
substantially, all green on the designated host. Seven defects surfaced that
this proposal did not know about when it was accepted, one of them larger
than anything in the table above.

**D19. Two tools have never extracted an image.** `pdf-extract` pinned
`pypdf` without its image extra, so every image raised an `ImportError`
asking for Pillow -- invisible at every verbosity, with `--images` on by
default and `asset/` empty. `xlsx-extract` had the same hole from the other
side: `openpyxl` returns no images at all when Pillow is absent. Both tools
reported success and lost the content, which is the lie `AGENTS.md` forbids.
Pillow joins both pinned requirements and the `pdf` and `xlsx` extras. That
deviates from the dependency table as accepted, and it is the fix rather than
a workaround: without a decoder these tools cannot do what their usage text
promises. The gap rows found both within minutes of first running.

**D20. A heading does not open a section when `word/styles.xml` is absent.**
The heading lookup falls back to the empty string rather than the style id,
so a `Heading1` renders as a heading while the manifest counts one section,
titled from the last heading in the file. Word always ships `styles.xml`;
converted, generated and hand-assembled packages do not.

**D21. A parse failure leaves a partial tree.** The destination was prepared
before the document was opened, so exit 4 left a directory carrying the
tool's marker and a copy of the source, with no manifest and no body. It read
as a successful extraction that lost its content.

**D22. The extension decides before the bytes do.** A file whose extension is
not the tool's exits 2 rather than reaching the parser; only a correctly named
file with wrong contents exits 4. The documented exit table said nothing about
this gate.

**D23. The PowerPoint tool reports a redaction that never happened.**
`python-pptx` synthesizes core properties naming itself as the last editor,
so a deck carrying none was reported as having had `last_modified_by`
redacted. The same synthesis made the fallback to the filename for a deck's
title unreachable.

**D24. `xlsx-extract` does not translate `--soffice`.** Its own copy of the
settle step omitted the path translation the shared module makes, so a
POSIX-style path reached a Windows interpreter unresolved. It disappears with
the consolidation in Phase 5.

**D25. A cold checkout cannot run the suite offline.** A fresh checkout's
requirements file differs from the venv stamp, so the first wrapper
invocation reseeds and wants the network; without it, many cases fail for
reasons unrelated to the code. CI has to seed the venvs before it runs
anything.

## Addendum: decisions taken during the run

**Pillow is pinned.** Tier 1. A tool that documents image extraction and
cannot perform it is not correct, and no configuration of the accepted pins
makes it so.

**The gap machinery is certified by import rather than through a tool.**
Tier 5. The shared module is the shared half rather than a tool, so the rule
against importing a tool does not reach it, and it carries the highest
fan-in here: a failure that names the function beats one that names
whichever tool noticed.

**A non-group shape keeps its narrow catch on `click_action`.** Tier 3. A
probe there would file a row for every ordinary shape with no action, and
`--strict` would fire on clean decks, turning the signal into noise.

**The chart reproduction is a missing `/Subtype`, not a corrupt image.**
Tier 2. Without a decoder every image raises, so an image-shaped fixture
would prove nothing once Pillow lands; a key read before any decoder is
consulted fails the same way in both worlds.

**Integration happened in the shared checkout.** A deviation from the
worktree rule, recorded here: delegated work ran in its own worktree, and the
parent merged and gated in the main checkout with no other session in flight.

## Addendum, 2026-09-09: what Phase 3 found

D7 through D11, D13, D14 and D17 landed, green on the designated host, and
gates 1, 5, 6, 7 and 8 hold. Three further findings, and four decisions.

**D26. `--soffice` is untranslated in all three converting tools.** D24
records the gap as `xlsx-extract`'s alone. It is not: the PowerPoint and Word
tools omit the same translation, and because they check the binary exists
before running it, an untranslated path is reported as "is not an
executable" -- misleading about a binary that may be installed. D24's
disposition covers all three: it disappears with the consolidation.

**D27. `xlsx-extract` ran `--soffice` without checking it.** Its siblings
refuse a converter path that is neither a file nor on PATH, and exit 3.
`xlsx-extract` passed the string straight to the subprocess, so an absent
binary reached the caller as exit 1. Fixed with D14, the defect that exposed
it.

**D28. The shared parser labels every value option `PATH`.** So the usage
line argparse prints on a mistake says `--rows PATH` while the `Options:`
block says `--rows N`. The block is the authority and the contract test reads
it, so this is cosmetic, and it belongs with the consolidation.

## Addendum: decisions taken during Phase 3

**`--no-verbose` changed meaning with the other three.** Tier 3, and the
only behavior change to an existing option. It used to mean "the default";
it now refuses the verbose level and nothing else, like its three new
siblings: `--no-quiet` with debug set in the environment leaves debug
standing, because a negation says what the caller did not want and nothing
about what they did. Four flags where one means something different from the
other three would be worse, and no case asserted the old reading.

**A run says which volume it settled on, at debug.** A behavior addition,
recorded rather than absorbed. A caller whose environment sets a level has
nothing to look at while working out whether a flag took, and it is what
makes gate 7 assertable for `--no-debug` at all.

**The install extra is derived from the tool's prefix, not passed.** The
extension, the console script, the extra and the module are one token apiece,
so `run()` derives the extra from `prog` and takes an `extra=` argument only
for a tool whose console name stops matching -- which is nobody after
Phase 4. A table of six would have to be kept in step with a rule that
already decides the answer.

**The library was stubbed rather than a fixture built.** Tier 2, and the
substantive choice in D13. Moving those assertions onto the subprocess
interface needs a `.msg` and a `.accdb`; the standard library cannot write
the first, and the second needs Microsoft's Access engine to exist at all. A
compound-file writer would have been format work certifying nothing about
this repository. A stand-in for `extract_msg` and `pyodbc` on PYTHONPATH
leaves everything above the library real -- the wrapper, the virtualenv, the
parser, the tree on disk and the exit code -- and keeps the subprocess
boundary rather than crossing it. It also exercised, on any machine, the one
fact the Access tool holds that nothing else does: which linked object a
query wanted and could not reach.

## Addendum, 2026-09-09: the host moved, and the floor with it

Recorded here because this proposal said the tools would keep an older floor
and packaging would not change that, and that no longer holds.

**The designated host moved to a newer interpreter.** Nothing in the suite
needed changing to run there. The machine facts live in the workstation notes,
outside this repository.

**The floor is 3.12, for the tools and the suite alike.** The old figure was a
claim nothing satisfied: transitive dependencies already required a newer
interpreter than the declared floor, and the declared one no longer receives
security fixes. Declaring a floor no configuration meets is worse than
declaring a higher one honestly.

`requires-python` for the published distribution is a separate decision for
Phase 7. Testing above the published floor is ordinary; the reverse is not,
so nothing here settles it.

**D29. The suite had an undeclared dependency, and its absence was silent.**
The workbook test module built its fixtures with openpyxl, reached through
`pytest.importorskip`. The old host happened to have it; the new one did not,
so the whole module skipped and the run reported success. A green run missing
a large share of its cases is the failure `AGENTS.md` names, in the suite that
exists to enforce it, and only a second host could have shown it. Fixed with a
plain import pinned in `test/suite.requirements.txt`, and the gap tests given
the same treatment. Building those fixtures from literal bytes, as the Word
and PowerPoint modules do, would be better and is not attempted here.

**D30. A latent removal, caught by the newer interpreter.** A contract-test
helper read a deprecated `ast` attribute on every node, because Python
evaluates a `getattr` default before the lookup that would have made it
unnecessary. Silent on the old host, a flood of warnings on the new one, and
removed outright in a later Python. Fixed.

Both findings argue the same thing about Phase 8: a second interpreter is the
cheapest detector for defects that hide behind whatever one machine has
installed.

## Addendum: decisions taken with the host move

**The subprocess rule was re-argued rather than re-justified.** It had been
explained by the version gap between the suite and the tools, and with the
gap closing a reader would conclude the rule had lapsed. It has not: the
wrapper, the exit codes and the tree are what a caller can hold a tool to, and
a case that imports a function passes on a broken wrapper. The rule now says
that. Tier 1 -- a rule resting on a fact about to stop being true is a rule
about to be discarded for the wrong reason.

**pytest is deliberately unpinned in the suite's requirements.** Tier 6. The
suite has run unmodified across major pytest versions, so a pin would make the
file a claim about the host rather than the suite.

## Addendum, 2026-09-09: four amendments from the design-documents proposal

`doc/proposal/design-documents.md` was accepted the same day. It changes four
things settled here, recorded rather than edited into the body above.

**The layout gains a directory where it had a file.** Documentation becomes a
set under `doc/design/` -- a coordinating three, two contract documents for
the tree format and the command line, one per tool, one per shared package --
with records under `doc/design/decisions/`. Criterion 18 reads: the design
set reads as current with this proposal unread. `CHANGELOG.md` and
`CONTRIBUTING.md`, which Phase 9 names, join the layout, and `doc/` belongs in
the sdist and not the wheel.

**Two documents move ahead of Phase 9.** `Tree-Format.md` and
`Command-Line.md` govern changes that must be in trees before anything is
published, and the rename edits both; a governing document moves in the same
commit as the code it governs.

**The phase table gains the format version.** Every manifest opens with
`format_version`, one integer for the family. It landed with `Tree-Format.md`,
ahead of Phase 4, because a wheel can be yanked and the trees it wrote cannot.
Record 0002 carries the reasoning; the criterion is that every manifest from
each tool carries it, checked over all six.

**The shared half stays one module.** The documents for it are cut by
contract rather than by file, so their number does not depend on how the
modules are arranged. Record 0003. Phase 5 keeps its gate of no behavior
change, which a structural split would have made unreadable.

## Addendum: what the design-documents run did not do

The per-tool documents wait for Phase 4: written now, they would carry a name
that phase renames. The design-set checker requires the two contract
documents and gains the per-tool assertion in the phase that writes them. The
coordinating three wait too, since `Architecture.md` is a map best drawn once
the rename and the consolidation have settled what it maps.

## Addendum, 2026-09-10: four reliability defects join the accepted plan

The enhancements proposal was deferred, and four items went with it that are
not enhancements. A tool that hangs, deletes through a symlink, or can be made
to consume a host by a document somebody mailed in is broken in the same
sense as D1 through D30. They are restated here as defects, so that accepting
this plan carries them.

**D31. `subprocess.run` calls carry no `timeout`.** A wedged LibreOffice
conversion wedges the tool. The family's contract says a converter that
cannot finish is reported, not waited on forever.

**D32. LibreOffice runs against the invoking user's own profile.** A per-run
`-env:UserInstallation` isolates the conversion, and sidesteps the known case
where a headless conversion misbehaves because the user already has
LibreOffice open.

**D33. Nothing bounds expansion.** A small OOXML file can describe an
enormous sheet. `accdb-extract`'s `--rows` is the precedent: a ceiling with a
documented default, recorded as a gap when it bites. The same belongs on
cells, pages, slides and extracted bytes.

**D34. `shutil.rmtree` runs with no `islink` check** in every copy of the
destination preparation. Not demonstrably exploitable, since the destination
derives from the source filename, but a two-line guard on a function whose
job is deleting a tree.

### Where they land, and why not sooner

New Phase 5b, immediately after the consolidation, gated on 1, 19, 20, 21 and
22.

Reliability is tier 2 of the ladder, so the question is where, not whether.
Three of the four defects live in code that exists in several copies before
Phase 5 and once after it, so fixing them first means fixing each several
times and deleting most of the fixes. And Phase 5's gate is that behavior does
not change, which a diff mixing both cannot demonstrate. The cost is one phase
of exposure to a recoverable hang, in a tool nobody has published, before
Phase 6, the first step that is awkward to undo.

### Verification criteria added

19. Every `subprocess.run` in the distribution passes a `timeout`, asserted by
    reading the sources, and a converter that exceeds its budget exits 3
    naming the budget rather than hanging. Amended 2026-09-10; the Phase 6
    addendum says why.
20. A conversion runs against a per-run LibreOffice profile directory, which
    does not survive the run.
21. A workbook exceeding the cell ceiling extracts what fits, records a gap,
    and exits 0.
22. A destination that is a symlink is refused rather than followed.

### What this does not do

It does not un-defer the enhancements proposal, apart from the description
work already carved out of it. Its phase for these four items disappears with
them.

## Addendum, 2026-09-10: what Phase 4 found

The rename was what the plan said: constants, files and a test module
renamed, with the usage text and environment prefix following the name. Two
cases cover the legacy marker, both watched failing before the guard was
written.

**Criterion 9 cannot be absolute while criterion 10 stands.** Criterion 9
forbids the old name anywhere in the code; criterion 10 requires the tool to
recognize a tree carrying the old marker. A tool cannot recognize a marker it
may not name. Criterion 9 is amended, since what it protects is that no live
code path calls the tool by its old name: it now permits the legacy-marker
constant, with a comment dating it, and the cases that exercise it.

**The acceptance has an expiry, now written down.** The design document says
the legacy marker is dropped in the release after the first published one.
Removing it is a one-line change and two deleted cases, unscheduled until a
first release exists.

### Decisions taken during Phase 4

**Accept the legacy marker in the tool, not in the shared module.** Tier 5.
The tool still carried its own copy of the destination preparation, which
Phase 5 deletes; designing a shared parameter for one caller now would land an
interface in a phase that does not need it. The guard goes where the code
lives, and moves with it.

**Amend criterion 9 rather than drop it or weaken criterion 10.** Tier 1 on
criterion 10, which protects a user who changed nothing. Tier 5 on criterion
9: an old name in a live code path is how a rename half-happens, and naming
the permitted occurrences keeps the check mechanical.

## Addendum, 2026-09-10: what Phase 5 found

The consolidation landed. The console, the error type, slug and hash helpers,
path translation, destination preparation, environment reading, the parser,
volume resolution and `main` left each standalone tool for the shared module,
and none was replaced. D5, D18, D24, D26 and D28 closed as planned. The gate
held: green, and no case changed to accommodate the move.

### The seams, and why each is a parameter rather than a policy

The copies differed on purpose, and four parameters carry the differences.
`slugify(text, fallback)` and `marker_text(..., noun)`: a workbook whose name
slugifies to nothing gets a tree called `workbook`, and its marker says "the
source workbook". `prepare_destination(..., legacy=())`: a tuple, because a
tool may be renamed more than once. `run(..., json_key=)`: the `--json`
envelope keeps each tool's own plural.

### D24 and D26 disappeared, but not by accident

Path translation now lives in the settle step, keyed on the metavar the parser
already declares: a value option labelled `PATH` is translated, `--rows N` is
not. The rule is declared once, where a reader looks to see what an option
takes, and a new tool gets it for free. Translation is a no-op on a path that
already resolves.

### D35. `docx-extract` records no gaps

The machinery from the gaps proposal was never added to this tool. It
surfaced because the shared parser offers `--strict`, which a tool without
gaps cannot honor, so `run` grew `gaps=False` to omit it. That is a stopgap:
finding what the tool swallows is a phase of its own, not a patch inside one
whose gate is no behavior change. It goes to the operator to schedule.

### The contract test bound to the wrong `run`

The contract test matched any call whose attribute is `run`, so on a
converting tool it found `subprocess.run` first and concluded the tool took
no options of its own. Loud, but about the wrong thing. It now matches the
module as well as the attribute.

### Decisions taken during Phase 5

**Each difference between the copies becomes a parameter, not a
convergence.** Tier 1. The phase's gate is no behavior change, and each
difference is behavior a case could see.

**`--soffice` translation keys on the metavar.** Tier 5 over tier 6. A
separate list of path options would be one more thing to keep in step with
the parser; the metavar is already the declaration.

**`iso` stays in each tool, recorded as D36.** The copies disagree: two
truncate to the second and handle only datetimes, the others keep
microseconds and handle dates and times. Unifying them changes what a
manifest says, so it is a tree-format question for `doc/design/Tree-Format.md`
and a decision record.

**`docx-extract` keeps no `--strict` for now.** Tier 1: offering it would be
a lie, and building the machinery here fails the phase's gate.

## Addendum, 2026-09-10: the ladder applied to the Phase 5 findings

Five questions, each walked through the decision ladder. Two were fact forks,
measured before any tier read them; one reaches tier 8.

### Correction to D35

The Phase 5 addendum said `docx-extract` is the only tool without gaps. A
survey of the six said otherwise:

    tool    records gaps   --strict   can --strict fire?
    pptx        yes          yes            yes
    xlsx        yes          yes            yes
    pdf         yes          yes            yes
    msg         no           yes            no
    accdb       no *         yes            no
    docx        no           removed        --

    * accdb records what it could not read in fields of its own,
      per table and per query, rather than as a gaps array.

Three tools carry the machinery, not five, and two more accept a `--strict`
that can never change an exit code.

### Question 1: `--strict` on a tool that records no gaps

Candidates: leave it; remove it; build the machinery. **Tier 1 eliminates
leaving it**: a reader takes the option's presence as evidence the tool
looks. **Tier 5 picks building it** over removing it, because building leaves
behind the evidence a reader needs. Survivor: build it, for `msg-extract` and
`accdb-extract`.

### Question 1a: what those two do in the interim

Candidates: keep the option until the machinery lands; remove it now and
restore it then. **Tier 1**, the same reasoning; nothing is published, so
removing it costs nobody. Survivor: `gaps=False` on both, which also makes the
six consistent now.

### Question 2: `docx-extract` records nothing about what it drops (D35)

Candidates: build the machinery; declare the tool complete; leave it silent.
"Complete" is a fact fork, and reading the tool found many places that return
or continue past a failure -- malformed embedded objects, style and numbering
lookups, broad exception catches around embeddings. **Tier 1 eliminates two of
three**: "complete" is false by measurement and "silent" is the defect.
Survivor: build it, in a phase whose gate allows behavior to change.

### Question 3: `accdb-extract`'s own vocabulary (D37)

The tool is not silent, so this is a format question. Candidates: convert to
the shared gaps array, keeping the domain fields; teach `--strict` its
vocabulary; leave it. **Tier 1 discards nothing.** **Tier 5 discriminates**:
one vocabulary across six tools is one thing to read and aggregate, and a
per-tool case in the shared runner defeats its purpose. Survivor: convert,
writing a gap row alongside each domain field.

### Question 4: the three copies of `iso` disagree (D36)

A fact fork, settled by measurement: a timestamp written with microseconds
and read back in each tool's own virtualenv. Illustrative shape of the result,
with a made-up value:

    workbook cell value         2001-02-03 04:05:06.789000
    workbook core properties    2001-02-03 04:05:06
    Word core properties        2001-02-03 04:05:06+00:00
    PowerPoint core properties  2001-02-03 04:05:06

A workbook cell keeps its fraction; OOXML core properties are stored to the
second. Candidates: one shared `iso` keeping sub-second precision; one that
truncates; three copies. **Tier 1 eliminates truncation**, which would drop
what a cell actually holds. **Tier 5 eliminates three copies.** Survivor: the
shared, non-truncating `iso`, at no cost, since the truncation the two tools
apply is a no-op on values stored to the second.

### Question 5: the timezone shape -- parked at tier 8

The same measurement showed `python-docx` returns an aware datetime and
`python-pptx` a naive one, so one manifest field takes two shapes.

  A. Render as the library returns it, and say which in the tree format.
     Invents nothing; a consumer compares two shapes.
  B. Normalize everything to UTC with an offset. One shape; assumes a
     timezone for naive values the source never carried.
  C. Normalize to naive. One shape; discards an offset the source recorded.

Tier 1 discards none; tiers 2 through 4 do not read on it; tier 5 wants one
shape but does not choose between B and C; tiers 6 and 7 would be a coin
toss. What the format promises about a timestamp is the operator's call.
**Parked at tier 8**, and `iso` is untouched until it is answered.

### What this schedules

  D35   gap machinery for `docx-extract`                    a phase
  D37   gap machinery for `msg-extract` and `accdb-extract`  the same phase
  D36   one shared `iso`                                    blocked on Q5
  Q5    the timezone shape                                  the operator's

`gaps=False` goes on `msg-extract` and `accdb-extract` now, by Question 1a.

## Addendum, 2026-09-10: Phase 6, and one criterion amended

D31 through D34 are closed, green on the designated host, each fixed at the
root rather than at the call sites.

**D31.** `subprocess.run` appears once, inside `common.run_command`, which
cannot be called without a budget; a test holds it to one call site.

**D32.** The converting tools share `common.soffice_convert`, which points
`-env:UserInstallation` at a directory inside the staging tree, so nothing
touches the user's profile or survives the run. Validating the binary moved
there too, so the check that yields exit 3 lives in one place.

**D33.** `--max-cells`, `--max-pages` and `--max-slides`, each with a
documented default, zero lifting it, and the loss recorded as a gap naming
the option that raises it.

**D34.** `prepare_destination` refuses a destination that is a symbolic
link.

### Criterion 19 was wrong and is amended

It said a converter exceeding its budget produces a gap and exit 0. For a
legacy format the conversion is the only path to any content, so exit 0 on a
tree with no body claims a success that did not happen; D14 and D27 already
settled that a needed converter that did not deliver is exit 3. Amended to:
it exits 3, naming the budget. Tier 1.

### Verification criteria added

31. `subprocess.run` is called in exactly one place, and that call passes a
    `timeout`, both asserted by reading the sources.
32. A conversion runs against a profile directory of its own, which does not
    survive the run.
33. A ceiling absent from the command line is its documented default; zero
    lifts it; a non-numeric or negative value is a usage error.

### Decisions taken during Phase 6

**One runner, not a keyword at each call site.** Tier 1 on the root-cause
rule: the next call site written would miss it, and the chokepoint is what a
test can hold.

**The converter is shared now rather than later.** Tier 5. The copies already
differed in their arguments and in whether they validated the binary; sharing
was the cheapest way to be sure the fix landed everywhere.

**The timeout is an option, not a constant.** Tier 6: the operator on a slow
host is the one who knows the budget is wrong. The default of 300 seconds is
generous on purpose.

**The extracted-bytes ceiling waits for Phase 12.** Tier 5. Asset writing is
not yet shared, so the check would land in five places. The three ceilings
that shipped cover the documented vector: a small file declaring an enormous
structure.

**Ceilings are per-run options, not a configuration file.** Tier 7. Nothing
read configuration yet, and a file format for three numbers was a larger
commitment than the numbers.

## Addendum, 2026-09-11: Phase 10, and a range that could never resolve

`pyproject.toml` exists: PEP 621 metadata, an SPDX license expression, six
console scripts, seven extras, and an sdist built from an allowlist. Gates
11, 12 and 13 hold, measured: both artifacts build, `twine check` passes, a
clean install of `[all]` runs every script's `--version` and `--help`, and
`[pdf]` installs `pypdf` without `pyodbc`.

### The dependency table had a range that can never resolve

`olefile>=0.47,<0.5`, as accepted, matches nothing: PEP 440 compares segments
as numbers, so 0.47 is greater than 0.5. The install gate found it. The
ceiling is now `<1`, and a case checks every range for a ceiling below its
floor.

### What the sdist carries, and why it is an allowlist

`MANIFEST.in` starts from `exclude *` and adds what belongs. A denylist ships
whatever nobody thought of, and the one thing this repository must never
publish is its untracked working notes. The sdist holds the package, the
suite, `doc/design/`, the wrappers and their constraint files, and not
`doc/proposal/`: a reader of the distribution wants the design, not the
argument.

### The two questions the tabled accdb proposal left to this phase

**`--driver` stays**, and **the `accdb` extra survives, carrying
`pyodbc>=5.2,<6`.** `doc/proposal/accdb-without-access.md` is tabled and
builds nothing. Tier 1: packaging describes what ships, and that is the ODBC
implementation.

### Verification criteria added

34. Every tool has a console script pointing at a module that exists, and
    there are no others.
35. Every tool has an extra, `all` carries the union, and each extra names
    the library its tool imports.
36. The base install declares no third-party dependency.
37. `requires-python` and the floor the wrappers enforce are the same number.
38. No version range has a ceiling that sorts below its own floor.

### Decisions taken during Phase 10

**An allowlisted sdist rather than a pruned one.** Tier 1: a denylist
protects the working notes only while the name it denies stays current.

**The packaging check runs on a Windows interpreter.** Tier 1, on a fact:
`twine` needs `nh3`, which has no Cygwin wheel and would need a Rust
toolchain to build. The package is interpreter-agnostic; only the check has a
host.

**The metadata is tested, the build is gated.** Tier 5. A build needs the
network and time, so it belongs to a phase gate; the parts that rot silently
belong in the suite.

**`tomllib` rather than a hand-written parser.** Tier 4. The first version
split requirements on `=` and cut `>=` in half. A check that needs its own
parser tested is not a check.

## Addendum, 2026-09-11: Phase 11, and one criterion that cannot be met here

CI, branch coverage and a fuzz corpus.

### The fuzz corpus is generated, not committed

Each native format gets a fixed set of seeded mutations: a truncated file, a
corrupted byte range, a header that outlived its body. The bar is behavior:
exit 0, 1 or 4, something on stderr on failure, and never a traceback. Legacy
formats are left out, since they route through LibreOffice, whose failure is
exit 3. Generated rather than committed because a seed is reproducible,
reviewable in a diff, and keeps broken binaries out of the history; a failing
case names its seed. All pass on the designated host.

### Criterion 14, which had no way to be met before

Every case drove the development wrapper, which runs from the checkout, so
testing the installed distribution needed a second suite. Instead
`test/entry.py` is the one place a tool is reached: the wrapper by default,
the installed console script when `EXTRACT_FOR_AI_ENTRY=console`. Measured
against a clean install of `[all]`: the same results as against the checkout.

### Criterion 17 cannot be met in this repository yet

This repository has no remote. The workflow is written -- three interpreters
on two platforms -- and has never run. It stays open, and Phase 15 cannot
clear it alone. The workflow already encodes what a first run would otherwise
rediscover: LibreOffice on the Linux legs, the `accdb` extra only on Windows,
and the wrappers warmed before the suite, because of D25.

### Verification criteria amended

17. CI is green on Linux and Windows for the commit that is tagged.
    **Blocked**: no remote exists. Amended 2026-09-11 to record that the
    workflow is written and unexercised.

### Decisions taken during Phase 11

**One entry point for the suite, not two suites.** Tier 1 on criterion 14,
and tier 5 on the alternative: a second suite drifts unnoticed.

**The fuzz corpus is generated from seeds.** Tier 5. A seed is a number in a
diff and a rebuild instruction in a failure.

**Coverage is measured through the subprocesses.** Tier 1: the tools run as
subprocesses, so a figure from pytest alone would describe the suite.

**`accdb` is not installed on the Linux legs.** Tier 1, on a fact: its driver
exists on one platform, and its cases skip with a reason elsewhere.

## Addendum, 2026-09-11: Phase 13, and what "records no gaps" turned out to mean

All six tools record what they could not read, and the conformance suite's
exemption column is empty for the first time.

### D35 and D37 were less wrong about the fact than about the tool

`docx-extract` had always written down what it dropped -- as sentences in a
per-section `notes` list, aggregated into a top-level `notes` array. The
defect was never silence but a private vocabulary, in a family whose value is
that one reader can ask any tree what it lost. Three losses: a linked image
the document only points at, an embedded object that is a link rather than a
copy, and an attachment whose payload could not be recovered.

`SectionContext.lost()` now records both at once: the sentence for the
section file and the row for the manifest, so the two cannot drift. The
top-level `notes` array is gone; the per-section notes stay.

`msg-extract` was the one that recorded nothing. It now records four losses:
an attachment in a shape the tool cannot write, an attachment whose write
failed, a body surviving only as HTML with markup stripped, and no body at
all.

`accdb-extract` keeps every domain field, with a gap row beside each.

### The rollback, which would have been a quiet lie

`docx-extract` discards a paragraph that turns out to be a contents entry and
rolls back its assets. A gap row recorded during it would have survived and
claimed a loss that did not happen. Rows roll back with the assets now.

### The conformance fixture for accdb was wrong and nothing could see it

It passed a list where the stub keys objects by name, and the tool exited 1;
no case noticed because the tool was exempt. An exemption hides more than it
exempts, which is the argument for `xfail(strict=True)` over a skip.

### `gaps=False` is gone

From every tool. The parameter stays in `common.run` for a future format that
arrives not yet recording gaps.

### Verification criteria added

39. Every tool writes a `gaps` array, asserted against a fixture of its own
    type.
40. `--strict` is accepted by all six.
41. A discarded `docx-extract` paragraph leaves no gap row behind.

### Decisions taken during Phase 13

**A loss is recorded once, in both shapes, at one call.** Tier 1: two
writers agree until somebody edits one.

**`docx-extract` loses its top-level `notes` array.** Tier 5: two arrays
saying one thing lead a reader to believe they say two.

**`accdb-extract` keeps its domain fields.** Tier 1 on what a reader needs:
the linked table a query wanted is the answer that tool exists to give.

**The exemption column stays after emptying.** Tier 5: the next format will
arrive not meeting the model, and a dated row says so out loud.

## Addendum, 2026-09-11: Phase 15 is prepared and cannot be executed here

### What was verified

Both artifacts build and pass `twine check`. The sdist carries the package,
the suite, the design documents, the wrappers and the root documents, and
nothing of the untracked working notes -- checked, not assumed. A clean
install of `[all]` runs every script, and the whole suite passes against it
with the same results as against the checkout.

### Why the phase stops here

**There is no remote**, so there is no tag to push, no CI to be green, and no
workflow identity for Trusted Publishing to verify.

**Publishing is the operator's act.** A release to a public index can be
yanked but not withdrawn, and it claims a name. That is a decision, not a
step.

So the phase left nothing for that act to discover: a publish workflow runs
on a tag through Trusted Publishing, with no API token, and `CONTRIBUTING.md`
carries the procedure, including the TestPyPI step that catches metadata
mistakes.

### What the operator has to do

1. Create the repository on the host and push `main`.
2. Watch the suite workflow go green on Linux and Windows, closing
   criterion 17.
3. Register the project on TestPyPI and PyPI with Trusted Publishing
   pointing at that repository and its publish workflow.
4. Publish to TestPyPI, install from there, and run the six scripts.
5. Tag `v1.0.0`.

Steps 3 through 5 need credentials and belong to the person whose name is on
the package.

### The release gate

> For a folder of mixed documents, every tool produces a tree, and anything
> not recovered is named in the manifest rather than silently absent.

The first clause has held for some time. The second became true in Phase 13,
and it is the reason this family is worth publishing.
