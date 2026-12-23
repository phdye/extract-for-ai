# Extension proposes, the tool disposes

Author: Philip Dye
Date: 2026-09-18
Status: draft 2026-09-18, awaiting acceptance

Routing is one lookup. The dispatcher in `src/extract_for_ai/dispatch.py`
takes a file's extension, lowercases it, and looks it up in a table of tools,
and that lookup is the whole of what this family knows about what a file is.
An extension is a stand-in for a kind, supplied by whoever last named the
file. It is a poor one. This proposal keeps the extension as the first
question and stops treating it as the only one: the table becomes a claim
protocol that the extension narrows and the tools answer, with a second
outcome beside the first, a group, so that a set of files can be one
document rather than several.

## Context

`extract-for-ai scans/receipt.png` answers `no extractor`. Nothing is
broken. No tool in the package declares an image extension in `NATIVE` or
`LEGACY`, so the table the dispatcher builds has no row for `.png`, and every
loose image is unclaimed today. The report is honest, which is the design
working. The tree is still short the content, which is the design at its
limit.

Four shapes of failure sit behind that answer, and only the first is about
images. A file no tool claims is reported, then skipped. A file whose name
lies about it (an RTF saved as `notes.doc`, an HTML table saved as
`budget.xls`) is routed by its name to a tool that converts, fails, and exits
4, "an input could not be parsed", which is not what happened; it parsed
fine as what it really is. A file two tools could read cannot exist, because
the dispatcher treats a second claimant as a hard failure to build the table
("%s and %s both claim %s; the table cannot be built"). And a folder of
`standup-1.png` through `standup-5.png` is one conversation the dispatcher
has no way to see, because the unit of work is a file, while whether the
five belong together is a question about their content. Nothing opens them.

## Goals

1. A tool decides whether it reads a file, says why, at what confidence.
2. Extension keeps its documented precedence; the common path costs nothing
   new.
3. A file whose name lies is reported as unrouted, not as failed.
4. Two claimants are reported as two, with their scores.
5. A set of files becomes one tree, keeping every invariant a tree has.

## Non-goals

**A classifier, or any model.** Decision 0004 stands: the package never
calls one. Characterization here is measurement over bytes, run by a tool,
with its evidence written down.

**Characterizing files the extension already settles.** A `.docx` in a
folder of `.docx` files reaches exactly one claimant and is routed on its
name, as today.

**A general `image-extract` for photographs and diagrams.** That is a
separate proposal; this one makes it possible for a tool to claim one.

**The excluded-directory fix.** It is named below. That fix is its own
change.

## The design

### The claim

A tool exposes one entry point beside `extract_one`: given a candidate path,
it returns a claim, or a decline. As a field list, in the manner
`doc/design/Tree-Format.md` uses:

    claim.tool        which tool answered
    claim.score       0.0 to 1.0, the tool's confidence it reads this file
    claim.evidence    what it looked at and what it found, in words a
                      reader can check against the file
    claim.basis       extension, or characterization
    claim.group       absent, or the members this tool joined
    decline.reason    why the file is not this tool's, stated positively

The dispatcher asks. It does not decide. Its table stops mapping extension
to tool and maps extension to candidates instead, while the duplicate-claim
check relaxes from a build failure into a fact: two claimants means ask them
both.

### When characterization runs

Never on the happy path. `doc/design/Command-Line.md` carries a shipped
commitment: the extension is checked before the bytes are, so a file named
`.txt` handed to the PowerPoint extractor is a usage error, and exit 4 is
reserved for a correctly named file that is not what it claims. A stage that
reads every file's bytes before routing contradicts it outright. So
extension narrows the candidate set first, and characterization runs in
three places only: where that set is empty, where it holds more than one
tool, and where the proposed tool opens the file and declines it. A folder
of correctly named documents, which is most folders, reaches none of those.

### Grouping

The dispatcher proposes, the tool disposes. Walking the folder, it sees what
no single tool can: files claimed by the same tool, adjacent in sorted
order, sharing a filename stem with a numeric tail, holding in common
whatever the claims' evidence says they do. That is a proposal. Nothing
more. The tool disposes, because proving that five screenshots are one
conversation takes the format opinion that lives in the tool, and it reports
which members it joined and which it could not.

A group is one `Work` item, with several sources. It is not several items
sharing a destination; the difference is the whole point.

## Decisions, with the tier that settled each

Tiers are those of the decision ladder.

1. Format opinion stays in the tools. `doc/design/Architecture.md` says the
   dispatcher imports the tool modules only for their `NATIVE` and `LEGACY`
   declarations, so that a new tool joins the table by existing and the
   dispatcher carries no list of formats that could drift from the tools';
   its layering rule names format opinion as the layer that must not be
   unified. A sniffer in the dispatcher contradicts both. Tier 1
   "correctness".

2. Extension goes first, which is the load-bearing decision. Against the
   commitment quoted above, a characterize-everything stage falls at tier 1.
   Narrowing survives: extension settles what it can, characterization runs
   where it cannot.

3. A claim is scored and carries its evidence, not a boolean. Tier 5
   "diagnosability". A misroute found months later is diagnosable only if
   the tree and the report say which tool claimed the file, on what
   evidence, at what score. The neighboring case is a generator version that
   never moves: if every tree carries the same version string, nothing
   distinguishes a tree written before a fix from one written after. A
   characterization is a claim about what the tool looked for; it owes the
   same kind of record.

4. A decline is a first-class answer. Tier 5, and it is what extension alone
   cannot fix. The tool hands the file back rather than failing on it, exit
   4 keeps its documented meaning, and the dispatcher characterizes the file
   among the tools that remain.

5. Ambiguity is reported, never silently resolved. Two claimants at
   comparable confidence are reported as such, with both names and both
   scores, counted under `--strict` exactly as an unclaimed file is today,
   exit 5. It is not the tree collision the dispatcher already refuses at
   exit 1, because nothing is about to be overwritten. Tier 4
   "battle-tested, proportionate and auditable": the family already answers
   an unroutable file this way, in `doc/proposal/one-command.md`. Tier 1
   eliminated "highest score wins", on the rule `AGENTS.md` states, that
   silence reads as absence; a confidently wrong tree is worse than no tree.

6. The dispatcher proposes a group; the tool disposes of it. Tier 5, in that
   the proposal and the disposition both reach the record. Tier 1
   eliminated "the dispatcher decides", since deciding needs the format
   opinion decision 1 put in the tools.

7. A group is one `Work` item, with several sources. The dispatcher's
   collision check refuses two files that would land on one tree, by name,
   with exit 1, and its reasoning holds as written: "Either alternative --
   last writer wins, or an invented second slug -- puts a tree where a
   reader of the other source expects to find theirs." Relaxing that check
   for grouped items weakens the invariant, so a defect in grouping would
   overwrite a tree in silence. One item keeps the invariant literally true.
   Tier 1.

8. The tool still names the tree. The dispatcher says so in its own words:
   the tools derive the slug and it does not guess a second one. A group's
   slug comes from the tool, derived from its members. A consequence
   follows, also tier 1: the mirrored parent directory is a function of one
   source's directory, and a group spanning two directories has no defined
   parent, so members in different directories are not a group.

9. Grouping is a general mechanism, with no existing tool opting in. Tier 6
   "flexibility, only where it costs nothing secured above". Once a claim
   carries a group proposal, a multi-part scan or a split archive uses it
   later without reopening any of this.

10. `--if-changed` compares a digest over the member list, in order. Tier 2
    "reliability". `tree_is_current` in `src/extract_for_ai/common.py`
    compares `manifest["source"]["sha256"]` against one file's digest.
    Ported naively, adding a sixth screenshot to a group, or swapping two of
    them, changes no existing file's digest, so the tree reports current
    while its input set has moved; that is the stale tree reported as fresh
    which `doc/proposal/one-command.md` rejects. Order counts. It lives
    inside whatever is digested, since `[a, b, c]` and `[a, c, b]` are two
    documents over one set of digests.

11. Excluded directories are one list, not two. The dispatcher's walk and
    the mapper's walk in `src/extract_for_ai/mapper.py` each skip
    dot-directories by their own test, and two tests drift: a directory one
    walk skips, the other can enter. Characterization sits on that shared
    walk. Tier 7 "default": the fix is not absorbed here, though the shared
    walk is named as the one place an exclusion belongs.

## Alternatives considered

*Give `chat-extract` the image extensions in its `NATIVE` tuple, and let it
fail on a photograph.* Far cheaper. A folder of mixed images turns into a
run of exit-4 failures over files that parsed perfectly well, which tier 2
"reliability" kills. Tier 6 kills it again: the duplicate-claim rule would
forbid a second image tool from ever existing.

*Characterize every file by content, with extension as one signal among
many.* Dies at tier 1, against the extension-before-bytes commitment, and
pays a per-file cost across every run to serve the small fraction of files
where extension is silent.

*A MIME or magic-number library in the dispatcher.* Dies at tier 1 on the
layering rule. It buys little anyway: such a library separates PNG from
JPEG, which the extension already did, while a chat capture against a
photograph is beyond it.

*Let the operator group with a manifest file listing the members.* Dies at
tier 2: a file outside the tree is invisible to `--if-changed`, so editing
it rebuilds nothing. It stays as the escape hatch. Not the mechanism.

## Cross-cutting

### Compatibility

A tool that grows no claim entry point keeps its extensions, routing as
today; the protocol degrades to the table. No manifest key changes, except
under the open question below.

### Dependencies

None. Characterization is bytes and arithmetic inside a tool's own virtual
environment, under its own pins.

### Migration

Trees written before this change carry no claim record. Absence there means
the run predates the protocol, as `doc/design/Tree-Format.md` already says
of a missing `format_version`.

### Idempotency

A claim is a function of bytes. Scores are recorded to a fixed number of
digits, so two runs over one folder write one tree.

### Security

Characterization reads a bounded prefix of a file it does not trust,
executes nothing, opens no socket.

## Verification criteria

1. A `.doc` file that is really RTF is routed to no tool, reported as
   unrouted, rather than failing at exit 4.
2. Two tools claiming one file report both claimants with their scores, and
   exit 5 under `--strict`.
3. A group of five images produces one tree, and the run report names all
   five sources.
4. Adding a sixth member to that group rebuilds the tree under
   `--if-changed`.
5. Reordering two members of that group rebuilds the tree under
   `--if-changed`.
6. `minutes.docx` beside `minutes.pdf` still refuses both by name at exit 1,
   as `doc/proposal/one-command.md` requires.
7. Over a folder with no ambiguous and no unclaimed file, the run takes no
   measurable time beyond today's run.

## Implementation plan

1. The claim protocol and the decline, with the table relaxed to candidates.
   Criteria 1 and 2.
2. The measurement page, before any tool characterizes anything.
3. Group proposal in the dispatcher, disposition in one tool. Criterion 3.
4. The digest over ordered members, `--if-changed` with it. Criteria 4, 5.
5. The documents, the decision records, and the criteria guarding what did
   not change. Criteria 6, 7.

## Open questions

Two of these are facts to be measured before implementation, not judgments
to argue. The third belongs to the operator.

The first: whether palette concentration and axis alignment separate a
program's rendering from a photograph reliably enough to route on, and at
what confidence floor. It is owed a measurement page of its own under
`doc/design/measurement/`, a `measure.sh` beside
it, a dated transcript, and a row in `test/spike-regen.tsv`, by the rule in
`AGENTS.md`. Nothing here rests on an estimate of it.

What characterization costs, on the fraction of files that reach it, is the
second. `doc/design/measurement/dispatch-cost.md` is the model and bounds it
usefully: a document read inside a live process costs a fraction of one that
starts a process, and most of the difference is library import.
Characterization inside the already-running dispatcher, where it belongs,
lands far below a read. Characterization that shells out per file lands on
the wrong side of that ratio.

The third is reserved to the operator: what shape `source` takes in a
manifest with several sources. A decision page goes to the operator
alongside this proposal. Two survivors: `source` keeps its object shape,
gains a `parts[]` array, carries a digest over the ordered members in
`sha256`, with `format_version` staying at 1 under the compatibility rule in
`doc/design/Tree-Format.md`; or `source` becomes an array, `format_version`
advancing to 2. The tier that stuck was 5, where honesty to a reader and the
cost of a version bump across every consumer did not separate.

## Not verified

The claim protocol has never been run. The grouping rules rest on reasoning
about screenshot sequences and about the collision check, not on a
measurement. Whether a tool disposes of a group cheaply enough to do it
every run is unknown until the second open question is measured.

## Decision log

2026-09-18. First draft. It amends `doc/proposal/one-command.md`, which is
accepted, in two places: the extension table in its design section becomes
a claim protocol, while `Work` gains several sources. Nothing else there
moves.
