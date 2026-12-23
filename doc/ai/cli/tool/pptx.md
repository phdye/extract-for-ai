# pptx-extract

Read when: you are running pptx-extract on a deck, or want what it alone
does: slides, notes, legacy .ppt conversion.

Shared behavior is in `../option.md`.

    pptx-extract [options] <deck>...

    reads      .pptx  .potx  .ppt (converted first)
    writes     <slug>/ with deck.md, slide/NNN.{md,json}, asset/*
    marker     .pptx-extract, and .deck-extract accepted for one release
    env        PPTX_EXTRACT_
    extra      pip install "extract-for-ai[pptx]"
    json key   decks
    config     .pptx-extract.toml and the rest in ../config.md

The name must be a PowerPoint one; past that, the first bytes choose the
reader. A zip is read directly, even named `.ppt`, and an OLE2 compound
file is converted, even named `.pptx`. A compound file holding
`EncryptedPackage` is a password-protected deck and exits 4 saying
"encrypted"; one holding no `PowerPoint Document` stream exits 4 too.

## Its own options

    --max-slides N          stop after N slides  [default: 5000, 0 lifts it]
    --soffice PATH          LibreOffice binary, for .ppt
    --convert-timeout SEC   give up on a conversion  [default: 300]

## The old name

This tool was `deck-extract` until 2026-09-10. A tree written before then
carries a `.deck-extract` marker, and it is accepted as this tool's own for
one release so an existing tree does not suddenly demand `--force`. The tool
writes only `.pptx-extract` in its place, so the old name leaves on the first
run rather than lingering.

## What the format hides

A slide is a bag of shapes at coordinates, and nothing in the file says which
shape is the point. Two structures are easy to lose and are not lost here: a
group is a shape containing shapes, arbitrarily deep, and a walk that does
not recurse drops everything inside it; speaker notes live in a separate part
per slide and are frequently where the author said what the slide means.

## Gaps you will see

A shape whose type the library will not model. A shape whose walk raised, in
which case the slide is marked `"partial": true` in the manifest rather than
reported complete. A chart whose data cannot be typed. A picture that is a
link rather than a copy. An embedded movie, whose bytes this tool does not
extract at all. Every picture it does write, declared `interpretation`.
Slides beyond `--max-slides`.

A grouped shape used to abort a thirty-slide deck, and an untypeable chart
did the same. Both are rows now, and each costs its own shape rather than the
deck.

## Not done

Placeholder inheritance is not resolved: a title that lives only on the
layout is not recovered, and nothing records that as a gap because nothing
looks. Chart data is described rather than extracted; the embedded workbook
is not read.
