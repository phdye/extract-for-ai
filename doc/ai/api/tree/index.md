# The output tree

Read when: you are holding a directory an extractor wrote.

One document in, one directory out, named for the document. The shape is
common to all seven tools; what fills it is not.

    <slug>/
      .<name>-extract     the marker, written first
      manifest.json       provenance, counts, the index, and the gaps
      <body>.md           the whole document, in reading order
      <unit>/NNN.md       one section, slide, sheet, page, table, query,
                          speech segment, screen or rebuilt document
      <unit>/NNN.json     the same as data
      asset/...           what was extracted rather than rendered

## Route

<!-- route-table:begin -->
| Read when | Page |
|---|---|
| the tree has an `asset/` directory and you want to know what is in it and how it is indexed. | [asset.md](asset.md) |
| you are writing a consumer that has to keep working. | [compatibility.md](compatibility.md) |
| you want to know what a tree does not hold, or what to do next about it. | [gap.md](gap.md) |
| you have just opened one and want to know what each file is for. | [layout.md](layout.md) |
| you are parsing a manifest, or writing one. | [manifest.md](manifest.md) |
| you are identifying a tree, or a tool has refused to replace one. | [marker.md](marker.md) |
| you have a tree and a budget, and you want the content without reading anything twice. | [read.md](read.md) |
| you are parsing a manifest and need the keys of the block named for its format, or the unit arrays beside it. | [format/index.md](format/index.md) |
<!-- route-table:end -->

## The one rule that is not obvious

The tree holds the document's text twice: once whole, in the body file, and
once split by unit. A reader that takes both counts every claim twice. The
marker's `body:` line names the whole one, so a reader needs no table of
tools and one it has never heard of still works.

## Derived, always

Every run reseeds the tree from the source. An edit made inside one does not
survive the next run, and nothing in the tree should be treated as a place to
put anything.
