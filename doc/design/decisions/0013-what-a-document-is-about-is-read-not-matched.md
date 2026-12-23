# 0013. What a document is about is read, not matched

Date: 2026-09-18
Status: accepted
Proposal: `doc/proposal/map-description.md`, decision log of 2026-09-18

## Context

The map's excerpt quotes the first sentence of prose under the body's
second heading, stepping over whatever furniture sits above it. Decision
0011 made it step rather than stop, and over a private document corpus that
more than doubled the rows described.

A few of the rows it gained say nothing about their document. One is a line
of shell script; the document's opening section is a script. One is a list
of server hostnames. One is a lead-in ending in a colon, which clears the
thirty-character floor by a hair and introduces a sentence it does not
contain.

The furniture list was the design's answer to a useless excerpt, and the
proposal scoped it in the sentence that introduced it: read off one corpus,
grown by a case. Growing it was measured against the script before it was
done. Adding the shapes code opens with -- a sigil, an assignment, a call, a
keyword -- changes exactly one row, from the assignment on the first line to
the `if` on the second. Skipping the shapes on the list lands on the shapes
that are not, and a document whose opening section is code has no bottom to
that.

## Decision

The excerpt is a floor, and it stays one. It quotes, bounded and cheap, and
declines where what it finds is on the short list of things that are not
prose. It is not tuned toward saying what a document is about, because no
rule over the bytes can: the difference between a sentence *about* a document
and a sentence *in* it is not written anywhere in the file.

The furniture list still grows, by the proposal's rule, when a corpus shows
a shape that is furniture by inspection -- a lead-in ending in a colon joins
it with this record. It does not grow to chase aboutness. A row that quotes
content nobody would take for a description is not a missing pattern; it is
a tree waiting for its sidecar.

The ceiling of the description column is a reader. A description that
requires knowing what the document is for is written by something that read
it, into `DIR/<slug>.describe.md`, with a first line naming who. The first
such reader is a model session the operator runs for the purpose; a person
is the second. The tool copies the prose and not the
provenance, as decision 0010 settled.

## Why

Decision 0004 made the same call for pictures: the package never calls a
model, so a description that needs one enters the tree from outside the run,
by a writer the operator invoked, carrying its provenance. This record is
that decision applied to prose. The excerpt is to the sidecar what a gap row
is to `.figures.md`: an honest statement that the tool went as far as bytes
go, and a pointer at where the rest comes from.

The alternative measured was a shape test: publish only what begins with a
capital or a digit, runs four words or more, and is ninety percent letters,
digits and ordinary punctuation. It empties every bad row at the cost of a
few good ones, and most of what it removes are the bad rows themselves. It was
not taken. Its constants are fitted to the one corpus in hand, it replaces
how the excerpt decides anything rather than adding a case to what it skips,
and the row it is best at emptying is the one a sidecar was always going to
have to fill. A rule that buys an empty cell for a document that opens with
code is not worth a mechanism; the tool's own remedy costs one file.

Tier 1 of the decision ladder discarded the longer denylist on the
measurement above. Tier 7 left the excerpt as it stands rather than adopting
the shape test: both are correct, both are reliable, and the default that
satisfies most circumstances is the one that keeps the mechanism the design
chose and puts the effort where descriptions come from.

## Consequences

The excerpt will sometimes publish content as a description, and the design
now says so. A reader who meets such a row has one remedy, and it is the
same remedy for every such row.

Coverage over the corpus measured stands at about three rows in four by the
criterion's own test, which asks only that the text is not the slug. The real
number of rows that say what the document is about is lower and is not
mechanically knowable. Raising it is corpus work: one sidecar per tree that
matters.

The measurement was made over a private document corpus and is not
reproducible from this repository, because the bodies it reads are not
public. Its finding is that the denylist cannot reach code, and that is what
a later session should weigh before reaching for the furniture list again.

## Alternatives

Grow the furniture list with code shapes. Measured; reaches the next line of
the same script. Discarded at tier 1.

The shape test above. Correct, and not adopted, for the reasons given.

A required sidecar for every tree. Decision 1 of the proposal discarded it at
tier 2, on the ground that every import would owe one and a gate would
police it. A skill that writes them cheaply weakens that objection without
removing it: a tree extracted between skill runs still wants a row, and the
excerpt is what gives it one.
