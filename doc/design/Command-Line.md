# The command line

The interface every extractor presents, and the rules that make seven tools
one family.

A user who has learned one of these tools has learned all seven. That is the
whole point of the contract below, and it is worth more than any individual
option in it. `doc/design/Tree-Format.md` describes what a run leaves behind;
this describes how a run is asked for.

## The shape of an invocation

    <name>-extract [options] <document>...

The tool is named for the extension it reads. So are the console script, the
install extra and the Python module: one token apiece, so a user holding a
file with `.pptx` in its name can guess every one of them without reading
anything.

One tool is named for what it reads rather than for an extension:
`screencast-extract`, whose extra is `screencast` and whose module is
`screencast_extract`. A recording arrives as `.mp4`, `.mkv`, `.webm` and more,
and naming the tool for one of them would mislead about the rest.

Every other tool has followed the extension rule since 2026-09-10. The PowerPoint extractor
was called `deck-extract`, from before the rule was written down, and was
renamed to match the others.

One trace of the old name survives on purpose. A tree written before the
rename carries a `.deck-extract` marker, and the tool refuses to replace a
directory it does not recognise, so a user who changed nothing would find
every existing tree demanding `--force`. `pptx-extract` therefore accepts
that marker as its own, and writes only `.pptx-extract` in its place. The
acceptance is removed in the release after the first published one, and the
constant that carries it is the only place in the shipped code where the old
name appears.

Everything typed at a shell uses dashes. Underscores appear only where a dash
is impossible, which is Python identifiers and the environment variables
below.

Many documents per run, each becoming its own tree. One unreadable document
does not take the batch down; the run continues and reports the worst exit
code it saw.

## The option set

Common to all seven:

    -o, --output DIR      parent directory for the trees
        --timestamp WHEN  what generator.generated says
        --if-changed      leave a current tree alone
        --config FILE     read this configuration file and no other
        --config-stop MODE
                          where the search for project files stops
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

Every flag among those has a `--no-` counterpart, including all four volume
levels. The four that name a value, `--output`, `--timestamp`, `--config` and
`--config-stop`, have none: for the first three the absence of a value is the
default, and `--timestamp ""` spells the clock outright; the stop set's own
vocabulary already spells every bound, including none. A tool adds options of its own where its format needs them, and those
follow the same rules.

An option may be repeatable. `screencast-extract --redact-pattern` is the
first: every occurrence is kept, in order, and its environment counterpart
takes one value a line, since a value such as a regular expression may
contain any other separator. The command line replaces the environment's
list rather than adding to it, as with every other option. `--exclude`, on
the two commands above the tools, is the second and follows the same rule.

### `--timestamp` and `--if-changed`

Two options that are about the run rather than the format, which is why they
are shared rather than per tool.

`--timestamp WHEN` takes seconds since the epoch or an ISO 8601 date and
time. Below it sits `SOURCE_DATE_EPOCH` -- the variable other build tools
already export, kept below the option because the family's rule is that every
environment setting has an option above it -- and below that the clock. It is
the one thing standing between an extracted tree and byte-for-byte
reproducibility.

`--if-changed` leaves a tree alone when it was written by this tool, at this
version, from a source with this digest, under these settings. `--force`
wins over it. The check runs as soon as the destination is settled, which for
seven of the eight tools is before the document is opened, so a second run
over an unchanged folder is a walk rather than a re-parse that writes
nothing. `msg-extract` is the exception: its tree is named for the message's
subject, so the message has to be open before the destination is known.

A skipped document is reported as `unchanged`, and its gap count is read off
the manifest already there rather than reported as zero, so `--strict` still
fires for a tree whose gaps an earlier run recorded.

### Two commands that are not extractors

`extract-for-ai` takes files and folders and gives each file to the tool that
reads it; `extract-for-ai-map` writes `MAP.md` above the trees. Neither reads
a document.

The dispatcher takes the shared options above, minus the ones that are about
one document, and passes them to every tool it starts -- stated outright
rather than left unset, so that a value settled from the dispatcher's own
configuration files is not overridden by the tool's. It adds `-j, --jobs N`,
`--tool-timeout SECONDS` and `--map` / `--no-map`, which belong to one place
and not to eight. Both commands add `--exclude NAME`, repeatable, which
names a directory neither of them enters, at any depth and by name rather
than by path; it is not passed on, since the tools do not have it. Its own
`--output` names the root of a mirrored tree rather than one parent: a file
at `<path>/sub/x.docx` gets its tree at `DIR/sub/x/`.

Options that belong to one tool are not passed through and need not be: every
tool reads its own layered configuration files and its own environment, which
is what those were built for.

### `--strict` and gaps

`--strict` turns any recorded gap into exit 5. It is listed above as common
to every tool because the manifest's fourth key is common to every tool:
each records what it could not read.

Where a tool does not yet, it does not offer `--strict` either. An option
documented as changing the exit code on a gap, in a tool that cannot record
one, is a claim about what the tree contains, and a reader takes its presence
as evidence the tool looked. Three tools were in that state until 2026-09-11;
all of them record gaps now, so all of them offer the flag.

Recording a gap and not acting on it lands in the same place by a different
road. The shared loop decides on each source's record, not on the tool's
gap list, so a tool that records gaps and leaves the count out of its record
accepts `--strict` and never exits 5. `accdb-extract` shipped that way until
2026-09-12. Since then the loop refuses a record that carries no `gaps`
count from a tool that records them, on every run and not only under
`--strict`: the run says so on stderr and exits 1, naming the tool rather
than the file. A dry run is exempt, since it writes no tree. The refusal is
what makes the omission loud in a seventh tool before any caller relies on
the flag.

What trips it is broader than a failed read. Since 2026-09-12 an image the
tool wrote out and nobody described is a declared gap of its own, so a report
with one photograph in it exits 5 under `--strict`. That is the flag keeping
its promise rather than breaking it: the tool carried a picture it could not
read, and a caller who wants to fail only on errors should not ask for the
stronger reading. `doc/design/Tree-Format.md` has the vocabulary.

### Ceilings

A document decides how much work it asks for, and a document arrives from
whoever sent it. Every tool that can be asked for an unbounded amount of work
carries a ceiling on it, as an option with a documented default:

    xlsx-extract        --max-cells N              [default: 5000000]
    pdf-extract         --max-pages N              [default: 10000]
    pptx-extract        --max-slides N             [default: 5000]
    screencast-extract  --max-duration SECONDS     [default: 14400]

Converting tools carry one more, on time rather than size:

    --convert-timeout SECONDS             [default: 300]

`screencast-extract` carries it too, for each call to ffmpeg or Tesseract.
Its speech models get the same budget plus a multiple of the recording's
length, because a fixed budget that fits a minute of audio cannot fit an
hour.

`accdb-extract --rows N` is the precedent and sets the rules for all of them.
Zero lifts the ceiling. Hitting one is never silent: what was not read is
recorded as a gap naming the ceiling and the option that raises it, so a
reader of the tree can tell a truncated document from a small one.

A ceiling is not a limit on what the family can read. It is the operator's
statement about what one document may cost this host, and the operator is
the only party who knows.

### Two axes, set independently

Volume governs diagnostics on stderr: quiet, terse, the default, verbose,
debug. Format governs the run report on stdout, which `--json` turns from
prose into a document.

Neither silences the other. `-q --json` still writes the whole report,
because the report is a result and volume governs diagnostics only. Results
go to stdout and diagnostics to stderr, at every level.

### Negation refuses one level, and says nothing more

`--no-quiet` says the caller does not want quiet. It does not say what they
do want. With a debug level set in the environment, `--no-quiet` leaves debug
standing rather than dropping to normal.

The four exist because a level set in the environment could not otherwise be
turned off at all: a wrapper that exports one leaves its caller no way out.
A level named and refused in the same command line is refused, because the
negation is the more specific statement and argparse does not report which
came last.

At debug a run says which level it settled on. That is the only evidence a
caller has when working out why an exported level is still in force.

### `--output` is a deliberate exception

It names the parent directory the trees are created in, not a destination to
write. One run takes many documents and each gets its own tree, named for the
document, so an option naming a single destination could not express the
ordinary case.

This diverges from the option standard on purpose. It is recorded here so it
is read as a decision rather than an oversight.

## The environment

Every option has a counterpart prefixed `<NAME>_EXTRACT_`, uppercased, with
dashes as underscores: `PDF_EXTRACT_OUTPUT`, `XLSX_EXTRACT_HIDDEN`.

Precedence is command line, then environment, then the configuration
files below, then the built-in default.

Boolean variables take `1`, `true`, `yes`, `on` and their negatives; anything
else is a usage error naming the variable and the accepted words, because a
typo that silently reads as false is worse than a refusal.

`<NAME>_EXTRACT_CONFIG` and `<NAME>_EXTRACT_CONFIG_STOP` are `--config` and
`--config-stop`. They are the only channels for the second: no file can set
it.

## Configuration files

Every tool reads layered TOML files, named for itself, and merges them least
specific first; a later file overrides only the keys it sets.

    system   /etc/<tool>.conf
             <dir>/<tool>/config.toml, then <dir>/<tool>/conf.d/*.toml,
               for each <dir> in $XDG_CONFIG_DIRS (default /etc/xdg),
               walked last entry first so the first entry wins
    user     ~/.<tool>.toml
             $XDG_CONFIG_HOME/<tool>/config.toml, then conf.d/*.toml
               (default ~/.config/<tool>/)
    project  .<tool>.toml in each directory from the walk's stopping point
             down to the working directory, nearest last

`<tool>` is the command name. `~` is `$HOME` when it is set, and the
interpreter's home otherwise: a Windows interpreter started from a Cygwin
shell is handed the shell's home in `HOME` and answers `expanduser` with the
profile directory. Paths spelled the Cygwin way pass through `native_path`,
as option values do. Fragments under `conf.d/` are read in lexical order.

Keys are the option names with underscores, in lower case, as the
environment variables spell them. A flag, including the four volume levels,
takes a TOML boolean; a repeatable option takes an array of strings; a path
takes a string; every other option takes a string or an integer, which is
read as its decimal spelling. A relative path is resolved against the
directory of the file that set it, since the working directory of a later
run says nothing about what the file's author meant. A file that does not
parse, an unknown key and a value of the wrong type are each exit 2 naming
the file, raised before any document is opened. `config` and `config_stop`
in a file are ignored with a warning naming the file.

Volume follows the same precedence as every other option. Loudest wins
within one source only, so `--quiet` beats `verbose = true`, and a level the
environment sets, or sets false, beats one a file sets.

### `--config` replaces the stack

`--config FILE`, or `<NAME>_EXTRACT_CONFIG`, is the whole configuration. The
stack above is not read, rather than read underneath it as git's `-c` would,
so a key the named file omits falls to the default. The command line's
beats the environment's. Either is named on stderr at normal volume whenever
it takes effect, because a run that ignores every file its user keeps should
say why. A named file that is not there is exit 2.

### `--config-stop` bounds the walk

A comma-separated set, default `ownership,home`; the walk ends at whichever
condition it meets first, on the resolved path.

    ownership  below a directory writable by anyone, writable by a group
               the user is not in, or owned by someone else
    mount      below the level where the filesystem changes
    project    at a directory holding .git or .hg, which is read
    group      at a directory holding .<tool>-root, which is read, walking
               through project roots; project when no sentinel is found
    home       at $HOME, which is read
    depth:N    N levels above the working directory
    root       at the filesystem root; not combinable, exit 2 if combined

An unknown token is exit 2. The set is read from the command line and the
environment only, and is checked even under `--config`. A project file
cannot change the walk that found it, and a user file that switched the
ownership check off would do so from inside the directory the check guards.

The ownership check does not apply under uid 0. A Windows interpreter has no
user ids, so `ownership` is dropped from the set there, and whenever the
project layer then contributes a file the run says, at normal volume, that
the check is not in force and which modes bounded the walk instead. Saying so
on every run would bury it; never saying so is a check that silently passes.

Where `ownership` stops the walk and a `.<tool>-root` sentinel is visible
further up, the run says so at normal volume, naming both directories, why
the lower one was refused, and `--config-stop group` as the override. Every
ownership stop is named at `--verbose`, with `--config-stop root` as the
override.

### What a run says about its files

`--verbose` names each file as it is merged. The `--json` report carries a
`config` key beside the tool's own: the files read, in merge order, empty
when there were none. The manifest does not record them; the tree format is
unchanged. Decision 0006 has the reasoning, and it reverses the rule this
document stated until 2026-09-17, that the tools read no configuration file.

## Exit codes

    0   success
    1   general failure
    2   usage error
    3   a converter was needed and missing
    4   an input could not be parsed
    5   gaps were recorded, under --strict

Three of these are easy to confuse and worth stating apart.

**2 rather than 4** when the extension is not one the tool reads. The
extension is checked before the bytes are, so a file named `.txt` handed to
the PowerPoint extractor is a usage error; 4 is reserved for a correctly
named file that is not what it claims.

**3 rather than 1** when a converter is missing. A caller reading 1 goes
looking for a defect in the document; a caller reading 3 installs
LibreOffice. A model's weights file that is not where `--model-path` says is
the same case: the tool never downloads one, so a missing file is something
to install. Only one of those is the right move, and a binary named through
`--soffice` that is not there is a missing converter rather than a general
failure.

**5 only under `--strict`.** A gap is a fact about the document, not a
failure of the run, so the rows are written and the exit code is unchanged
unless the caller asks otherwise.

Where a run takes many documents, the exit code is the worst any of them
produced.

## What `--help` owes

The help text is the tool's own docstring, and it is what a user meets first.
It names every option the parser accepts, and the parser accepts every option
it names; a test compares the two sets, because an option accepted and not
documented is undiscoverable, and one documented and not accepted is a lie.

`--help` is self-sufficient by design. It does not refer the reader to this
document or to anything else that needs a network or a checkout.

## Not verified

The naming rule above is stated and not checked. Nothing fails when a tool's
console name, extra and module stop agreeing, which is exactly the state the
family is in as this is written.

The `--no-` semantics are asserted for quiet, terse and debug against a level
set in the environment, and for the rule that a refusal is not itself a
level. The interaction of a repeated `-v -v` with an environment-set level is
not covered.

Nothing asserts that stdout carries results and stderr diagnostics, as a
general rule; it is checked only where a specific case needed it.

The claim that one run's worst exit code is what the process returns is
exercised for parse failures, not for every pairing of codes.

The configuration file under `/etc` is not exercised: no variable moves it,
so the suite refuses to run where one exists rather than read it. The
`mount` stop mode and the group-writable branch of the ownership check are
exercised only against the shared module with a stated device and a stated
group, not against a real second filesystem or a foreign group.
