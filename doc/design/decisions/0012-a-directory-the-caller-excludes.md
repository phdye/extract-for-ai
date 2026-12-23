# 0012. A directory the caller excludes, on both commands

Date: 2026-09-18
Status: accepted

## Context

`extract-for-ai-map` walks everything under the root that is not a
dot-directory and not a symbolic link, and gives a map and an index row to
every directory that holds anything. That is the right default, and the
wrong answer for a directory of private working notes.

A caller may keep such a directory inside the tree it maps: uncommitted, and
with a rule that nothing committed may refer to it. Call it the annex. Run
over that tree, the map writes maps inside the annex and names it, with its
subdirectories, in the root's index. The root `MAP.md` is the file a reader
is told to open first, and it is committed; as generated it could not be
committed at all, and the maps inside the annex were litter in the
operator's working area. The dispatcher's walk skips by the same two tests,
so a source tree carrying an annex would be extracted from as well.

The tool is right not to know about git. It is corpus-agnostic by its own
instructions, and reading `.gitignore` would make it a parser of a syntax it
has no other reason to hold. What it lacked was any way to be told.

## Decision

`--exclude NAME`, on `extract-for-ai` and `extract-for-ai-map`, repeatable,
with the environment and configuration counterparts every option in the
family has: `EXTRACT_FOR_AI_EXCLUDE` and `EXTRACT_FOR_AI_MAP_EXCLUDE`, one
name per line, and an `exclude` array in the layered files, such as
`exclude = ["annex"]`.

It matches a directory's name, at any depth, not a path. Nothing inside an
excluded directory is entered, mapped, counted or named in the root's index,
and a map already sitting in one is left exactly as it is. One list serves
the dispatcher's walk and the map's, and the dispatcher hands its list to
the map it runs at the end of a run.

Giving the map a file-settable option obliges it to read the layered
configuration files, which it did not, so it gains those and the `--config`
and `--config-stop` options that go with them. Its key set is its own:
`common.config_keys` takes the shared set as an argument rather than
assuming an extractor's, and the map passes none of them, so a file setting
`output` for a command with no `--output` is exit 2 naming the key.

## Why

Name rather than path, because an annex has one name wherever it sits and a
path form would have to be restated for every root. A path relative to the
root is what a caller would want the day it has to exclude one `doc/` and
keep another; it can be added then without disturbing what the name form
means. That is a choice, not a measurement, and the simpler reading is the
one taken.

One list rather than two, because two lists drift, and a directory the
dispatcher refused to extract from that the map then mapped would be the
worst of both.

Excluded means untouched, including maps already inside. A tool that deleted
files in a directory it was told to stay out of would be worse than the
litter it removed, and what is in the annex is the operator's.

The shared key set became a parameter rather than something the map worked
around. A caller pruning keys it does not have, or hand-writing its own
dict, is a second definition of the family's conventions; passing the set is
one. The extractors are untouched: the default is what they had.

## Consequences

Nothing is excluded unless a caller says so, so every existing invocation
behaves as it did.

The map now reads configuration files, which is a behavior change for
anyone with a `.extract-for-ai-map.toml` already on disk -- there is no such
file in the wild, since the command had no keys until now. A file written
for an extractor and pointed at the map with `--config` is refused by name.

A caller who says `exclude = ["annex"]` in a committed configuration file
names the annex in committed content. That is the exception `.gitignore`
already holds, for the reason `.gitignore` holds it: a file whose whole job
is keeping the annex out has to name it.

## Alternatives

A post-step deleting the maps under the annex. A compensating wrapper over a
walk that is still wrong: tier 1 of the decision ladder.

Running the tool over a pruned copy of the tree. The tool writes in place,
so the copy is the thing that gets the maps: tier 1.

Reading `.gitignore`. The syntax is larger than it looks and correctness
turns on getting it right, for a tool that otherwise knows nothing about
version control: tier 3 "robustness". It also answers a different question,
since not everything uncommitted is uninteresting to a map.

A marker file inside the excluded directory, which both walks would catch
with the dot-name test they already run. It survives tier 1 and falls at
tier 2 "reliability": the marker lives in the annex, the annex is
uncommitted, so every fresh clone starts without it and the first run there
writes the maps this record is about.

The option with its environment and configuration counterparts is what
survived, at tier 7 "a reasonable default".
