# 0008. The dispatcher runs the tools as processes, through their own command lines

Date: 2026-09-17
Status: accepted
Proposal: `doc/proposal/one-command.md`
Reopens: [0003](0003-the-shared-half-stays-one-module.md)

## Context

`extract-for-ai` takes files and folders and gives each file to the tool that
reads it. It has two ways to reach a tool: import that tool's per-source
worker and call it, or start the tool as a process and read its `--json`
report back.

Record 0003 said that if a dispatcher were ever built it would have to import
each tool's worker, that this would be the first genuine internal interface
with more than one consumer, and that it would reopen the question of whether
the shared half should become a package. This is that reopening.

## Decision

The dispatcher's only interface to a tool is the command line every other
caller has. It starts the tool as a process, hands it a batch of documents
and the shared options, and reads the run report back through `--json`.

In an installed distribution that is `sys.executable -m
extract_for_ai.<module>`. In a checkout it is the wrapper sitting beside
`bin/extract-for-ai`, whose directory that wrapper exports.

So the question 0003 deferred does not arise, and its layout stands.

## Why

Correctness eliminates the alternative rather than trading against it. In a
checkout each tool builds a virtualenv of its own from its own pinned
requirements, because the pins conflict: nothing can import two of them into
one interpreter. An importing dispatcher would therefore work from an
installed distribution and not from the tree its developer edits, and one
mechanism has to serve both launchers.

Two consequences fall out that would have had to be bought separately. A
document that exhausts memory ends its own process and not the run. And the
tools stay usable alone in the strict sense: the dispatcher does nothing a
person running them one at a time cannot do, because it is a person running
them one at a time.

The cost is process startup, and it is bounded by giving each tool its
documents in batches rather than one to a process:
`doc/design/measurement/dispatch-cost.md` measured twelve documents at 7,033
ms one to a process against 1,928 ms in one, most of the difference being
each process importing its libraries again. A batch that ends without a
result for every document it was given has the rest rerun singly, so the
batch does not give back what the separate processes bought.

## Consequences

`common.py` stays one module on this axis; 0003's deferral is not converted
into a decision by this record, only relieved of the case that would have
forced it.

The dispatcher parses JSON that the tools already emit, so `--json` is now
load-bearing for a second consumer and its envelope shape is part of the
contract rather than a convenience.

The extension table is read off the tools' own `NATIVE` and `LEGACY`
declarations rather than written down in the dispatcher, so a ninth tool
joins by existing.

## Alternatives

**Import each tool's per-source worker.** Faster still, and no JSON to parse.
It cannot work from a checkout, it makes a second consumer of an internal
function, and one document that exhausts memory ends the run for every other.

**Put the walk and the parallelism into each tool's own loop**, as
`doc/proposal/enhancements.md` first had it. Then eight tools carry a process
pool and the dispatcher carries another. A folder of one format is
`extract-for-ai folder/`, which costs the same.

**Leave the dispatcher out and script it per corpus.** That was the state
before this: a written procedure a session follows by hand, one document at a
time, whose cost is paid again on every import and whose second corpus writes
it again.
