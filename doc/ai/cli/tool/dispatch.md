# extract-for-ai

Read when: you have a folder of mixed documents rather than one file, or
want the map that sits above the trees.

Shared behavior is in `../option.md`. This command is not an extractor and
writes no tree of its own.

    extract-for-ai [options] <path>...

    reads      a file, or a directory walked in sorted order
    writes     one tree per file, at the mirrored path, plus MAP.md
    env        EXTRACT_FOR_AI_
    extra      none; the standard library only
    json key   documents, and unhandled beside it
    config     .extract-for-ai.toml and the rest in ../config.md

Each file goes to the tool that reads it, by extension. The table comes off
the tools' own declarations, so every format any tool reads is covered,
`.doc`, `.xls` and `.ppt` included.

## Its own options

    -j, --jobs N            run up to N tool processes at once  [default: 1]
        --tool-timeout SEC  give up on a tool, per document in its batch
                            [default: 0, no ceiling]
        --map               write MAP.md above the trees  [default]
        --no-map            extract without it
        --exclude NAME      skip a directory of this name at any depth;
                            repeatable

`--exclude` is one list for both walks: the dispatcher does not descend into
such a directory and the map it runs afterwards does not map it. It is not
passed on to the tools, which do not have it.

`--tool-timeout` is off by default because the thing that wedges is a
converter, and every tool bounds its own with `--convert-timeout`. A wall
clock here would kill honest work: a recording takes minutes, and a batch
takes that many times over. A batch that runs out of time has its documents
rerun one to a process, each with a budget of its own, so the document that
hangs is the one that is lost.

`--output DIR` means something slightly different here: it is the root of a
mirror, not one parent. A file at `<path>/sub/x.docx` gets its tree at
`DIR/sub/x/`. Without it each tree lands beside its source.

## What it passes on, and what it does not

The shared options that are about a run rather than one document go to every
tool it starts: `--force`, `--dry-run`, `--strict`, `--redact`,
`--if-changed`, `--timestamp`, `--color` and the volume. They are stated
outright, so a value settled from this command's configuration files is not
overridden by a tool's own.

Options that belong to one tool are not passed on and do not need to be:
every tool reads its own layered configuration files and its own
environment.

## What the report says, per file

    extracted     a tree was written
    unchanged     --if-changed, and the tree there is current
    would write   --dry-run
    refused       two files would land on this tree
    failed        the tool returned no result for it

and, separately, every file no tool claims, as `no extractor`. Under
`--strict` those make the run exit 5.

## Exit codes

    0   every file was read
    1   a tool failed, or two files would have shared a tree
    2   usage
    5   --strict, and a gap was recorded or a file was left unread

otherwise the worst any tool returned. A tool's own codes reach you
unchanged: 3 for a missing converter, 4 for a document that would not parse.

## Two things worth knowing

A document that kills its tool costs that document alone. Documents go to a
tool in batches; a batch that comes back without a result for every document
it was given has the rest rerun one to a process.

A directory that already holds a tree is not walked into, so pointing this
at a folder that holds both sources and their output does not re-extract the
output.
