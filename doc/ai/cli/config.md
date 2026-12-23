# Configuration files

Read when: a tool is using a setting you did not pass, you want a setting to
hold for every run, or you are deciding what a project directory should
carry.

Answers: which files are read and in what order, what a file may hold,
`--config`, `--config-stop`, and how to see what a run read.

## Where they are

Least specific first. A later file overrides only the keys it sets.

    /etc/<tool>.conf
    <dir>/<tool>/config.toml         for each <dir> in $XDG_CONFIG_DIRS,
    <dir>/<tool>/conf.d/*.toml         the last entry first; default /etc/xdg
    ~/.<tool>.toml
    $XDG_CONFIG_HOME/<tool>/config.toml        default ~/.config
    $XDG_CONFIG_HOME/<tool>/conf.d/*.toml
    .<tool>.toml                     in each directory the walk reaches,
                                       the working directory last

`<tool>` is the command name: `pdf-extract`, `screencast-extract`. Each tool
reads only its own files. `~` is `$HOME` when it is set. Fragments under
`conf.d/` are read in lexical order, after `config.toml`.

## What a file holds

TOML, keyed by the option names with underscores:

    output = "trees"
    redact = false
    verbose = true
    model_path = "C:/tools/models/screencast"
    redact_pattern = ["[0-9]{3}-[0-9]{2}-[0-9]{4}"]

    a flag, or a volume level     true or false
    a repeatable option           an array of strings
    (--redact-pattern, --exclude)
    a path (output, PATH options) a string
    anything else                 a string, or an integer: 500 or "500"

A relative path is resolved against the directory of the file that set it,
not against where you run the tool. `output` and every option whose help
shows `PATH` count as paths.

A file that does not parse, an unknown key and a value of the wrong type are
each exit 2, naming the file, before any document is opened.

`config` and `config_stop` are not obeyed in a file. Either one earns a
warning naming the file and is otherwise ignored.

## Precedence

Command line, then environment, then files, then the built-in default, for
every option. A `--no-` flag on the command line overrides a file's `true`.

Volume levels follow the same order, and loudest wins only within one
source: `--quiet` beats `verbose = true`, and `<PREFIX>QUIET=1` beats
`debug = true`. A level the environment sets false refuses the same level in
a file.

## `--config FILE`

    pdf-extract --config ci.toml *.pdf
    PDF_EXTRACT_CONFIG=ci.toml pdf-extract *.pdf

The named file is the whole configuration. Nothing else is read, so a key it
omits falls to the default, not to your user file. This is stricter than
git's `-c`. The command line's beats the variable's. Either is named on
stderr at normal volume, and a file that is not there is exit 2.

## `--config-stop MODE`

How far up the directory tree the search for `.<tool>.toml` goes. A
comma-separated set; the walk ends at the first condition it meets, on the
resolved path. Default `ownership,home`.

    ownership   stop below a directory someone else could write
    mount       stop below a change of filesystem
    project     stop at a directory holding .git or .hg, and read it
    group       stop at a directory holding .<tool>-root, and read it;
                project when there is no such sentinel
    home        stop at $HOME, and read it
    depth:N     stop N levels above the working directory
    root        walk to the filesystem root; may not be combined

Settable only here and in `<PREFIX>CONFIG_STOP`. An unknown token, or `root`
with anything else, is exit 2.

For a group of projects sharing one file at their common root, put
`.<tool>-root` beside it and pass `--config-stop group`. When the default
stops below a sentinel it can see, the run says so and names that option.

## On Windows

A Windows interpreter has no user ids, so `ownership` is not checked there.
A run that reads a project file says so at normal volume and names the modes
that bounded the walk instead. `--config-stop project` or `depth:N` bounds
it further.

## Seeing what a run read

    pdf-extract -v report.pdf          names each file as it is read
    pdf-extract -d report.pdf          also says where the walk stopped
    pdf-extract --json report.pdf      "config": [the files, in order]

`report.md` has the `--json` envelope.
