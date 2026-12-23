# docx-extract

## What this format hides

A `.docx` is a zip of XML parts, and the body is a flat run of paragraphs.
The structure a reader perceives — chapters, sections, a hierarchy — is
carried by style names, which the author may have renamed, and by a numbering
definition in another part entirely.

Three things live outside the body and are lost by anything that reads
`document.xml` alone: footnotes, endnotes and comments, each in its own part;
headers and footers, each in a part per section; and embedded objects, which
are OLE compound files carrying another application's document whole.

The embedded objects are the deep end. Older Office wraps the original file
in a generic packager stream that carries its filename; newer Office embeds
an OOXML file directly; and a "linked" object carries no bytes at all,
pointing instead at a path on a machine nobody else has.

## What the library refuses, and which refusals become gaps

`python-docx` gives the XML rather than the semantics, so most of this tool
is reading XML the library hands over. The refusals worth recording are not
exceptions but absences:

- a linked image: the document points at a file that never travelled with it
- an embedded object that is a link rather than a copy
- an attachment whose payload could not be recovered — a packager stream that
  will not parse, or a compound file with no payload stream, which means the
  object is a live link or an application-private format

Each is recorded twice at one call: as a sentence in the section's own file,
where a sentence reads better, and as a row in the manifest, where structure
is what a reader of another tool's tree knows to look for.

Beside them sits the family's common declaration: every image and every
embedded object the tool writes out carries an `interpretation` row, because
the bytes reach the tree and their content does not. Word's own generated alt
text is deliberately not read as a description, so a picture is uninterpreted
whatever the author left behind. A table rendered to CSV carries no row; the
cells are in the tree.

`heading_level_of` falls back to the style id when `word/styles.xml` is
absent, which real Word documents always ship and generated ones do not.

## The tree, and this format's block

    document.md          the whole document
    section/NNN.md       one section, split at every Heading 1
    section/NNN.json     the same as data, with this section's notes
    asset/*              tables as CSV, images, embedded files
    manifest.json

Whatever precedes the first Heading 1 becomes section 000, so a title block
or a revision history is not silently dropped.

`document` carries `section_count`, the footnote, endnote and comment counts,
and whether a generated table of contents was discarded.

## Where it departs from the common contract

`--keep-toc` is this tool's own, defaulting off. A generated contents listing
is a rendering of the document's own headings, and keeping it means the tree
holds every heading twice — once as structure and once as a list that was
stale the moment it was generated.

Legacy `.doc` is converted by LibreOffice first, which brings `--soffice` and
`--convert-timeout` with it. What counts as legacy is decided by the first
bytes once the name has passed as a Word one, and a password-protected
document, a compound file holding `EncryptedPackage`, is refused with exit 4
under either name (decision 0014).

## The bar

Tree shape, marker, manifest fields, exit codes, reseed idempotency. A linked
image is a row and a sentence. A discarded contents paragraph rolls back the
assets it registered *and* the rows it recorded — a row that survived the
rollback would claim a loss that did not happen.

## Not verified

The embedded-object recovery is exercised against fixtures this repository
builds, which are the shapes Office has been observed to write rather than
the shapes it may write.

Headers and footers are counted and not compared; nothing asserts that the
text in a header part reaches the tree.
