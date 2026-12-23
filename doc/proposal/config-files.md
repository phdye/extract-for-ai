# Configuration files for every tool

Author: Philip Dye
Date: 2026-09-17
Status: accepted 2026-09-17

Every tool in the family reads its settings from the command line and from
`<NAME>_EXTRACT_*` variables, and from nothing else. `doc/design/Command-Line.md`
says none will ever read a file. This proposal reverses that: each tool gains
the layered configuration files that the family's option standard makes the
default for any tool with settings, and the claim that a file breaks
reproducibility is answered by recording which files a run read.

## Context

The sentence being reversed is short. "A tool whose behavior depends on a file
the caller did not name is a tool whose output cannot be reproduced from its
command line." It was written with the command-line design on 2026-09-09 and
carries no measurement, and no decision record. The environment variables it
accepts already make a run depend on something its command line does not
show, so the argument was never applied consistently.

The cost of its absence became concrete with `screencast-extract`. On a host
where its programs are installed outside PATH and its weights sit in a
directory of their own, say `D:\apps\speech` and `D:\models\speech`, every run
needs several options typed out, or four variables exported from a shell profile, which is a
configuration file under another name and without any of a file's
properties: no layering, no per-project override, nothing a run can report.

## Goals

- Every tool reads configuration files, layered from system to user to
  project, with the precedence command line, environment, file, default.
- One implementation, in `common.py`, so seven tools cannot disagree.
- `--config FILE` and `<NAME>_EXTRACT_CONFIG` replace the whole stack;
  `--config-stop MODE` and `<NAME>_EXTRACT_CONFIG_STOP` bound the ancestor
  walk, and neither can be set from a file.
- A run can say which files it read: named at `--verbose`, listed in the
  `--json` report, and the replacing forms named at normal volume.

## Non-goals

- A family-wide file read by all seven tools. Each tool reads files named for
  itself, as each reads variables prefixed for itself. A shared layer would
  need a rule for a key one tool knows and another does not, and nothing
  asks for it yet.
- Recording the files in the tree. The manifest is a versioned contract
  (decision 0002). The run report already carries what a caller needs to
  reproduce a run, and it is where the list goes.
- An ACL-based ownership check on Windows. The walk says, instead, that the
  check is not in force there.
- Ecosystem group markers (`Cargo.toml` workspaces and the like). The group
  mode recognizes the tool's own sentinel only.

## The design

### Where files are looked for

Least specific first. A later file overrides only the keys it sets.

    system   /etc/<tool>.conf
             <dir>/<tool>/config.toml, then <dir>/<tool>/conf.d/*.toml,
               for each <dir> in $XDG_CONFIG_DIRS (default /etc/xdg),
               walked last entry first so the first entry wins
    user     ~/.<tool>.toml
             $XDG_CONFIG_HOME/<tool>/config.toml, then conf.d/*.toml
               (default ~/.config/<tool>/)
    project  .<tool>.toml in each directory from the walk's stopping point
             down to the working directory, nearest last

`<tool>` is the command name, `screencast-extract`. `~` is `$HOME` when it is
set. A Windows interpreter started from a Cygwin shell sees `HOME` as the
Cygwin installation's home for the user, for an invented user `alice`
something like `D:\cygwin\home\alice`, while `os.path.expanduser` answers the
Windows profile directory, `%USERPROFILE%`. Two different directories, and the
shell's home is the one the caller means; this was observed directly with
Windows interpreters started from a Cygwin shell. Paths spelled the Cygwin way
(`/etc`, `/usr/local/...`) pass through `native_path`, as option values
already do.

### What a file holds

TOML. Keys are the option names with underscores, as the environment
variables spell them, in lower case. An illustrative file:

    model_path = "models/speech"
    tesseract  = "D:/apps/ocr/tesseract.exe"
    redact_pattern = ["[0-9]{3}-[0-9]{2}-[0-9]{4}"]
    verbose = true

Booleans are TOML booleans. A repeatable option takes an array. A relative
path is resolved against the directory of the file that set it, since the
working directory of a later run says nothing about what the file's author
meant. An unknown key, or a value of the wrong type, is exit 2, naming the
file and the key. `config` and `config_stop` in a file are ignored with a
warning naming the file, at normal volume.

### Precedence

Command line, environment, file, default, for every option. Volume follows the
same order: loudest wins within one source only, so `--quiet` beats
`verbose = true`, and a level the environment sets beats one a file sets.

### Stopping the walk

`--config-stop MODE`, a comma-separated set, default `ownership,home`, with
the tokens and meanings the option standard defines: `ownership`, `mount`,
`project` (`.git` or `.hg`), `group` (a `.<tool>-root` sentinel, falling back
to `project`), `home`, `depth:N`, `root`. `root` combined with anything is
exit 2. The walk follows the resolved path.

On a platform without POSIX ownership, which includes every Windows
interpreter (`st_uid` is 0 and the mode bits carry nothing), `ownership` is
dropped from the effective set. Whenever the project layer then contributes a
file, the run says, at normal volume, that the ownership check is not in force
on this platform and which mode would have bounded it. Saying so on every run
would bury it; saying so never is the silent pass the standard forbids.

Where `ownership` stops the walk and a `.<tool>-root` sentinel is visible
further up, the run says so at normal volume, naming the directory, its owner
and `--config-stop group` as the override.

### Reporting

`--verbose` names each file as it is merged. `--config` and
`<NAME>_EXTRACT_CONFIG` are named at normal volume whenever they take effect.
The `--json` envelope gains a `config` key: the list of files read, in merge
order, or the single replacing file. An existing caller that reads only the
tool's own key is unaffected.

## Decisions, with the tier that settled each

| # | Question | Settlement | Tier |
|---|---|---|---|
| 1 | File format | TOML, read with `tomllib` | 1 and 3. PyYAML is a base-install dependency, which `CONTRIBUTING.md` refuses outright. A hand-written YAML subset under a `.yml` name is undefined on valid YAML. INI survives tier 1 but not tier 3: `configparser` dialects differ on interpolation and inline comments, and it has no arrays for a repeatable option |
| 2 | One file per tool or one for the family | One per tool | 7. It mirrors the variable prefix, and a key one tool does not know has no settled meaning in a shared file |
| 3 | Key spelling | Underscored, as the variables are spelled | 7. The option standard's own example key is `config_stop` |
| 4 | What `~` means | `$HOME`, then `expanduser` | 1, on observation. The alternative reads another directory from the one the caller's shell calls home |
| 5 | Relative paths in a file | Resolved against the file's directory | 1. The working directory of the run that reads the file is unrelated to its author's intent |
| 6 | Unknown key or wrong type | Exit 2, naming file and key | 3 |
| 7 | Windows ownership | Dropped, announced when a project file is read | 1 forbids a silent pass; 7 chooses when to say it |
| 8 | Where the list of files goes | Run report, not the manifest | 5, bounded by decision 0002's cost of a tree-format change |

## Alternatives considered

Keep the ban and document environment variables in a profile. It leaves the
host's case solved by a file that no run can report, which is the
reproducibility argument turned against itself.

First-hit-wins instead of a merge. The option standard reserves it for tools
whose configuration is one file by nature. These tools have a natural system
default (where the converters live) and a natural project override (redaction
patterns for one corpus), which is the case merging exists for.

A `--config` that layers on top of the discovered stack, as git's `-c` does.
The standard rejects it for predictability, and nothing here argues
otherwise.

## Cross-cutting concerns

Compatibility: no existing invocation changes meaning unless a file is
present. No tool writes a file, so there is nothing on disk to migrate. Trees
are unchanged, and `format_version` does not move.

Security: a project file can name a program for a tool to run (`--soffice`,
`--whisper`, `--diarizer`, `--tesseract`, `--ffmpeg`). That is why the walk is
bounded by default, why its bound cannot be set from a file, and why Windows
says aloud that the ownership part is missing.

Failure: a file that does not parse is exit 2 naming it, before any source is
touched. `--config` naming a missing file is exit 2.

## Verification criteria

1. `python3 -m pytest test -q` exits 0, and so does the same run with `EXTRACT_FOR_AI_ENTRY=console` against
   an installed distribution.
2. For one tool, a case each shows: system, user and project layers merging
   with the nearer winning a shared key; environment beating a file; the
   command line beating both; `--config` discarding the stack; a relative path
   resolved against its file; an unknown key and a mistyped value each exiting
   2 with the file named; `config_stop` in a file warned and ignored;
   `--config-stop root,home` exiting 2.
3. A case shows `<NAME>_EXTRACT_CONFIG` named on stderr at normal volume, and
   the `--json` report's `config` list naming the files read.
4. The walk's stop modes are exercised against `common` directly, including
   `depth:N`, `home`, `project`, `group` with and without a sentinel, and
   `ownership` on an interpreter that has `os.getuid`.
5. A Windows-interpreter run with a project file present prints the
   ownership notice at normal volume.
6. Every tool's `--help` describes the files, the precedence, `--config`'s
   replacing behavior and `--config-stop`, and the contract test holds the
   usage text and the parser in step.
7. `screencast-extract` on a recording finds all five programs and the
   weights from a configuration file alone, with no option and no variable
   set, on a host where none of them is on PATH.
