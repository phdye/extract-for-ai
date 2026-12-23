# Leaf facilities

Read when: you need one of the small shared helpers and want its exact
behavior.

Layer 0 of `common`: pure or nearly so, blind to format, with no opinion
about control flow. A leaf earns its place by three tests — it can be
certified on its own, it would read the same in a repository that had never
heard of documents, and calling it twice with the same arguments does the
same thing.

## Digests and names

    common.sha256_of(path)                 hex digest, streamed in 1 MiB blocks
    common.slugify(text, fallback="document")

`slugify` lowercases, replaces runs of non-alphanumerics with a single dash,
and strips leading and trailing dashes. A name that slugifies to nothing
becomes `fallback`, which should be the tool's own noun — deck, workbook,
database — because a directory called `document` next to a file called
`.pptx-extract` is a small lie about what was read.

## Markdown and dates

    common.md_escape_cell(text)      pipes escaped, newlines to <br>
    common.iso(value)                ISO 8601 for date, time and datetime

`md_escape_cell` is for table cells specifically; a pipe inside one would
otherwise end the column and a newline would end the row.

`iso` passes anything that is not a date or time through unchanged, which is
what makes it safe to map over a properties dict.

## Paths across Cygwin and Windows

    common.native_path(path)         POSIX path -> native, only if needed
    common.to_windows_path(path)     always, for handing to a Windows program

`native_path` translates only when the path does not already resolve, so an
ordinary relative path is untouched and the call costs nothing. It returns
the input unchanged off Windows, without `cygpath`, or when the translation
does not resolve either.

`to_windows_path` is for arguments to a native Windows program invoked from a
POSIX-emulating shell, which is the case LibreOffice presents.

## Writing

    common.write_text(path, text)          utf-8, newline="\n"
    common.write_json(path, payload)       indent 2, ensure_ascii False

Both force LF regardless of platform. Two runs on different hosts then
produce byte-identical trees, which is what makes a digest comparison across
machines mean anything.

## The environment

    common.env_flag(prefix, name)    True, False, or None when unset
    common.env_value(prefix, name)   the string, or None when unset or empty

`env_flag` is tri-state on purpose: a caller must be able to tell "the
variable says false" from "the variable is not set", because the second falls
through to the built-in default and the first does not. A value that is
neither true-ish nor false-ish raises `SourceError` with `EXIT_USAGE`, naming
the variable and the accepted words. `TRUE_WORDS` and `FALSE_WORDS` carry
them.

## Running another program

    result = common.run_command(command, timeout, what, soft=False)

The only `subprocess.run` in the distribution. Every caller passes a list, so
there is no shell to quote for, and every caller passes a timeout, because
the failure this prevents — a converter that wedges and takes the run with it
— has no recovery from outside but a signal.

On a timeout it raises `SourceError` with `EXIT_CONVERT`, naming `what` and
the budget. With `soft=True` it returns None instead, for a call whose failure
has a defined fallback; `native_path` uses that, because a `cygpath` that
does not answer should leave the path alone rather than fail the run.

`CONVERT_TIMEOUT` is 300 seconds and `CYGPATH_TIMEOUT` is 10. The first is
generous because a legitimate hundred-megabyte deck on a slow machine is
real; the second is short because path translation either answers at once or
is broken.

## Failing one document

    raise common.SourceError(message, code=common.EXIT_FAIL)

A failure attributable to one input, carrying the exit code the caller should
use. `run` catches it, reports it through the console, and carries on to the
next document, so a batch survives one bad file. Anything else that escapes
`extract_one` becomes exit 1, except at debug volume, where it is re-raised
for the traceback.
