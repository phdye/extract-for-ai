# The marker

Read when: you are identifying a tree, or a tool has refused to replace one.

## What it is

A file named `.<name>-extract` at the root of the tree, written before
anything else. Plain text, two lines:

    Written by pdf-extract 1.0.0. Everything here is derived from the source
    document and is replaced wholesale on each run.
    body: document.md

## The two jobs it does

**It says the tree is this tool's to replace.** A tool refuses to delete a
directory it did not write unless `--force` says otherwise, and the marker is
what it looks for. A symbolic link in that position is refused outright, and
`--force` does not override that.

**It names the body file.** `body:` names the file holding the whole
document. The tree holds the text twice, whole and split, so a reader that
takes both counts everything twice; this line is how a reader picks the whole
one without a table of every tool that has ever existed.

## Reading it

Take the value after `body: ` on the line that starts with it. The first
line's wording is prose and may change; the `body:` line is the interface.

Parse the tool name from the filename, not from the sentence: the file is
`.pdf-extract` and the tool is `pdf-extract`.

## Why not just read the manifest

Because the marker is written first and the manifest last. A run that died
partway leaves a tree with a marker and no manifest, and a reader that
insists on the manifest cannot even tell whose tree it is looking at.

## One legacy name

`pptx-extract` was called `deck-extract` until 2026-09-10, and accepts a
`.deck-extract` marker as its own so that an existing tree does not suddenly
demand `--force`. It writes only `.pptx-extract` in its place, so the old
name leaves on the first run. The acceptance is removed in the release after
the first published one.
