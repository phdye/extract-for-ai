# The environment

Read when: you are setting defaults for a batch, or a tool is behaving as
though you passed an option you did not.

## The rule

Every option has a counterpart named `<NAME>_EXTRACT_<OPTION>`: the tool's
prefix, then the option uppercased with dashes as underscores.

    PDF_EXTRACT_OUTPUT          -o/--output for pdf-extract
    XLSX_EXTRACT_HIDDEN         --hidden/--no-hidden for xlsx-extract
    DOCX_EXTRACT_SOFFICE        --soffice for docx-extract
    ACCDB_EXTRACT_DRIVER        --driver for accdb-extract
    SCREENCAST_EXTRACT_MODEL_PATH  --model-path for screencast-extract

The seven prefixes are `DOCX_EXTRACT_`, `PPTX_EXTRACT_`, `XLSX_EXTRACT_`,
`PDF_EXTRACT_`, `MSG_EXTRACT_`, `ACCDB_EXTRACT_` and
`SCREENCAST_EXTRACT_`. There is no shared prefix across the family; setting
one tool's variable never reaches another.

## A repeatable option

`SCREENCAST_EXTRACT_REDACT_PATTERN` carries one pattern per line, since a
regular expression may contain any other separator. A `--redact-pattern`
on the command line replaces the environment's list rather than adding to
it.

`EXTRACT_FOR_AI_EXCLUDE` and `EXTRACT_FOR_AI_MAP_EXCLUDE` carry one
directory name per line and follow the same rule.

## Precedence

Command line, then environment, then configuration files, then the built-in
default. An option given on the command line wins whatever the environment
says, and a variable wins whatever a file says. `config.md` has the files.

## The configuration files

    <PREFIX>CONFIG        --config: this file and no other
    <PREFIX>CONFIG_STOP   --config-stop: where the project walk stops

`<PREFIX>CONFIG` is named on stderr whenever it takes effect, because it
switches off every file the user keeps. `<PREFIX>CONFIG_STOP` and the command
line are the only ways to set the stop set; a file cannot.

`HOME`, `XDG_CONFIG_HOME` and `XDG_CONFIG_DIRS` decide where the user and
system files are looked for.

## Booleans

`1`, `true`, `yes`, `on` and their negatives `0`, `false`, `no`, `off`.
Case and surrounding space do not matter.

Anything else is a usage error naming the variable and the accepted words,
and the run exits 2 before reading a document. A typo that silently read as
false would be worse than a refusal, which is why this is not lenient.

## Volume levels

    <PREFIX>QUIET  <PREFIX>TERSE  <PREFIX>VERBOSE  <PREFIX>DEBUG

A level set here is used only where the command line neither named a level
nor refused one, and beats a level a configuration file sets. A level set
false here refuses that level in the files. `--no-quiet` refuses the quiet level and nothing else, so a
debug level in the environment survives it. See `option.md`.

## An exported level you cannot see

A wrapper that exports a level leaves its caller no obvious way out, which is
why the four `--no-` flags exist. Run with `-d` and read the first debug
line: it names the level the run settled on.

## Paths

`<PREFIX>OUTPUT` and any value option whose argument is a path go through
the same translation the command line does, so a POSIX path from a Cygwin
shell resolves for a native Windows interpreter. A path that already
resolves is left alone.
