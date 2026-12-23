# 0010. A map row says what the document is, quoted or copied

Date: 2026-09-18
Status: accepted; the excerpt rule is amended by 0011
Proposal: `doc/proposal/map-description.md`

## Context

The map gave every tree a row: slug, title, body path, and the sizes a reader
sizes a retrieval from. The title is the body's first heading, because a
usable title was in the manifest of only a few trees in a private document
corpus.

That corpus was then asked a different question. Given the row and nothing
else, can a reader who has never seen the corpus choose between two trees? A
script read every body and answered: for most trees the first heading is the
source filename or the converting library's default. That held for nearly
every `docx`, every `xlsx` and `accdb`, and nearly every `pptx`; only `pdf`
usually carried a real title. The second heading is `1. Overview` or
`Page 1` almost everywhere, so it is no better.

A row built on the title alone therefore routes a reader who already knows
the filenames, which is not the reader the map is written for.

## Decision

Every tree row carries a description: one line that says what the document
is, and that the generator did not compose. It comes from one of two places,
in that order.

A sidecar, `DIR/<slug>.describe.md`, beside the tree. Its first line names
who wrote it; the first line of prose after that is what the row carries.

An excerpt otherwise: the first sentence of prose under the heading after the
body's first heading, past the `Source:` preamble every extractor writes.
Furniture is not a description -- a mail header, a page number, a bare
number, a table row -- and neither is anything under thirty characters, so
those leave the cell empty.

Either source is cut at a hundred characters, at a word, with an ellipsis.

A sidecar whose first line does not name an author is refused by name, exit
1, and that directory keeps whatever map it already had.

## Why

In that measurement the excerpt described most of the documents, and title
or sentence, either one, said more than the slug in several times as many
rows as the title alone. Where the excerpt fails it fails by format, since a workbook, a
database and a message open with a table or a header rather than a sentence.
That is a floor no import has to earn and no gate has to police.

The sidecar is the ceiling. A required line would make every import owe one
and turn the map into a chore; an optional one costs nothing and is there for
the trees that matter. The pair has the excerpt's floor and the line's
ceiling, which is why neither alone was taken.

A model's line was eliminated outright, on this family's own rule: the
package composes nothing and publishes nothing it did not read. That rule is
what decision 0004 made structural, and a summary in a map would have undone
it in the one file a reader is told to trust first.

That same trust is why the provenance line is required. A description whose
author is unknowable is precisely what the evidence rule exists to prevent,
and a tool that reads a file to publish a line from it must not publish a
file that says nothing about its origin. The line is not copied into the row:
it would cost every row for a fact the sidecar holds one hop away, and the
files table already lists the sidecar.

The sidecar sits beside the tree rather than inside it because a tree is
reseeded whole on every run. A file the tools did not write inside one is
either destroyed by the reseed or, under `--if-changed`, a difference the
comparison was never designed to read. Beside the tree is also where the
corpus already keeps its figure notes.

The cut is a sentence rather than N characters because a character cut lands
mid-word and reads as damage. The hundred is a bound, not a judgment: the
measured sentences ran to roughly twice that, the route has a budget of its
own to keep, and a longer description is the sidecar's to give in full.

## Consequences

`--check` compares the description like any other cell, so a sidecar written
or edited after the last run makes the map stale, and the gate catches it.
`--if-changed` is untouched: a sidecar is outside every tree, so the digest
and settings comparison never sees it.

One column was added to a table this tool owns. `--check` over a corpus
written by the previous release reports every map stale once, which is the
expected first run. `Tree-Format.md` is unchanged, because the sidecar and
the map are both outside every tree.

The furniture list was read off one corpus and will grow. Growing it is a
case beside the map's others and nothing else.

## Alternatives

The title alone. Discarded on measurement: most rows said nothing past the
slug.

A model's line, labeled. Discarded on the rule above.

A line the importer must write, with nothing behind it. Every import then
owes one and a gate has to police it, and the trees nobody described stay as
mute as they were.

A description recorded by the extractor in the manifest. The extractor reads
the document once and could keep the sentence. Against it: the map would then
be wrong for every tree written before the field existed, and the map reads
files precisely so that it is right for a tree written by any release.

The second heading as a better title. Measured: `1. Overview` or `Page 1`
almost everywhere. A document that follows a template puts its purpose under
that heading, not in it.

A sidecar inside the tree, and copying the provenance into the row. Both
covered above.
