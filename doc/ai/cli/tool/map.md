# extract-for-ai-map

Read when: you want the map above a set of trees, or are checking that a
committed one is current.

This command is not an extractor. It reads trees and writes `MAP.md` beside
them; it never opens a source document and never writes inside a tree.

    extract-for-ai-map [options] <directory>...

    reads      directories holding extracted trees
    writes     MAP.md at the root and in each directory that holds anything
    env        EXTRACT_FOR_AI_MAP_
    config     .extract-for-ai-map.toml and the rest in ../config.md
    extra      none; the standard library only

## Its own options

        --check             write nothing; exit 1 naming every map that is
                            missing, out of date, or left behind
    -f, --force             replace a MAP.md this tool did not write
        --no-force          refuse to touch one  [default]
        --exclude NAME      skip a directory of this name at any depth;
                            repeatable
        --config FILE       read this file and no other
        --config-stop MODE  where the walk for project files stops
                            [default: ownership,home]

Not every directory under a root is content. `--exclude` names one that is
not, by name rather than by path, at any depth: nothing inside it is mapped,
counted, or named in the root's index, and a map already sitting in there is
left where it is. A repository's working annex is the case it was added for,
and `exclude = ["annex"]` in the corpus's own configuration file is how that is
said once rather than on every run.

This command has none of the options that are about extracting a document,
so a configuration file setting one is exit 2 naming the key, rather than a
setting quietly ignored.

## What the two maps hold

The root's map indexes the directories below it: path, trees, other files,
characters in all the bodies.

Each directory's own map has two tables, either omitted when empty. Trees:
slug, title, description, body path, characters in the body, units,
characters in the largest unit, gaps. Files: every other file by name and
size, with the first heading of a `.md`.

Use the unit columns to decide what to open. One unit of a couple of
thousand characters means open the body. Two hundred units means open the manifest next.

Counts are of the file as written; divide by four for tokens, to first
order. They are counted from the files rather than read out of the
manifests, so a map is right for a tree written by any release.

## What the description says

One line saying what the document is, quoted from the body or copied from a
sidecar. Nothing in it is composed. A title alone is not enough: most
documents carry their source filename as the body's first heading.

Write one yourself in `DIR/<slug>.describe.md`, beside the tree and never
inside it, since a tree is reseeded whole on every run:

    Written by Philip Dye, 2026-09-18.

    The weekly report that totals support tickets by product, and how to
    rerun it when a week is missing.

The first line says who wrote it and is not copied into the row; a reader who
wants it opens the sidecar, which the files table lists. A sidecar whose
first line does not name an author is refused, exit 1, and that directory's
map is left as it was.

With no sidecar the row gets the first sentence of prose under the heading
after the body's first heading, past the `Source:` preamble. A property
table, a mail header, a page number, a figure or a paragraph ending in a
colon above that prose is read past. The scan stays in that section: where
it holds no prose the cell is left empty rather than filled from the section
after, which would describe that section and not the document. A sentence
under thirty characters is left out too. A body with one heading is read
under that one. Either source is cut at a hundred characters, at a word.
A line is what a newline ends: a vertical tab or a form feed inside a
heading leaves it one heading, and becomes a space in the row.

The excerpt is a floor. It quotes the first prose it finds, and it cannot
tell whether that prose is about the document or merely in it; a body that
opens with a script or a list of hosts gets that as its row. Where a row
says nothing, write the sidecar. That is what it is for, and no option or
rule in this tool will do it instead.

`--check` compares the description like any other cell, so a sidecar written
or edited since the last run makes the map stale. A sidecar is outside every
tree, so `--if-changed` never sees it.

## What it will not touch

A `MAP.md` whose first line is not this tool's comment is somebody's own
document: it is refused, exit 1, unless `--force`. A directory that no
longer holds anything loses the map written there.

A map has no clock and no absolute path and its rows are sorted, so two runs
write the same bytes and `--check` can be a gate.

## Exit codes

    0   every map is written, or --check found none wrong
    1   a map could not be written, a sidecar was refused, or --check
        found a map wrong
    2   usage
