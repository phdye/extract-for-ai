# Security

These tools read binary documents supplied by whoever sent them. That is the
threat model in one sentence, and everything here follows from it.

## Reporting

Open a private security advisory on the repository, or email the maintainer.
Please do not open a public issue for anything that lets a document do
something to the host that reading it should not.

A report is useful with a file that reproduces it and the command that was
run. If the file cannot be shared, the structure that triggers it usually
can.

## What the tools guarantee

**No shell.** Every subprocess is started from a list of arguments. There is
no string passed to a shell anywhere in the distribution, so there is nothing
for a filename to escape out of.

**One place starts a process.** `common.run_command` is the only
`subprocess.run` in the package, and it cannot be called without a timeout. A
test asserts it stays the only one, because a timeout added at six call sites
is a timeout missing from the seventh.

**A document cannot decide how long a run takes.** Conversions have a budget
(`--convert-timeout`, 300 seconds by default). Exceeding it is exit 3, naming
the budget.

**A document cannot decide how much a run costs.** `--max-cells`,
`--max-pages` and `--max-slides` bound what a small file declaring an
enormous structure can ask for. Each has a documented default, zero lifts it,
and what was not read is recorded as a gap naming the option that raises the
ceiling.

**A document-supplied name never becomes a path.** Attachment and asset names
are sanitised: separators are replaced, leading and trailing dots and spaces
are stripped, and reserved Windows device names are refused. A name that
cannot be made safe is replaced by a generated one and the manifest records
what the document called it.

**Nothing is deleted through a link.** The destination tree is refused if it
is a symbolic link, and a tree the tool did not write is refused without
`--force`.

**XML entity resolution is off** in the OOXML readers. A case asserts it and
fails if a dependency bump changes it.

**LibreOffice runs against a profile of its own**, created inside a temporary
directory and removed with it, so a conversion never touches the invoking
user's profile.

**No network, no model weights.** The default path opens no socket and loads
nothing. There is no telemetry and no update check.

## What they do not guarantee

The parsers are third-party libraries — `pypdf`, `python-docx`,
`python-pptx`, `openpyxl`, `extract-msg`, `pyodbc` — and a memory-safety or
resource bug in one of them is reachable from a document. The extras pin
compatible ranges so a fix can be taken without a release here.

A document can still be slow within its ceilings, and a host with less memory
than the defaults assume can still be pushed. The ceilings are options
because the operator is the only party who knows what one document may cost
their machine.

Extraction is not sanitisation. A tree holds what the document held,
including text that is misleading, and nothing here judges content. In
particular, a tree is untrusted input to whatever reads it next: an agent
that treats extracted text as instructions is making a decision this family
cannot make for it.

## Supported versions

The most recent minor release receives fixes. There is no long-term support
branch.
