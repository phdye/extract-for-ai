# 0014. The bytes choose the Office reader, and an encrypted package is refused

Date: 2026-12-23
Status: accepted

## Context

`xlsx-extract`, `docx-extract` and `pptx-extract` each chose a reader from
the file's extension: the OOXML names went to the zip reader, and `.xls`,
`.doc` and `.ppt` went to LibreOffice first. The extension is a convention,
and the bytes say which container a file actually is.

Office writes a password-protected `.xlsx`, `.docx` or `.pptx` as an OLE2
compound file, the legacy binary's container, holding an `EncryptionInfo`
stream and an `EncryptedPackage` stream, and keeps the OOXML extension.
Under that name the tool failed with "File is not a zip file", exit 4: the
right outcome for the wrong reason, and a message that sent the caller
looking for a different tool rather than a password. Copied to a legacy
name, the same bytes went to LibreOffice, which converted the container
rather than refusing it. The tree held the compound file's own directory
names and its ciphertext as rows of cells, and the run exited 0 with
`gaps: []`. Nothing in the tree, the manifest or the run said the content
was unreadable.

Encrypted packages are not rare in material from a corporate estate. In one
document root surveyed when this was found, about one Office file in eight
was encrypted this way, several times the number of genuine legacy binaries.

## Decision

Each of the three tools reads the file's first eight bytes before anything
else. A zip is read as OOXML, whatever the name. A compound file has its
directory read (names only, a few sectors, no stream) by a reader in the
shared module that needs nothing outside the standard library:

- holding `EncryptedPackage`: refused, exit 4, with a message that says
  "encrypted", that the content cannot be read without the password, and
  that the remedy is to remove the password in Office and extract the saved
  copy;
- holding the stream the legacy format keeps its content in (`Workbook` or
  `Book`, `WordDocument`, `PowerPoint Document`): converted, whatever the
  name;
- holding neither: refused, exit 4, naming the stream it lacked, because
  a converter handed it would make a document out of bytes that are not one.

A compound file whose directory does not parse goes to the converter as
before, and anything that is neither container is left to the extension.
The extension check that `docx-extract` and `pptx-extract` make first is
unchanged: a name that is no Office name at all is still a usage error.

`source.converted` in the manifest follows the reader chosen, not the name.

## Ladder

Refuse or record a gap: tier 1 "correctness" of the decision ladder settles
it. A gap says a part of the document could not be read and the tree holds
the rest. Here no part can be read, so a tree with a gap row would be a
tree of nothing with a footnote, and exit 0 without `--strict` is the very
outcome this fixes. Exit 4 already means "the file is what it claims and
the parser could not read it", and `doc/ai/cli/exit-code.md` already named
encryption under it.

Bytes or extension: tier 1 again. The extension is a claim and the magic
number is the fact; every case where they disagree is one the extension
gets wrong.

## Consequences

An encrypted Office file now stops at the first read, before a tree, a
converter or a temporary directory is made, and the message says what to
do. A workbook saved under a legacy name, or a legacy binary under an OOXML
name, is read by the right reader instead of failing.

Not covered: a legacy binary encrypted in the older scheme, where the
password protects streams inside the `Workbook` or `WordDocument` stream
rather than wrapping the package. That needs the stream read, not just the
directory, and is left to the converter as before.
