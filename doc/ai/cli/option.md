# The shared option set

Read when: you need to know what an option does, or whether a tool has it.

Answers: the options common to all seven, the `--no-` rule, the volume rule,
and where to look for a tool's own additions.

## Common to all seven

    -o, --output DIR      parent directory for the trees
        --timestamp WHEN  what generator.generated says: epoch seconds or
                          ISO 8601  [default: the clock]
        --if-changed      leave a tree alone when it is already the one
                          this run would write
        --config FILE     read this configuration file and no other
        --config-stop MODE
                          where the search for project files stops
                          [default: ownership,home]
    -f, --force           replace a tree this tool did not write
    -n, --dry-run         report what would be written; write nothing
    -r, --redact          omit person-naming metadata from the manifest
        --json            emit the run report as JSON on stdout
        --strict          exit 5 if anything was recorded as a gap
    -v, --verbose         more detail; repeatable
    -t, --terse           minimal output
    -q, --quiet           errors only
    -d, --debug           trace output
        --color WHEN      auto | always | never
    -h, --help            this text; exit 0
    -V, --version         version; exit 0

`--redact` defaults **on**. The others default off. Redaction drops author
and last-modified-by from the manifest; it does not scrub the body, and the
names stay recoverable from the source document either way.
`screencast-extract` has no author; there `--redact` drops the container's
capture note, and `--redact-pattern` is what replaces text in the body.

## Every flag has a `--no-` counterpart

Including the four volume levels, and including flags that default on:
`--no-force`, `--no-redact`, `--no-json`, `--no-strict`, `--no-images`,
`--no-hidden`. `--no-color` is an alias for `--color never`. An option that
takes a value, such as `--output`, `--timestamp`, `--config` or
`--config-stop`, has none.

`--if-changed` has one, `--no-if-changed`. `--timestamp` does not: it takes
a value, and `--timestamp ""` is the clock.

A default-on flag is unturnoffable without its negation, and the environment
can set either way, which is the whole reason the set is complete.

## Pinning the time, and skipping what has not changed

`--timestamp WHEN` decides `generator.generated`. Below it sits
`SOURCE_DATE_EPOCH`, and below that the clock. Pin it and two runs over an
unchanged document write identical trees, manifest included; a number is
read as UTC, so the same pin is the same tree on every host.

`--if-changed` leaves a tree alone when its marker names this tool, its
manifest parses, `source.sha256` matches the source, `generator.version`
matches the running tool, and `generator.settings` matches the settings this
run would use. All five, because any one alone lets a stale tree through.
`--force` wins. A skipped document is reported as `unchanged`, carrying the
gap count from the manifest already there, so `--strict` still fires for a
tree whose gaps an earlier run recorded.

## Precedence

Command line, then environment, then configuration files, then the
built-in default. `environment.md` has the variable names and `config.md`
the files, `--config` and `--config-stop`.

## Two axes that do not interfere

Volume governs diagnostics on stderr. Format governs the run report on
stdout, which `--json` turns from prose into a document.

Neither silences the other. `-q --json` still writes the whole report,
because the report is a result and volume governs diagnostics only. Results
go to stdout, diagnostics to stderr, at every level.

    quiet    errors only
    terse    errors and warnings
    normal   the default: one line per document, plus its counts
    verbose  per-unit detail, and each gap as a line
    debug    trace, including the converter command line

`-v -v` is debug. `-d` implies verbose.

## What a `--no-` volume flag means

It refuses exactly its own level and says nothing about what you do want.
With a debug level set in the environment, `--no-quiet` leaves debug
standing rather than dropping to normal.

Within one command line the loudest named level wins, except that a level
named and refused in the same command line is refused: the negation is the
more specific statement, and the parser cannot report which came last.
Loudest-wins does not cross sources: `--quiet` beats `verbose = true` in a
file, and a `--no-` flag refuses its level in the environment and the files
alike.

At debug the run says which level it settled on. That line is the only
evidence you have when working out why a level exported by some wrapper is
still in force.

## `--strict`

Any recorded gap becomes exit 5. Without it the rows are still written and
the exit code is unchanged, because a gap is a fact about the document
rather than a failure of the run.

What trips it is broader than a failed read. An image the tool wrote out and
nobody described is a declared gap of its own, so a report carrying one
photograph exits 5 under `--strict`. A caller who wants to fail only on
errors has codes 1 through 4 and should not pass the flag. `../api/tree/gap.md`
has the vocabulary.

All seven honor it. `accdb-extract` did not until 2026-09-12: it accepted the
flag, recorded its gaps, wrote them to the manifest and exited 0 regardless.
A tool that cannot honor `--strict` is now refused outright rather than
running quietly — see `exit-code.md`.

## A tool's own options

    docx    --keep-toc --soffice --convert-timeout
    pptx    --max-slides --soffice --convert-timeout
    xlsx    --hidden --formulas --max-cells --soffice --convert-timeout
    pdf     --images --source --max-pages --render --render-dpi --ocr
            --tesseract --tessdata --ocr-language --ocr-floor
    msg     --attachments --headers --source
    accdb   --data --source --rows --driver
    screencast  --redact-pattern --model --model-path --cluster-threshold
                --vocabulary --tolerance --keep-held --max-duration
                --convert-timeout --ffmpeg --tesseract --whisper --diarizer
                --tessdata --ocr-language --ocr-floor

`--redact-pattern` and `--exclude` are the repeatable options. Every
occurrence is kept, in order, and the command line replaces the
environment's list rather than adding to it. `--exclude` belongs to the two
commands above the tools rather than to an extractor.

Each is described on its tool page under `tool/`.
