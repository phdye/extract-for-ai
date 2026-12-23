# The docx block

Read when: you are parsing a manifest whose `generator.name` is
`docx-extract`.

Body file `document.md`. Units under `section/`, numbered from 000.

## `document`

    section_count             how many sections the tree holds
    contents_entries_dropped  entries of a generated table of contents that
                              were discarded, 0 when --keep-toc
    footnotes                 count
    endnotes                  count
    comments                  count
    headers_and_footers       count
    core_properties           author, title, dates; emptied under --redact

## `sections`

    number     000 upward; 000 is whatever preceded the first Heading 1
    title      the heading text, or empty for section 000
    blocks     how many paragraph and table blocks
    tables     how many of those blocks are tables
    markdown   "section/NNN.md"
    json       "section/NNN.json"
    assets     the asset names belonging to this section

## Also at the top level

`assets`, with kinds `data`, `image` and `attachment`. `external_links`, one
entry per hyperlink carrying its section number and its URL.

## No `libraries`

This tool does not name its imports in `generator`, so a gap here cannot be
attributed to a pinned `python-docx` from the manifest alone. Four of the
seven do record it.

## What `section/NNN.json` adds

Blocks with their style names, list levels, inline marks, links and asset
references, plus this section's footnotes, endnotes and comments. The
markdown flattens all of it.
