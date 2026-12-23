# docx-extract

Read when: you are running docx-extract on a Word document, or want what it
alone does: sections, tracked changes, legacy .doc conversion.

Shared behavior is in `../option.md`; only this tool's own is here.

    docx-extract [options] <document>...

    reads      .docx  .dotx  .doc (converted first)
    writes     <slug>/ with document.md, section/NNN.{md,json}, asset/*
    marker     .docx-extract
    env        DOCX_EXTRACT_
    extra      pip install "extract-for-ai[docx]"
    json key   documents
    config     .docx-extract.toml and the rest in ../config.md

The name must be a Word one; past that, the first bytes choose the reader.
A zip is read directly, even named `.doc`, and an OLE2 compound file is
converted, even named `.docx`. A compound file holding `EncryptedPackage`
is a password-protected document and exits 4 saying "encrypted"; one
holding no `WordDocument` stream exits 4 too.

## Its own options

    --keep-toc              keep the generated table of contents
    --no-keep-toc           drop it  [default]
    --soffice PATH          LibreOffice binary, for .doc
    --convert-timeout SEC   give up on a conversion  [default: 300]

A generated contents listing is a rendering of the document's own headings.
Keeping it means the tree holds every heading twice, once as structure and
once as a list that was stale the moment it was generated. Hence the default.

## What it recovers that plain text extraction drops

Embedded attachments. Word stores one as an OLE compound file whose visible
form on the page is an icon; the payload is pulled out whole and written to
`asset/` under the filename Word recorded. A "linked" object carries no bytes
at all and becomes a gap naming what the document pointed at.

Tables, as CSV in `asset/` as well as rendered inline, so a reader can
compute with the figures rather than parsing a picture of them.

Footnotes, endnotes, comments, headers and footers, each of which lives in
its own part and is invisible to anything reading `document.xml` alone.

## Sectioning

Split at every Heading 1. Whatever precedes the first one becomes section
000, so a title block or a revision history is not silently dropped.

Heading level comes from style names, with a fallback to the style id when
`word/styles.xml` is absent — which real Word documents always ship and
generated ones do not.

## Gaps you will see

A linked image. An embedded object that is a link rather than a copy. An
attachment whose payload would not parse. Every image and every embedded
object it does write, declared `interpretation`: the bytes reached the tree
and their content did not. Word's own generated alt text is deliberately not
read as a description.

A table rendered to CSV carries no row. The cells are in the tree.

## Not done

Tracked insertions are still dropped. Header and footer text is counted, not
compared; nothing asserts it reaches the tree.
