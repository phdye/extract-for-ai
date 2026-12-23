# The command-line layer

Read when: you are giving a tool the family's option set, or driving one
without its `main`.

Layer 2 of `common`. What these produce is documented for users in
`../../cli/option.md`.

## The whole flow, in one call

    common.run(prog, version, prefix, doc, metavar, extract_one,
               requires=(), flags_off=(), flags_on=(), values=(),
               argv=None, extra=None, json_key="results", gaps=True,
               repeated=())

This is every extractor's `main`, given its per-source worker. It parses,
handles `--help` and `--version`, reads the configuration files, settles the
options, resolves the volume, builds the console, checks the required
imports, loops the sources, and writes the JSON report with the files it
read. It returns the worst exit code.

| Parameter | What it is |
|---|---|
| `prog` | The console name, `pdf-extract` |
| `version` | `extract_for_ai.__version__` |
| `prefix` | The environment prefix, `PDF_EXTRACT_` |
| `doc` | The module docstring, which is the help text |
| `metavar` | The argument placeholder, `<document>` |
| `extract_one` | The worker, called once per source |
| `requires` | `(module, package)` pairs to import-check before starting |
| `flags_off` | Tool flags defaulting false |
| `flags_on` | Tool flags defaulting true |
| `values` | Value options, each a name or a `(name, metavar)` pair |
| `extra` | The install extra to suggest; defaults to the first token of `prog` |
| `json_key` | The `--json` envelope key |
| `gaps` | Whether this tool records gaps, which gates `--strict` |
| `repeated` | Value options that may be given more than once, each a `(name, metavar)` pair |

`gaps=False` withholds `--strict`. An option documented as changing the exit
code on a gap, in a tool that cannot record one, is a claim about what the
tree contains, and a reader takes its presence as evidence the tool looked.

A `repeated` option collects every occurrence, in order, into a list. Its
environment counterpart carries one value per line, and the command line
replaces it rather than adding to it. `screencast-extract`'s
`--redact-pattern` and the two upper commands' `--exclude` are its users.

`json_key` defaults to `results`, and three of the seven leave it there. If you
are adding a tool, pass your own plural.

## The obligation `gaps=True` creates

Declaring it means `extract_one` must return `"gaps": <count>` in every
record that is not marked `dry_run`. `run` decides exit 5 on that count and
has no other view of what your `Gaps` holds.

Since 2026-09-12 a record without the key is refused: `console.error` names
the tool as the defect's owner rather than the file, and the run returns
`EXIT_FAIL`. This happens on every run, not only under `--strict`, so the
first run of a new tool finds it rather than the first run that happened to
pass the flag.

The alternative — handing `run` the `Gaps` object itself — was considered and
not taken. The refusal gets the same property at four lines instead of a
signature change across every tool. The residual hole is a tool that returns
`"gaps": 0` unconditionally, which passes everything; only a behavioral case
against a fixture that produces a gap catches that, and those live per tool.

## The pieces underneath

`run` is a convenience composed from these, not the only way in. A tool that
does not fit the shared flow composes them itself.

    parser = common.build_parser(prog, doc, metavar, flags_off, flags_on,
                                 values, gaps=True, repeated=())
    options = parser.parse_args(argv)
    keys = common.config_keys(flags_off, flags_on, values, gaps=True,
                              repeated=(), shared=None)
    settings = common.configure(prog, prefix, options, keys)
    common.settle(prefix, options, flags_off, flags_on, values, gaps=True,
                  repeated=(), settings=settings)
    level = common.resolve_volume(prefix, options, settings)
    console = common.Console(prog, level, options.color)
    settings.say(console)

**`build_parser`** adds the shared options, then yours. Every flag gets its
`--no-` counterpart, including the ones defaulting true, because a default-on
flag is unturnoffable without one and the environment can set either way.
Flags default to None rather than to a boolean, which is what lets `settle`
tell "unset" from "set false".

A value option may name its own metavar: `("max_pages", "N")` rather than
`"max_pages"`. Labelling every one PATH once made `--rows N` document one
thing and the usage line say another.

**`build_parser`** also adds `--config FILE` and `--config-stop MODE`, which
have no `--no-` form.

**`config_keys`** maps every key a configuration file may set to the kind of
value it takes: `flag`, `text`, `path`, `list`, `paths` or `color`. The keys
are the parser's destinations, including the four volume levels.

`shared` is the set every extractor carries, `common.SHARED_OPTIONS`, and
defaults to it. A command that is not an extractor passes its own, `{}` for
none of them: `extract-for-ai-map` does, because a file setting `output` for
a command that has no `--output` would be a setting silently ignored, and an
unknown key is exit 2.

**`settle_repeated`** fills the repeatable options alone, from the
environment a value to a line and then from the files. `settle` calls it; a
command whose other options are not an extractor's calls it directly rather
than restating the rule.

**`configure`** reads the files a run is owed into a `Settings`: the named
file alone under `--config` or `<prefix>CONFIG`, otherwise the system and
user files and then the project walk. It raises `SourceError` with
`EXIT_USAGE` for a file that does not parse, an unknown key, a mistyped
value, a named file that is not there, or a bad stop set. `Settings.files`
is the merge order, `Settings.get(key)` a merged value with paths already
resolved against their file, and `Settings.say(console)` emits what the
reading found once the console exists. `../../cli/config.md` has the rules.

**`settle`** fills every unset option from the environment, then from
`settings` when it is given, then from the default, and normalizes
`--color`. Without `settings` no file is consulted, as before 2026-09-17. Any value whose metavar is `PATH` goes
through `native_path`, so a Cygwin path from the invoking shell resolves for
a native Windows interpreter. Raises `SourceError` with `EXIT_USAGE` for a
bad boolean or a bad `--color`.

**`resolve_volume`** applies the rule in `../../cli/option.md`: loudest wins
within one source, each `--no-` refuses exactly its own level and is not
itself a level, and each later source (the environment, then the files in
`settings`) supplies a level only where no earlier one named or refused it.

## The walk for project files

    modes, depth = common.stop_modes("ownership,home")
    walk = common.walk_ancestors(prog, start, modes, depth, home=None,
                                 uid=None, groups=None)

`stop_modes` parses a `--config-stop` value and raises `SourceError` with
`EXIT_USAGE` for an unknown token or `root` in combination. `STOP_DEFAULT`
is the default set.

`walk_ancestors` returns a `Walk`: `directories`, root-most first, whose
`.<prog>.toml` a run reads; `stopped`, whose `mode` and `directory` say where
and why it ended; `unchecked`, true when `ownership` was asked for on an
interpreter without user ids; and `notices`, `(level, message)` pairs for a
console. `uid` and `groups` default to the invoking user's. `untrusted(status,
uid, groups)` is the ownership test alone, returning the reason or None.

## The console

    console = common.Console(prog, level=common.NORMAL, color="auto")
    console.error(message)    # always
    console.warn(message)     # terse and above
    console.info(message)     # normal and above
    console.detail(message)   # verbose and above, indented
    console.debug(message)    # debug only

Everything here goes to stderr. Results go to stdout, at every level, and
that separation is the reason `-q --json` still writes the whole report.

Levels are `QUIET, TERSE, NORMAL, VERBOSE, DEBUG`, which are 0 through 4, and
`LEVEL_NAMES` maps them back to words. Color follows `--color`, and `auto`
means a TTY with `NO_COLOR` unset.

## Ceilings

    value = common.ceiling(options, "max_pages", 10000)

Reads a numeric limit off the namespace, falling back to the documented
default. Zero means no limit. A non-number or a negative raises `SourceError`
with `EXIT_USAGE`, naming the option in its command-line spelling.
