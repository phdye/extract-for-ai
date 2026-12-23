# The pptx block

Read when: you are parsing a manifest whose `generator.name` is
`pptx-extract`.

Body file `deck.md`. Units under `slide/`, numbered from 001.
`generator.libraries` names `python-pptx`.

## `deck`

    slide_count       how many slides the tree holds
    slide_width_in    slide width in inches
    slide_height_in   slide height in inches
    core_properties   author, title, dates; emptied under --redact

Geometry is worth a glance before reading: a 13.3 by 7.5 deck and a 10 by
7.5 deck were built for different rooms, and a deck exported from something
else often gives itself away here.

## `slides`

    number     001 upward
    title      the slide title, where one was found
    layout     the layout name
    has_notes  whether the slide carried speaker notes
    markdown   "slide/NNN.md"
    json       "slide/NNN.json"
    assets     the asset names belonging to this slide
    partial    present and true only when the shape walk raised

`partial` is the one to check. A slide carrying it is missing shapes, and the
matching gap row says which access failed.

## Also at the top level

`assets`, with kinds `data` and `image`. Chart series are written as CSV;
the embedded workbook behind a chart is not read.

## What `slide/NNN.json` adds

Shapes with their geometry, hyperlinks and z-order, and the notes text. Group
members are walked recursively and reach both the JSON and the body.
