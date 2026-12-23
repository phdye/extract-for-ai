# 0006. Every tool reads layered configuration files, and a run reports which

Date: 2026-09-17
Status: accepted
Proposal: `doc/proposal/config-files.md`

## Context

`doc/design/Command-Line.md` said the tools read no configuration files and
never would: "a tool whose behavior depends on a file the caller did not
name is a tool whose output cannot be reproduced from its command line." The
sentence was written with the command-line design on 2026-09-09, with no
measurement and no record.

It was never applied consistently. Every option already has an environment
counterpart, and a variable exported from a shell profile is a file the
command line does not show, without any of a file's properties.

`screencast-extract` made the cost concrete. On the designated host its
programs and weights live outside PATH, so every run needs four options
typed out or four variables exported.

## Decision

Every tool reads TOML files named for itself, merged least specific first:
`/etc/<tool>.conf`, then `<tool>/config.toml` and its `conf.d/` fragments
under each `$XDG_CONFIG_DIRS` entry, then `~/.<tool>.toml`, then the same
directory under `$XDG_CONFIG_HOME`, then `.<tool>.toml` in each directory an
ancestor walk reaches, nearest last. Precedence is command line,
environment, file, default, for every option including volume.

Keys are the option names with underscores. An unknown key, a mistyped value
or a file that does not parse is exit 2 naming the file.

`--config FILE` and `<NAME>_EXTRACT_CONFIG` replace the whole stack.
`--config-stop MODE` and `<NAME>_EXTRACT_CONFIG_STOP` bound the walk, default
`ownership,home`, and neither can be set from a file. A Windows interpreter
drops `ownership` and says so whenever a project file is read.

A run names each file at `--verbose`, names a replacing file at normal
volume, and lists the files it read under `config` in the `--json` report.
The manifest does not record them.

This reverses the sentence in `doc/design/Command-Line.md`, which now
describes the files instead.

## Why

The option standard the family follows makes layered files the default for
a tool with settings, and each question the change raised was settled on the
decision ladder:

- TOML, read with `tomllib`: tiers 1 and 3. PyYAML would be a base-install
  dependency, which `CONTRIBUTING.md` refuses. INI has dialects that differ
  on interpolation and comments, and no arrays for a repeatable option.
- One file per tool: tier 7. It mirrors the variable prefix, and a key one
  tool does not know has no settled meaning in a shared file.
- `~` is `$HOME`, then `expanduser`: tier 1, on measurement. A Windows
  interpreter started from Cygwin reports a different directory from
  `expanduser` than the shell's home.
- Relative paths resolve against their file: tier 1. The working directory
  of a later run is unrelated to the file author's intent.
- Unknown keys and mistyped values are refused: tier 3.
- Windows ownership is dropped and announced when a project file is read:
  tier 1 forbids a silent pass, and tier 7 chose when to say it.
- The list of files goes in the run report, not the manifest: tier 5,
  bounded by decision 0002's cost of a tree-format change.

The reproducibility argument is answered rather than dismissed: a run that
reports every file it read can be reproduced from its report, which is more
than a run shaped by exported variables ever offered.

## Consequences

A project file can name a program a tool runs. That is why the walk is
bounded by default, why its bound is not settable from a file, and why a
platform that cannot check ownership says so.

The `--json` envelope has two keys where it had one. A caller that read the
single key by position rather than by name has to name the tool's key.

The suite points every tool it starts at an empty home and holds the walk to
the working directory, so an operator's own files cannot change a case.

## Alternatives

Keeping the ban and documenting a profile full of variables: it solves the
host's case with a file no run can report.

First-hit-wins instead of a merge: right for a tool whose configuration is
one file by nature, and these have a natural system default and a natural
per-project override.

A `--config` that layers on top of the stack, as git's `-c` does: the
standard rejects it for predictability, and nothing here argued otherwise.
