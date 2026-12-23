# Running an extraction from code

Read when: you want an extraction to happen inside your process.

## The simplest call

    from extract_for_ai import pdf_extract

    code = pdf_extract.main(["--output", "out", "report.pdf"])

`main(argv=None)` takes the argument list without the program name, and
returns an exit code rather than raising `SystemExit`. With `argv` as None it
reads `sys.argv[1:]`, which is what the console script does.

Everything the command line does, this does: the environment is consulted,
the configuration files are read with the project walk starting from the
process's working directory, `--json` writes to stdout, diagnostics go to
stderr, and the return value is the worst code any document produced.

Seven modules, one shape: `docx_extract`, `pptx_extract`, `xlsx_extract`,
`pdf_extract`, `msg_extract`, `accdb_extract`, `screencast_extract`.

## The exit codes as constants

    from extract_for_ai.common import (
        EXIT_OK, EXIT_FAIL, EXIT_USAGE, EXIT_CONVERT, EXIT_PARSE, EXIT_GAPS)

    if code == EXIT_CONVERT:
        ...install LibreOffice...

Compare against these rather than against integers. `../../cli/exit-code.md`
says what each means and what to do about it.

## One document, without the command line

    extract_one(source, options, console)

`source` is a path. `options` is an argparse namespace as `build_parser` and
`settle` produce it — every option the tool accepts, already filled in from
the environment and the defaults. `console` is a `common.Console`.

It returns the per-document record: the dict that lands in the `--json`
array. `../../cli/report.md` lists the keys per tool. Every record from a
gap-recording tool carries `gaps` as a count, and `run` refuses one that does
not; calling `extract_one` yourself skips that check along with everything
else `run` does. It raises `common.SourceError` for a failure attributable to
this one document, and the exception carries the exit code the caller should
use.

    from extract_for_ai import common, pdf_extract

    parser = common.build_parser("pdf-extract", pdf_extract.__doc__,
                                 "<document>", flags_on=("images",),
                                 flags_off=("source",),
                                 values=(("max_pages", "N"),))
    options = parser.parse_args(["report.pdf"])
    common.settle("PDF_EXTRACT_", options, ("source",), ("images",),
                  (("max_pages", "N"),))
    console = common.Console("pdf-extract", common.NORMAL)

    record = pdf_extract.extract_one("report.pdf", options, console)

That reads no configuration file; pass `settings=common.configure(...)` to
`settle` for the files a command-line run would read. `option.md` has the
call.

That is more ceremony than most callers want, and `main` is the reason it
exists. Reach for `extract_one` when you need the record for one document
without a process boundary, or when you are driving the loop yourself.

Each tool's `main` shows its own `build_parser` arguments; read the module's
last ten lines rather than guessing them.

## Catching what goes wrong

    from extract_for_ai.common import SourceError

    try:
        record = pdf_extract.extract_one(path, options, console)
    except SourceError as error:
        code = error.code            # 1, 2, 3 or 4

`run` catches this for you, reports it through the console, and carries on to
the next document. Anything else raises out of `extract_one` and, under
`run`, becomes exit 1 — except at debug volume, where it is re-raised so a
traceback is available.

## What is not offered

There is no function returning parsed content in memory. A tool writes a
tree, and the tree is the result; `extract_one` returns counts and a digest,
not the document. If you want the content, read the tree — `../tree/read.md`.

That is a design position rather than an omission. The tree is the interface
every caller has, in every language, and a second in-memory shape would be a
second thing to keep true.
