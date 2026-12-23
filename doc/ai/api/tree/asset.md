# Assets

Read when: the tree has an `asset/` directory and you want to know what is in
it and how it is indexed.

## The array

`assets` is optional, and six of seven tools write it. Each element names a
file under `asset/`, the unit it came from, and its kind:

    {"asset": "003-img-01.png", "slide": 3, "kind": "image"}
    {"asset": "003.csv",        "slide": 3, "kind": "data"}

The unit key is the format's own noun: `section` for docx, `slide` for pptx,
`sheet` for xlsx, `page` for pdf, `screen` for a screencast frame. A
screencast CSV names no one unit; its `unit` key reads `all segments` or
`all screens`. Take the path from `asset`, relative to `asset/`; treat the
filename itself as opaque.

## The four kinds

| Kind | What it is | Carries a gap row |
|---|---|---|
| `data` | A table or chart series rendered as CSV | no |
| `vector` | A drawing as SVG: its paths, and its labels as `<text>` | no |
| `image` | Media as the document stored it, or a rendering of a page or a drawing | yes, `interpretation`, unless its content was read into a unit |
| `attachment` | An embedded file that is neither | yes, `interpretation` |

A CSV asset carries no gap row because it is the content, transposed: the
cells are in the tree, and a reader can compute with them. An SVG carries
none for the same reason. An image carries one because the bytes reached the
tree and their meaning did not. The exception is an image OCR read: a
`screencast-extract` frame, or a scan `pdf-extract --ocr` read, whose ink
lies mostly inside confidently read words. Its content is in its unit, and
its asset entry says `read: true`. `read: false` is an image OCR did not
read, or was not run on; `read: null` is one OCR ran on whose ink was too
faint to measure -- its lines may be in the unit, and its row says how many
were read and that the rest is unknown.

## Which tools write which

    docx    data, image, attachment
    pptx    data, image
    xlsx    data, image
    pdf     image, vector
    accdb   data
    screencast  image, data
    msg     no assets array at all

`pdf-extract` writes three roles of image, named by `role`: `embedded`
(`NNN-img-KK.*`), `page` (`NNN-page.png`, a rendering of a page that draws)
and `figure` (`NNN-fig-KK.png`, one drawing cropped from it, beside
`NNN-fig-KK.svg`). A rendering carries `render_dpi` and `box`, the region in
PDF points with the origin at the bottom left.

## Pictures a later pass should describe

Two tools, `pdf-extract` and `screencast-extract`, prepare every image they
write for a describer that runs after them. Nothing in the package calls a
model; these are what that later pass reads and writes.

`descriptions` maps each image's `sha256` to a record:

    asset              the file it describes
    state              never_attempted, failed or written
    context            {path, sha256} of its bundle, or null
    text, summary      what the describer wrote
    kind               diagram, chart, table, screenshot, photo or other
    transcribed_text   text the describer read off the picture
    entities, relationships, data
                       what a diagram names and connects; a chart's rows
    writer, model, written
                       what wrote the record, and when

A run writes `state: never_attempted` and every other field null except
`asset` and `context`. `descriptions_owed` lists the digests still owed,
unmeasured first, then lowest coverage.

`context/<asset stem>.json` is the bundle, what the describer should be
shown alongside the picture:

    asset, sha256, unit    which picture, and the unit it belongs to
    box, render_dpi        where it sits (pdf)
    labels                 the file's own text inside the drawing (pdf) or
                           the label pass's words (screencast)
    caption                a "Figure N" line within an inch (pdf)
    before, after          text around it
    ocr, coverage          lines already read, and how much ink they cover
    spoken                 speech while the screen was up (screencast)
    time_s, application, title, status   (screencast)

The record's `context.sha256` is the digest of the bundle as written, so a
description can be traced to what its writer was shown.

`msg-extract` keeps attachments in their own array, with the declared name
beside the name on disk, because an attachment is a part of the message
rather than something extracted from one. They live under `attachment/`, not
`asset/`.

## Every asset is linked from the text

You do not need this array to reach the files. Each one is linked from the
markdown for the unit it came from, by a path that resolves from the file
carrying the link: `asset/003-img-01.png` from the body at the tree's root,
`../asset/003-img-01.png` from `page/003.md` or `slide/003.md` one directory
down. Read the body and you arrive at every file the run wrote.

The array is still how you enumerate them, filter by kind, or find the unit
an asset belongs to without parsing markdown.

## Getting the whole picture of unread content

The `assets` array tells you what is on disk. The `gaps` array tells you what
is unread, including things that are not on disk at all. For "what could a
later pass still work on", read the gaps and filter on
`access == "interpretation"`; every one of those names an asset by the name
in this array.

## Images need a decoder

`xlsx-extract` and `pdf-extract` both need Pillow, which their extras pin.
Without it the library drops every image, and in `pdf-extract` that once
happened silently at every verbosity. Now it is a gap row per image.
`pdf-extract` also needs pypdfium2, which renders pages and finds drawings.
