# extract-for-ai-map

## What this command is

Not an extractor, and not part of the tree format. It writes `MAP.md` above
the trees: a layer a reader arriving with a question and no tree in mind can
route through.

A tree says everything about one document and nothing about which document to
open. In a measurement over a private document corpus, a good share of the
manifests were at least as large as their bodies and many trees held a
single unit, so choosing between trees by opening manifests costs more than
reading the documents. A row per tree for that whole corpus fit in a few
pages of text.

## Two maps, not more

`DIR/MAP.md` lists the directories below it that hold anything, with the
trees, other files and characters each one holds. Each such directory's own
`MAP.md` carries two tables, either omitted when empty:

    Trees   slug, title, description, body path, characters in the body,
            units, characters in the largest unit, gaps
    Files   every other file, by name and size, with the first heading of
            a .md

A reader who sees one unit of a couple of thousand characters opens the body
and never the manifest; one who sees two hundred units opens the manifest
next (illustrative figures). That is the whole
purpose of the unit and largest-unit columns.

Two maps is the budget: the root's index, then one directory's tables. A
third level would be a directory tree with extra steps.

## Counted, not copied

The map counts characters from the files themselves rather than reading them
out of the manifests, so it is right for a tree written by any release --
including every tree written before `characters` existed.

The title is the body's first heading. It has to be: in the same
measurement, few trees carried a usable title in the manifest. Where the heading says no more than
the slug already does -- which is what Office writes for a document nobody
titled -- the slug stands alone. The extension comes off before that
comparison, because a tree is named for the stem: `charter.docx` slugifies to
`charter-docx` and would otherwise miss every filename the rule exists to
catch.

## A row that says what the document is

The title is not enough. Over a second private corpus, measured on
2026-09-18, the first heading was the source filename or the converting
library's default for most trees, so a row built on the title alone routes
only a reader who already knows the names.

The description column carries one line, and the generator composes none of
it. Two sources, in order:

    sidecar    DIR/<slug>.describe.md, beside the tree.  Its first line
               says who wrote it; the first line of prose after that is
               what the row carries.
    excerpt    the first sentence of prose under the heading after the
               body's first heading, the `Source:` preamble skipped.

The excerpt is the prose under that heading, whatever sits above it in the
same section. A property table, a mail header, a page number or a figure is
stepped over; the prose below is joined and cut at its first sentence. In
that corpus the rule 1.3.0 shipped stopped at the first such line and
described well under half the trees; reading past it more than doubled that.
The largest family in that corpus writes a property table under every first
section heading, and it is about half the corpus on its own.

The scan stops at the next heading rather than crossing it. A rule that
crossed found barely more, and what it returns where the section is empty
is the first prose of the section after -- a deck answers with slide three's
caption and a study with a glossary row, and the row then asserts something
about the document that is not true. A sentence under thirty characters is a
label rather than a description and is left out. A body with one heading is
read under that one, and the `Source:` preamble is skipped as the paragraph
it is, since its continuation line is prose by every other test here.

The short list of what counts as furniture was read off one corpus and will
grow, which is a case beside the map's others and nothing else. What it
decides is now only what is passed by, never what is published: a line it
does not recognize becomes a description where the prose below it would
have, and the remedy for that is a sidecar. A paragraph that ends in a colon
is furniture too, `This guide covers the following:`, and the scan steps
over it to the paragraph below; a colon with the rest of its sentence after
it is prose.

Every reader of a body here takes the same line model: a markdown line is
what a newline delimits, with a CRLF's carriage return taken off. Python's
`str.splitlines()` also ends a line at a vertical tab, a form feed and the
Unicode separators, and PowerPoint writes the vertical tab as its in-shape
line break; under that reading the tail of a slide heading became prose
under it, and the row published part of the title as the description while
the title cell held all of it. No markdown renderer agrees: inside a line
those characters are whitespace. Measured on decks built in code with the
suite's own builder and on the PDF fixtures, the two readings differ only
on bodies carrying a vertical tab. A cell folds every one of those
characters to a space, so the map itself splits the same way by either
rule. `pptx-extract` no longer writes the character into a body: a soft break
in a title becomes a space and one in a table cell a line break. The map
still reads trees written before that, so it keeps the rule.

Either source is cut at a hundred characters, at a word, with an ellipsis. A
character cut lands mid-clause and reads as damage; the bound is what keeps a
directory of a few dozen trees inside the route's budget.

An empty cell is an empty cell. The row does not say why it is empty, because
the reader can see that it is and the sidecar is the remedy.

## What the excerpt cannot do

It cannot tell a sentence about the document from a sentence in it. Nothing
in the bytes marks which is which, so a body that opens with its content
rather than with a statement of what it is -- a script, a list of hosts, the
first step of a procedure -- hands the excerpt content, and the excerpt
publishes it. Over the corpus measured that was a few rows, and the list of
shapes it skips was tried against the first of them: skipping the
shapes on the list lands on the shapes that are not, one line down, and a
document whose opening section is code has no bottom to that.

So the excerpt is a floor by construction, and the design does not tune it
toward aboutness. A description that requires having read the document is
written by something that did, into the sidecar, with its author on the
first line. That is decision 0004's arrangement for pictures applied to
prose, and decision 0013 records it. A row that quotes content nobody would
take for a description is not a missing pattern; it is a tree waiting for
its sidecar.

## Whose words a description is

A map is the one file a reader is told to trust before opening anything else,
so a line in it whose author is unknowable is the thing this family's
evidence rule exists to prevent. A sidecar whose first line does not name who
wrote it is refused by name, exit 1, the way a hand-written `MAP.md` is, and
that directory keeps whatever map was already there rather than gaining one
written by a failing run.

The provenance line itself is not copied into the row. It would cost every
row for a fact the sidecar holds one hop away, and the files table already
lists the sidecar, since it is a `.md` beside the trees.

The sidecar sits beside the tree rather than inside it because a tree is
reseeded whole on every run: a file the tools did not write inside one is
either destroyed by the reseed or a difference `--if-changed` was never built
to read. Being outside every tree, it is also invisible to `--if-changed`,
so a map is recomputed on every run that reaches it, as it was before.

## A map is a function of the files below it

No clock, no absolute path, sorted rows. Two runs write the same bytes, so a
committed map diffs only when the trees do, and `--check` can be a gate.

## Whose file it is

Every map this tool writes opens with a comment line saying so, then three
lines telling a reader the order to read in. A `MAP.md` without that first
line is somebody's own document: it is refused, exit 1, unless `--force` says
otherwise -- the same rule that stops a tool reseeding a directory it did not
create.

A directory that no longer holds anything loses the map written there. Left
behind, it would be the one file in the tree that lies.

## A directory the caller says is not content

The walk goes everywhere under the root that is not a dot-directory and not
a symbolic link, which is the right default and the wrong answer for a
repository's working annex. Where a repository's conventions keep such a
directory uncommitted and forbid committed files to refer to it, a root map
naming it cannot be committed at all, and the maps written inside it are
litter in somebody's working area.

`--exclude NAME` is how the root's owner says which. It matches a directory
name at any depth rather than a path: the annex has one name wherever it
sits, and a path would have to be repeated for every root. Nothing inside an
excluded directory is mapped, counted, or named in the index.

The tool is right not to know about git. It is corpus-agnostic by its own
instructions, and reading `.gitignore` would make it the parser of a syntax
it has no other reason to hold; what it lacked was any way to be told. The
option has the environment and configuration counterparts every option in
the family has, so a corpus says it once in its own file rather than on
every run.

Excluded means untouched, including a map already in there. A tool that
deleted files inside a directory it was told to stay out of would be worse
than the litter it was removing, and what is in the annex is the operator's.

## A second command, not a mode of the first

`extract-for-ai map` would make a folder named `map` ambiguous, and `--check`
has nothing to do with extracting. The dispatcher runs this command at the
end of every run that wrote or skipped a tree, which is what keeps a map from
being something a gate has to catch; `--no-map` turns that off. It carries
`--exclude` too, and hands its list to this one, so that a directory the
dispatcher did not extract from is not mapped either: two walks, one list,
because two lists would drift.

## Not verified

The two-map budget rests on the corpus measured on 2026-09-17, where no
directory held enough trees for one directory's table to become the problem
the root's index solves. A folder of a thousand trees in one directory would
want a third level, and nothing here would tell you so.

The furniture the excerpt reads past was read off one private corpus. A line
no document in that corpus opened with will be published as a description,
and nothing here would tell you that either; the remedy is a sidecar, and
the addition is a case.

How many of the excerpted sentences describe their document badly is a
judgment and was sampled rather than counted: about half of those the new
rule finds and the old one did not were read on 2026-09-18, and a few of
them were a slide byline, a disclosure legend or a restated filename.
Nobody has read the documents behind them.
