# What is in a tree

Read when: you have just opened one and want to know what each file is for.

## The files

| Path | What it is | Always there |
|---|---|---|
| `.<name>-extract` | Marker: which tool owns this tree, and its body file | yes |
| `manifest.json` | Provenance, counts, the unit index, the gaps | yes, on a run that finished |
| `<body>.md` | The whole document, in reading order | yes |
| `<unit>/NNN.md` | One unit, retrieval sized | where the format has units |
| `<unit>/NNN.json` | The same unit as data | five of seven |
| `asset/*` | Images, renderings, drawings as SVG, tables as CSV, embedded files | where there were any |
| `context/*.json` | What a describer of each image is shown | `pdf-extract`, `screencast-extract` |
| `ocr/*.json` | Every OCR line with its box and confidence | `screencast-extract`; `pdf-extract --ocr` |
| `attachment/*` | `msg-extract` only: what the message carried | where there were any |
| `source.<ext>` | A copy of the parsed artifact | see below |

The marker is written first and is the only file a tree is guaranteed to
have. A manifest can be absent or unparseable when a run failed partway, so a
reader that needs to know whose tree this is asks the marker.

## The body file, per tool

    docx-extract     document.md
    pptx-extract     deck.md
    xlsx-extract     workbook.md
    pdf-extract      document.md
    msg-extract      message.md
    accdb-extract    database.md
    screencast-extract  recording.md

Do not hard-code this table. The marker names the body file, and so does
`generator.body` in the manifest; that is what they are for.

## The unit directory, per tool

    docx-extract     section/       split at every Heading 1
    pptx-extract     slide/         one per slide
    xlsx-extract     sheet/         one per worksheet
    pdf-extract      page/          one per page
    msg-extract      none           a message is not split
    accdb-extract    table/ query/  two of them
    screencast-extract  segment/ screen/ document/
                     speech by speaker, screen states, rebuilt documents

Files are numbered from 001, zero-padded to three digits, in document order.
`docx-extract` starts at 000 for whatever precedes the first Heading 1, so a
title block or revision history is not silently dropped.

The manifest's unit array is the index: each entry carries the unit's number,
its name or title, and the relative path of its markdown and JSON. Read the
path from there rather than constructing it.

## `source.<ext>`

Three tools write a copy of the parsed artifact unconditionally, because it
is not the file you handed them: `docx-extract` writes `source.docx`,
`pptx-extract` writes `source.pptx` and `xlsx-extract` writes `source.xlsx`,
each of which is the converted form when the input was a legacy binary.

`pdf-extract`, `msg-extract` and `accdb-extract` write one only under
`--source`, which defaults off, since for them the parsed artifact is the
original and it is usually still beside the tree. `screencast-extract` never
writes one.

## Names under `asset/`

Numbered by the unit they came from: `003-img-01.png` is the first image of
unit 3. CSV assets follow the same rule. `pdf-extract` writes
`NNN-page.png` for a rendered page and `NNN-fig-KK.png` and `.svg` for its
drawings. `screencast-extract` writes `NNN-frame.png` for screen state NNN,
and `transcript.csv` and `screen.csv` for the whole recording. Treat the names as opaque and take them from the
manifest's `assets` array; see `asset.md`.

Every one of them is also linked from the markdown for its unit, and the
link resolves from the file that carries it -- `asset/...` from the body at
the root, `../asset/...` from a unit file. So a reader who follows the body
reaches every asset without opening the manifest at all.

## `context/` and `ocr/`

Neither is linked from the text; both are indexed from the manifest.
`context/<asset stem>.json` belongs to the image of that name, and its
description record names it. `ocr/screen-NNN.json` and `ocr/page-NNN.json`
belong to that unit, whose manifest entry names the file in `ocr.evidence`.
See `asset.md` and `format/`.
