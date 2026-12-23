# Invoking a tool

Read when: you need the shape of a command, or you are running a batch.

Answers: argument form, where trees land, batching, dry runs, what the tool
does about an existing directory.

## Shape

    <name>-extract [options] <document>...

The tool is named for the extension it reads, and so are the console script,
the install extra and the Python module. A file with `.pptx` in its name
tells you the tool is `pptx-extract`, the extra is `pptx`, and the module is
`extract_for_ai.pptx_extract`. Nothing else needs looking up.

One exception: `screencast-extract` is named for what it reads, because a
recording has no one extension. Its extra is `screencast` and its module
`extract_for_ai.screencast_extract`.

Options and the document list may interleave. Options use dashes; underscores
appear only in Python identifiers and environment variable names.

## Where the tree lands

By default, beside the source: `docx-extract a/report.docx` writes
`a/report/`. The directory is named from the source filename, slugified.

`--output DIR` names the **parent** directory the trees are created in, never
a tree to write. One run takes many documents and each gets its own tree, so
an option naming a single destination could not express the ordinary case.
`DIR` must already exist; a path that is not a directory is a usage error.

    docx-extract --output /tmp/out a.docx b.docx     # /tmp/out/a, /tmp/out/b

One exception: `msg-extract` names the tree from the message subject rather
than the filename, because a folder saved out of a mailbox holds files whose
names differ only in a timestamp.

## Batching

Many documents per run. One unreadable document does not take the batch
down: the run continues, and the process returns the worst exit code any
document produced. So a batch of forty PDFs where one is encrypted exits 4,
and the other thirty-nine trees are on disk.

## An existing directory

The tree is wholly derived, so every run reseeds it. An edit made inside a
tree does not survive the next run.

A tool replaces a tree it wrote, which it recognizes by the marker file
`.<name>-extract`. A directory without that marker is somebody else's, and
the tool refuses it and exits 1 unless `--force` says otherwise. A symbolic
link in that position is refused outright; `--force` does not override it.

## Dry runs

`--dry-run` reports what would be written and writes nothing, including the
tree directory itself. The run report still appears, and under `--json` the
per-document record carries `"dry_run": true` and only the counts the tool
could reach without writing. Use it to check `--output` and slug collisions
before committing a large batch to disk.

## Missing libraries

The base install pulls in nothing. A tool whose library is absent says which
extra installs it and exits 1, before touching any document:

    pip install "extract-for-ai[pptx]"

From a checkout, `bin/pptx-extract` builds its own virtualenv on first use
and runs the package from the tree.
