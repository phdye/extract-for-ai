# A map row that says what the document is

Author: Philip Dye
Date: 2026-09-18
Status: accepted 2026-09-18; amends the map section of
`doc/proposal/one-command.md`, and is implemented
Measured on: a private document corpus whose bodies cannot be tracked here,
so the findings below are stated qualitatively

`extract-for-ai-map` should write a description in every tree row: one line
that says what the document is, quoted from the document's own body, or
copied from a sidecar whoever imported the document wrote beside the tree.
The title column stays, and it is not enough. Over a real corpus, the body's
first heading is usually the source filename or the application's default,
so the row the map writes today routes only a reader who already knows the
names.

## Context

`one-command` gave the map its row: slug, title, body path, characters,
units, characters in the largest unit, gaps. It settled the title as the
body's first heading, because a usable title in the manifest is rare, and it
had the slug stand alone where the heading says no more than the slug does.
`mapper.py` does exactly that.

A corpus was then asked a different question: given the row, can a reader
who has never seen the corpus choose between two trees? A script read every
body and answered.

- The first heading repeats the slug or is a default in most trees. Word
  documents, workbooks, databases and slide decks are almost all like that;
  PDF is the one format whose first heading is usually a real title.
- The second heading is a template label such as `1. Overview` or `Page 1`
  in nearly every tree, so it is no better.
- The first sentence of prose under the first heading after the title,
  skipping the `Source:` preamble every tool writes, describes the document
  in a large majority of trees. For an invented example, a body that opens
  with `# quarterly-report` and then `## Summary` might continue: "This
  report compares regional sales for the third quarter against the same
  quarter last year." Where the rule fails it fails by tool, since a
  workbook, a database and a message open with a table or a header rather
  than a sentence.
- Title or that sentence, either one, says more than the slug in several
  times as many rows as the title alone.
- The sentences are short enough that a directory's map grows by a modest
  amount, which the cap below bounds outright.

## Goals

1. A tree row says what the document is, in words that came from the
   document or from the person who imported it.
2. The generator composes nothing. Every character in the column was read
   from a file below the map.
3. A description someone wrote outlives every rerun, and the reader can
   find out who wrote it.
4. Two runs write the same bytes, as before.

## Non-goals

**A summary.** Not a model's, not a heuristic's. The column quotes or
copies; it never paraphrases.

**A better title.** The heading is what it is. The description sits beside
the title, and a document whose heading is a real title keeps it.

**Reading the manifest for it.** Manifests rarely carry a usable title and
never a description. The map reads files, and this is one more file it
reads.

## The design

### Two sources, in order

A sidecar wins. `DIR/<slug>.describe.md`, beside the tree and never inside
it: a line naming who wrote it, a blank line, then one line of prose. The
map copies the prose and not the provenance line. A reader who wants to
know whose words they are opens the sidecar, which the files table already
lists, since it is a `.md` beside the trees. An invented example:

    Written by A. Reader, 2026-09-18.

    The quarterly sales report for the northern region, with the
    comparison against last year that the board asked for.

An excerpt otherwise. The first sentence of prose under the first heading
after the body's first heading, the preamble skipped, ending at the first
sentence break. It is left empty when what is found is shorter than thirty
characters, or is furniture: a mail header (`Sent:`, `From:`, `Received:`),
`Page N`, a bare number, a table row. The furniture list is short and was
read off one corpus; another corpus will add to it, and an addition is a
case beside the map's others in `test/test_dispatch.py` and nothing else.

Either one is cut at 100 characters, at a word, with an ellipsis, so that a
directory's map costs a bounded amount per tree: a directory of, say, 40
trees (an illustrative figure) costs at most 4,000 characters more.

### The row

    | slug | title | description | body | characters | units | largest unit | gaps |

The column sits after the title, because the reader reads left to right and
decides on it. An empty cell is an empty cell: the row does not say why,
since the reader can see there is nothing and the sidecar is the remedy.

### What changes and what does not

`--check` compares the description like any other cell, so a sidecar
written or edited after the last run is a stale map, and a gate that runs
`--check` catches it. A sidecar whose first line is not a provenance line
is refused by name, exit 1, the way a hand-written `MAP.md` is: the tool
that reads a file to publish a line from it must not publish a file that
says nothing about its origin. A sidecar beside no tree is listed in the
files table and copied nowhere.

The root index is unchanged: it lists every directory below the root that
holds anything, at any depth, so a reader's route is root, directory, unit
however the importer nested things. A corpus built on the map leans on that
property, and this proposal keeps it.

`--if-changed` is untouched. A sidecar is outside the tree, so the tree's
digest, version and settings comparison never sees it; the map is
recomputed on every run that reaches it, as it is now.

## Decisions, with the tier that settled each

Tiers are those of the decision ladder.

1. The row carries a description. The candidates were the title alone; an
   excerpt read from the body; a line the importer must write; a model's
   line, labeled; and the excerpt as floor with the importer's line above
   it. Tier 1 "correctness" discards the title alone on measurement, most
   rows saying nothing past the slug, and discards the model's line by the
   rule that a generator publishes nothing it composed, which is goal 2
   here. Tier 2 "reliability" separates the rest: the excerpt cannot drift;
   a required line makes every import owe one and a gate police it; the
   pair has the excerpt's floor and the line's ceiling. Tier 6
   "flexibility" prefers the pair at no cost above.
2. The sidecar sits beside the tree. Tier 1 "correctness": a tree is
   reseeded whole on every run, and a file the tool did not write inside
   one is either destroyed by the reseed or, under `--if-changed`, a
   difference the comparison was not designed to read. Beside the tree is
   also where other per-tree notes an importer writes naturally live.
3. Provenance line required, prose line copied. Tier 1 "correctness": the
   map is the one file a reader is told to trust before opening anything,
   and a line in it whose author is unknowable is exactly what an evidence
   rule exists to prevent. Copying the provenance into the row was the
   alternative; tier 7 "default" leaves it out, since it costs every row
   for a fact the sidecar holds one hop away.
4. The excerpt is the first sentence, not the first N characters. Tier 3
   "robustness": a character cut lands mid-word and mid-clause and reads
   as damage; a sentence cut reads as a sentence.
5. A 100-character cap. Tier 7 "default". Measured first sentences vary
   widely in length, some running to twice the cap, and a reader's route
   through root and directory maps should stay within a fixed budget; 100
   holds a large directory under it with room, and a longer description is
   the sidecar's to give in full.
6. The column is after the title. Tier 7 "default": it is what the reader
   decides on, and the sizes to its right are what they read after
   deciding.

## Alternatives considered

**Title from the second heading.** Measured: a template label almost
everywhere. Documents that follow a template put the purpose under that
heading, not in it.

**The description in the manifest, written by the extractor.** The
extractor reads the document once and could record the sentence. Against
it: the map would then be wrong for every tree written before the field
existed, and `one-command` settled that the map reads files so that it is
right for a tree written by any release.

**A sidecar inside the tree.** Decision 2.

**Copy the sidecar's provenance line into the row.** Decision 3.

## Cross-cutting

### Compatibility

One column added to a table the tool owns; `--check` on a corpus written
by the current release reports every map stale once, which is the expected
first run. `doc/design/Tree-Format.md` is untouched, since the sidecar and
the map are outside every tree.

### Idempotency

Sorted rows, no clock, files only. A sidecar is a file.

### Failure

A sidecar that cannot be read is reported and its row gets the excerpt; a
sidecar with no provenance line is refused and the run exits 1 after
writing every other map. A body that cannot be read already yields a row
with no title, and now no description.

### Security

The description is text from a file the tool did not write, placed in a
Markdown table. `cell()` already escapes the pipe and folds newlines; a
sidecar line is passed through the same function.

## Verification criteria

1. Over the map fixture, a tree whose body opens with its filename as the
   heading and a sentence under its second heading gets that sentence, cut
   at 100 characters at a word, and no title.
2. A body whose second heading is followed by `Sent: ...` gets an empty
   description; one whose first sentence is under thirty characters does
   too.
3. A `<slug>.describe.md` beside a tree replaces the excerpt with its prose
   line and never its first line; editing it and running `--check` exits 1
   naming the map.
4. A sidecar with no provenance line exits 1 naming the sidecar, and the
   other maps are written.
5. Two runs write identical bytes, with and without sidecars.
6. Outside this suite, over a real corpus: a clear majority of rows carry a
   description that is neither the slug nor the filename, and the root map
   plus the largest directory's map stays within the route budget.
7. `doc/design/tool/map.md`, `doc/ai/cli/tool/map.md` and the decision
   record for the map move in the same commit as the code; `ai-docs-check`
   passes.

## Implementation plan

1. The excerpt: a function in `mapper.py` beside `first_heading`, its
   furniture list, and the cases for criteria 1 and 2.
2. The sidecar: reading, the provenance check, the refusal, criteria 3
   and 4.
3. The column, `--check`, criterion 5.
4. The documents, in the same commit as step 3; then the release.

## Open questions

None needs the operator beyond acceptance. The furniture list will grow;
the rule for growing it is above.

## Decision log

2026-09-18. Drafted, from a review of a corpus built on the map, which
asked what an unfamiliar reader could do with a row and measured the
answer.

2026-09-18. Accepted, and implemented. Decision record
`doc/design/decisions/0010-a-map-row-says-what-the-document-is.md`.

## Addendum, 2026-09-18: the title rule never fired

Criterion 1 asks for no title on a body whose heading is its filename, and
the row had one. `mapper.py` compared `slugify(heading)` against the tree's
slug, and a tree is named for the stem: `charter.docx` slugifies to
`charter-docx`, which matches nothing, so the rule written to suppress
filename headings suppressed none of them. Measured before it was diagnosed,
on a tree built for the purpose.

The extension now comes off before the comparison. Tier 1, correctness: the
design document's claim about that rule was false of the code, and the
criterion asks for the behavior the document already described. Nothing
else about the title changed, and the fix has a case of its own, since the
absence of one is why this survived the release it was written in.

This is behavior the proposal's "what changes and what does not" did not
name. It reaches only maps written by the current release, which `--check`
already reports stale once on the first run after this change.

---

## Addendum, 2026-09-18: the excerpt rule, restated against a measurement

The excerpt paragraph above says two things that agree only where the first
block under the second heading is prose. It asks for the first sentence of
prose, which on its own reads as walking past a table row to reach it; it
then names a table row among the furniture that leaves the cell empty,
which reads as a stop. The implementation took the second and gave the
furniture list the whole job, which is faithful to the sentence.

The measurement this proposal cited was faithful to neither. The script
behind it skipped non-prose lines for a fixed window and crossed headings
to do it. The rule as written here, once shipped, described well under half
the trees the script had credited it with.

What replaces it was measured rather than argued. Five candidates were run
over one enumerated set of bodies, with the shipped rule imported from the
installed release rather than reimplemented: the shipped rule; the scan
held within the section; the same with prose lines joined; the same with
the preamble skipped as a paragraph; and a scan that crosses headings. The
shipped rule trailed far behind; the four others were close to one another,
with joining lines worth a small gain and crossing headings a smaller one
still.

The rule, in the words the implementation is checked against. Skipping
governs and stopping does not: under the heading after the body's first --
and under that heading alone where the body has only one -- every line that
is not prose is passed over, and the furniture list is what names them. The
first prose line and the lines following it are joined, up to a blank line,
a heading, or the next line that is not prose, and cut at the first
sentence. The `Source:` preamble is skipped as a paragraph, not as a line.
The scan stops at the next heading and does not cross it: where the section
holds no prose, the cell is empty. Everything else stands as written above.

Crossing headings gained almost nothing and was discarded at tier 1
"correctness" of the decision ladder, because what it returns from the
section after describes that section: a deck answers with a later slide's
caption and a study with a row from its glossary. Those readings were
judgments made by a model, and were recorded as such.

Criterion 6 is reported against what was observed, against the
implementation rather than the script's model of it: the excerpt alone met
the criterion, at its edge. A handful of the described rows restate the
document's filename, and the rest of the gap is trees that still say
nothing, which is what the sidecar is for.

The implementation and the script differed by a few trees, and the gap is a
line model rather than a rule. `str.splitlines()`, which the tool uses,
breaks on the vertical tab PowerPoint writes as an in-shape line break, so
the tail of a slide's heading reads as prose under it; the script split on
the newline alone. A few decks gain a description that way and one loses a
presenter's byline. It moves no candidate past another, and which model a
markdown body deserves is left where it was found.

`doc/design/decisions/0011-the-excerpt-reads-past-furniture.md` carries
this, and the excerpt paragraph above is superseded by it rather than
rewritten.

2026-09-18, later. A few described rows say nothing about their document.
For invented examples of the three shapes found: a line of shell script, a
list of server names, and a lead-in ending in a colon ("The steps are as
follows:"). The lead-in is furniture by the rule above and joins the list,
with cases. The other two are not. Growing the list with the shapes code
opens with was measured, and changed one row, from a script's first line to
its second. Skipping the shapes on the list lands on the shapes that are
not, and a document whose opening section is code has no bottom to that; a
shape test that publishes only what reads as a sentence empties those rows
but some good ones with them, and was not taken. The excerpt is a floor by
construction, and what a document is about is read rather than matched:
the sidecar is the ceiling, written by something that read the body.
`doc/design/decisions/0013-what-a-document-is-about-is-read-not-matched.md`
carries this. The furniture list keeps its growth rule for shapes that are
furniture by inspection, and does not grow to chase aboutness.
