# 0011. The excerpt reads past furniture, and stops at the next heading

Date: 2026-09-18
Status: accepted
Proposal: `doc/proposal/map-description.md`, addendum of 2026-09-18
Amends: 0010, whose excerpt rule this replaces

## Context

0010 gave every tree row a description and named its two sources. Its
excerpt rule took the first block under the body's second heading and
stopped where that block opened with furniture. Shipped as 1.3.0 and run
over the private document corpus 0010 was measured against, it described
well under half of the trees. Every row of the family that corpus is mostly
made of was empty, and that family writes a property table under its first
section heading, with the sentence that says what the document does below
the table.

0010's own figure was never this rule. It came from a script whose scan
skipped non-prose lines for forty lines and crossed headings to do it. The
proposal cited that measurement and then wrote down a different rule; the
implementation was faithful to the sentence, and the sentence was not
faithful to the measurement.

## Decision

The excerpt steps over furniture rather than stopping at it, and stays
inside the section it started in.

Under the heading after the body's first, and under that heading alone in a
body with only one, every line that is not prose is passed over: a table
row, a list item, an image or HTML line, a mail header, a page number, a
bare number. The first prose line and the lines that follow it, up to a
blank line or a heading or the next line that is not prose, are joined and
cut at the first sentence. The `Source:` preamble is skipped as the whole
paragraph it is, not as its first line. Where the section holds no prose the
cell is left empty; the scan does not cross the heading to find some.

Everything else 0010 settled stands: the sidecar wins over the excerpt, a
sentence under thirty characters is not one, the cut is at a hundred
characters at a word, and the generator composes nothing.

## Why

Five candidates were measured over one enumerated set of bodies from a
private document corpus, with the shipped rule imported from the installed
1.3.0 rather than reimplemented: the shipped rule; within-section, first
prose line; within-section, block joined; the same with the preamble
paragraph skipped; and crossing headings. Every within-section candidate
described far more trees than the shipped rule, and crossing headings
described only marginally more than the best of them.

Run against the implementation rather than the spike's model of it, the
rule describes a few more trees than the spike predicted. The difference is
all decks, and the cause is the line model: `str.splitlines()`, which the
tool uses, breaks on the vertical tab PowerPoint writes as an in-shape line
break, so the tail of a slide's heading is readable as prose under it, while
the spike's scripts split on the newline alone. Which model is right for a
markdown body is a question this change did not settle and does not depend
on: it moves no candidate past another.

Crossing headings is discarded at tier 1 "correctness" of the decision
ladder. Where a section holds no prose it answers with the first prose of
the next section, which describes that section: a deck answers with slide
three's caption and a study with a row from its glossary, and the row then
asserts something about the document that is not true. No tuning of the
furniture list constrains that, because crossing the heading is the rule.
The candidates that stay inside the section can be wrong too, but only by
quoting a line the document itself opens with, which a reader who opened the
body would meet in the same place.

That comparison rested on reading as well as counting, and the reading was
done by a model; nobody has read the documents behind the sentences.

The join carries the remaining choice. It returns nothing that the unjoined
scan does not, and it helps in two ways: third-party manuals whose title
page wraps, where the unjoined scan stops at a fragment that clears the
floor -- a few words of a product name -- and the join reaches the title the
document has; and trees the unjoined scan leaves empty. It is also what
1.3.0 already did once it had found its first prose line, so the rule
changes in one respect rather than two.

The preamble paragraph moved nothing in that corpus, where no preamble
wraps. It is kept because the one-heading fallback puts the preamble's
continuation line in reach for the first time, and that line is prose by
every other test the rule applies; the tool would be quoting itself. The
suite is where the wrap is watched.

## Consequences

Every map written by 1.3.0 is stale once, and `--check` says so on the first
run after the upgrade. The description cell is the only one that moves.

The excerpt alone describes about three trees in four of that corpus, and a
handful of those restate the document's filename. The corpus proposal's
criterion is met by the excerpt alone, at the edge of it; the sidecar
remains the remedy for the trees that say nothing and for any row whose
sentence is a poor one.

The furniture list now decides only what is passed by and never what is
published. A line it does not recognize is published as a description where
the prose below it would have been, which is the failure mode the old rule
did not have; the remedy is the sidecar, and the addition is a case.

`__version__` moves to 1.4.0 in the same change, per the rule that a version
which lags is worse than no version.

## Alternatives

Crossing headings. Discarded at tier 1, above, for a marginal gain.

The first prose line without the join. Poorer by the trees the join fills
and by the wrapped titles it completes, for no property the join costs.

Keeping the stop and naming the property table as an opener to skip. That is
the same change with a narrower list: the stop is what fails, not the list.

Leaving the rule and answering with sidecars. A sidecar for most of a corpus
nobody has read is the chore 0010 rejected when it rejected a required line.
