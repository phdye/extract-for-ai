# Compatibility

Read when: you are writing a consumer that has to keep working.

## You may rely on

- `format_version`, `generator`, `source` and `gaps` in every manifest, with
  the keys `manifest.md` lists.
- The marker existing, naming its tool in its filename, and carrying a
  `body:` line.
- The body file named by `body:` holding the whole document.
- A unit's markdown file being where its manifest entry says it is.

That is the whole contract. It is deliberately small: a large mandatory core
is a core that tools cheat on.

## You may not rely on

- Any block or array outside the four common keys being present. `assets` is
  the common optional one, in six of seven.
- Key order beyond `format_version` coming first.
- The absence of keys. New ones may be added without advancing the version,
  and a reader that fails on an unrecognized key will break.
- The prose wording of the marker's first line, the run report's prose form,
  or any filename under `asset/`.

## When the version moves

`format_version` advances when a reader written against the previous version
would be wrong. It does not advance when a field is added that such a reader
ignores. So a consumer should check it, and should treat an unfamiliar value
as a reason to stop rather than to guess.

It is shared by all seven tools. A change to any one tool's block advances it
for every tool, which means a bumped version does not tell you which block
changed — only that something did.

`generator.version` is the tool's own and moves on its own schedule. Use it
to attribute a gap to a release, not to predict a field.

## Not enforced

The rules above are stated, not checked. Nothing in the suite asserts that a
manifest is readable by a consumer written against an earlier version,
because no such consumer exists in this repository; the rule that absence of
`format_version` is not version zero has no reader to hold it.

What is enforced, since 2026-09-11: the four-key core, by a conformance suite
holding all seven tools against a fixture of each tool's own type. One helper
writes those keys, so a tool has to go out of its way to omit one.

## Two known inconsistencies

`source_record` and `generator` are shared helpers that some tools still
inline, identically. They agree today by inspection rather than by
construction.

`xlsx-extract` writes `workbook.gaps` as an integer beside the top-level
`gaps` array.
