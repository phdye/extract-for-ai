# Exit codes

Read when: a run exited non-zero and you have to decide what to do about it.

## The codes

    0   success
    1   general failure
    2   usage error
    3   a converter was needed and missing, or its conversion failed
    4   an input could not be parsed
    5   gaps were recorded, and --strict was passed

Where a run takes many documents, the process returns the worst code any
document produced. Trees written for the documents that succeeded are still
on disk.

## What to do about each

| Code | What happened | The move |
|---|---|---|
| 1 | The tool refused a directory it did not write, a library is missing, the tool itself is defective, or something unclassified failed | Read stderr. `--force`, or install the extra it named |
| 2 | Bad option, bad boolean in the environment, no input given, `--output` is not a directory, or a wrong extension | Fix the command; nothing was written |
| 3 | LibreOffice, an ODBC driver, Tesseract or its language model (`screencast-extract`, and `pdf-extract --ocr`), or one of `screencast-extract`'s other programs or weights files is needed and absent, or a conversion failed or overran | Install it, or point the tool's path option at it |
| 4 | The file is what it claims and the parser could not read it, or it is a password-protected Office file | The document is damaged, or encrypted: a message saying "encrypted" means remove the password in Office, save, and extract the saved copy |
| 5 | The run was clean but the tree does not hold everything | Read the manifest's `gaps`; see `../api/tree/gap.md` |

## The three that get confused

**2 rather than 4** when the extension is not one the tool reads. The
extension is checked before the bytes are, so a file named `.txt` handed to
`pptx-extract` is a usage error, and 4 is reserved for a correctly named file
that is not what it claims. Only `docx-extract`, `pptx-extract` and
`screencast-extract` check the extension; the other four decide from content
or hand the file to a converter, so a wrong extension there surfaces as 3 or
4 instead.

**4, never 0, for an encrypted Office file.** `xlsx-extract`,
`docx-extract` and `pptx-extract` read a file's first bytes before choosing
a reader, and refuse a compound file holding `EncryptedPackage` under any
name. It is not a gap: no part of the document can be read, so there is
nothing for a tree to hold.

**3 rather than 1** when a converter is missing. A caller reading 1 goes
looking for a defect in the document; a caller reading 3 installs
LibreOffice. Only one of those is the right move. A binary named through
`--soffice` that is not there is a missing converter, not a general failure.

**5 only under `--strict`.** A gap is a fact about the document. The rows
are written either way, and the exit code moves only when the caller asked
for the stronger reading.

## Missing library is 1, not 3

A converter is a program on the host; a library is a Python package the
install extra provides. The tool checks its imports before reading anything
and exits 1 with the `pip install` line. That distinction is not obvious
from the codes alone and is worth holding: 3 means install LibreOffice, an
ODBC driver, or a program or weights file `screencast-extract` named; 1 with
an import message means install an extra.

## 1 can mean the tool is broken, not the document

Since 2026-09-12 a tool that declares it records gaps and then hands back a
per-document record with no gap count is refused on every run, not only under
`--strict`. The message names the tool as the defect's owner rather than the
file, and the run exits 1. A dry-run record is exempt.

You will not meet this with the seven as they ship. It exists because
`accdb-extract` was in exactly that state and nothing in its output said so:
`--strict` was accepted, gaps reached the manifest, and the exit code never
moved. A silent wrong answer is worse than a loud refusal, and this is the
trade taken.

## What never sets a non-zero code

A page with no extractable text. An unevaluated formula. A hidden sheet. A
gap row, without `--strict`. All of these are facts recorded in the tree,
and treating them as failures would make the common case of a scanned
document look like a broken run.
