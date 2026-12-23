# The API

Read when: you are calling this family from code, or reading what it wrote.

Two interfaces, and they are not the same thing. One is Python you import.
The other is a directory on disk that outlives the process that made it and
is read by callers in any language.

    python/    extract_for_ai: the package, its entry points, the framework
    tree/      the output tree: marker, manifest, gaps, per-format blocks

## Which one you want

If you are writing Python that runs an extraction, or a new extractor,
read `python/`. If you are holding a directory some earlier run produced and
you have to get the content out of it, read `tree/` and ignore `python/`
entirely — nothing in the tree requires Python to read.

## Route

<!-- route-table:begin -->
| Read when | Page |
|---|---|
| you are importing `extract_for_ai` rather than running a console script. | [python/index.md](python/index.md) |
| you are holding a directory an extractor wrote. | [tree/index.md](tree/index.md) |
<!-- route-table:end -->

## The two version numbers

`format_version` belongs to the tree format and is shared by all seven tools.
`generator.version` is the tool's own. They answer different questions in
both directions: two tools at different versions write the same shape, and
one tool can change shape without its version moving. Read the first to know
what fields to expect and the second to know which release recorded a gap.
