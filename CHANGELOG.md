# Changelog

Notable changes, newest first. The format is [Keep a Changelog][kac] and the
versions follow [semantic versioning][semver]. The public interface is the
command line and the tree format first: this distribution publishes nine
console scripts, seven extractors and the two commands above them. Since
2026-09-12 it also documents a Python one, in `doc/ai/api/python/`, which
keeps its meaning within a major version.

[kac]: https://keepachangelog.com/en/1.1.0/
[semver]: https://semver.org/spec/v2.0.0.html

## [1.5.1] — unreleased

### Fixed

- A password-protected `.xlsx`, `.docx` or `.pptx`, which Office writes as
  an OLE2 compound file holding an `EncryptedPackage` stream, is refused
  with exit 4 and a message saying "encrypted" and how to remove the
  password. Under a legacy name (`.xls`, `.doc`, `.ppt`) it used to go to
  LibreOffice and come back as a tree of ciphertext with exit 0 and no
  gaps. A compound file holding none of the legacy format's content streams
  is refused the same way. Decision 0014.
- `xlsx-extract`, `docx-extract` and `pptx-extract` choose their reader from
  the file's first bytes: a zip is read directly under a legacy name, and a
  compound file is converted under an OOXML name instead of failing as "not
  a zip file". `source.converted` follows the reader chosen.
- `extract-for-ai-map` reads past a paragraph that ends in a colon -- `The
  purpose of this document is:` -- to the paragraph below it, instead of
  publishing the lead-in as the description. A colon with the rest of its
  sentence after it is left alone.
- `extract-for-ai-map` reads a body's lines as a newline delimits them,
  for the title, the excerpt and the sidecar alike. `str.splitlines()` also
  broke at a vertical tab, so the tail of a slide heading written with
  PowerPoint's soft line break was published as the row's description. A
  map cell turns any such character into a space.
- `pptx-extract` turns PowerPoint's soft line break, which arrived as a
  vertical tab, into a space in a slide title and a chart title, and into a
  line break in a table cell, so no body or slide file carries the
  character.
- `pptx-extract` carries a `.pptx` or `.potx` deck as `source.pptx` byte
  for byte. It used to re-zip the copy, so its SHA-256 never matched
  `source.sha256` in the manifest, and its bytes depended on the zlib of
  whichever interpreter ran the tool. `--redact` no longer clears names from
  that copy, as the help always said: it governs the manifest. A `.ppt`
  converted by LibreOffice is still rewritten deterministically, since it
  was never the input's bytes.

### Changed

- The excerpt is documented as a floor by construction. It cannot tell a
  sentence about a document from a sentence in it, and the furniture list
  grows only for shapes that are furniture by inspection, never to chase
  what a document is about. A row that quotes content is a tree waiting for
  its sidecar. Decision 0013.

## [1.5.0] — 2026-09-18

### Added

- `--exclude NAME` on `extract-for-ai` and `extract-for-ai-map`, repeatable,
  with `EXTRACT_FOR_AI_EXCLUDE` and `EXTRACT_FOR_AI_MAP_EXCLUDE` taking one
  name per line and an `exclude` array in the configuration files. It names
  a directory neither command enters, by name at any depth: nothing inside
  is extracted, mapped, counted or named in the root's index, and a map
  already in there is left where it is. A repository's working annex is the
  case it was added for, where a generated root map named the annex and
  could not be committed.
- `extract-for-ai-map` reads the layered configuration files the rest of the
  family reads, and gains `--config` and `--config-stop` with them. A file
  setting a key this command does not have -- `output`, say -- is exit 2
  naming the key rather than a setting silently ignored.

## [1.4.0] — 2026-09-18

### Changed

- `extract-for-ai-map` reads past a property table, a mail header or a
  figure to the prose under it, and stops at the next heading rather than
  crossing it. 1.3.0 stopped at the first such line, which left the
  description empty for most of a private document corpus whose largest
  family writes a property table under every first section heading; the
  new rule more than doubles the rows described there. A body with one
  heading is now
  read under that heading, and the `Source:` preamble is skipped as a
  paragraph rather than as a single line.

## [1.3.0] — 2026-09-18

### Added

- `extract-for-ai`, one command from a folder of mixed documents to one tree
  per document at the mirrored path. Each file goes to the tool that reads
  it, by an extension table read off the tools' own `NATIVE` and `LEGACY`
  declarations; a file no tool claims is reported as `no extractor` and
  counts under `--strict`; two files that would land on one tree are both
  refused by name and the rest of the run proceeds. Documents reach a tool
  in batches, and a batch that loses a process has the rest rerun one to a
  process. `--jobs N` runs tools in parallel; the report keeps input order.
  Decision 0008.
- `extract-for-ai-map`, which writes `MAP.md` above the trees: a root index
  of directories, and per directory a table of trees (slug, title,
  description, body, characters, units, largest unit, gaps) and one of the
  other files. The dispatcher runs it at the end of every run; `--no-map`
  turns it off and `--check` holds a committed map to its trees. Counted
  from the files, not from the manifests, so it is right for a tree of any
  release. Decision 0009.
- A description in every tree row: one line saying what the document is,
  quoted from the body or copied from `DIR/<slug>.describe.md` beside the
  tree, whose first line says who wrote it. Nothing is composed. A title
  alone was not enough -- in most trees measured it is the source filename.
  A sidecar with no provenance line is refused, exit 1. Decision 0010.
- `--timestamp WHEN` on every tool, and on the dispatcher: seconds since the
  epoch or ISO 8601, above `SOURCE_DATE_EPOCH`, above the clock. Two runs
  with the same pinned value write identical trees, manifest included.
- `--if-changed` on every tool, and on the dispatcher: a tree written by
  this version of this tool, from a source with this digest, under these
  settings, is left alone. `--force` wins. The check happens before the
  document is opened for seven of the eight tools, so a second run over an
  unchanged folder is a walk.
- `generator.settings` in every manifest: the settled value of every option
  that changes what the tree holds, where it differs from the default. A
  path or a redaction pattern is recorded as its digest.
- `characters` on every unit entry in every manifest, the length of the file
  it names as written, and their sum in the format block.
- `xlsx-extract --sample-over N` (default 50, 0 never) renders a sheet with
  more data rows than N as its header, five rows, a line saying how many rows
  there are and where, and a `## Columns` profile of every column; each
  `sheets` entry gains `rendered_rows` and a sampled sheet's JSON gains
  `profile`. `workbook.md`, `sheet/NNN.json` and the CSV still hold every
  row, so nothing is a gap and `format_version` stays 1.
  `doc/proposal/large-sheets.md`.

- `pdf-extract` renders every page that draws vector content and writes each
  drawing as `asset/NNN-fig-KK.png` and as `asset/NNN-fig-KK.svg`, its labels
  as SVG text. `--no-render` turns it off, recorded as a gap;
  `--render-dpi N` sets the resolution. A page past a 60-million-pixel
  ceiling is a `rendering` gap. New dependency: pypdfium2. Decision 0007.
- `pdf-extract --ocr` reads pages with no text layer through Tesseract,
  marking the text as OCR; `--tesseract`, `--tessdata`, `--ocr-language` and
  `--ocr-floor` go with it. Off by default.
- `screencast-extract --tessdata`, `--ocr-language` and `--ocr-floor`.
- Both tools write `ocr/<unit>-NNN.json`, every OCR line with its box and
  confidence, and an `ocr` block per unit naming the engine, the traineddata
  digest, the language, the confidence and the ink coverage. A unit whose
  words average below `--ocr-floor` is a `recognition` gap.
- Both tools write a context bundle under `context/` for every image and a
  description record for it, whose schema now has fields for what a
  describer writes (`kind`, `summary`, `transcribed_text`, `entities`,
  `relationships`, `data`, `model`) and names its bundle by digest.
  `descriptions_owed` lists the records not yet written, least-read first.
- `doc/ai/` passes `ai-docs-check`: every page opens with `Read when:`,
  route tables are generated, and the suite runs the checker and holds every
  accepted option to the pages.
- `screencast-extract --vocabulary` reaches Tesseract as its user words, and
  each screen's `ocr` block records the list's count and digest. Measured to
  move the error on identifier lines by a point and a half with every LSTM
  set; a pattern file moved nothing, so there is no option for one
  (`doc/design/measurement/ocr-vocabulary.md`).
- `doc/design/measurement/` is the project's spike location, named in
  `AGENTS.md`; `test/spike-regen.tsv` registers every measurement and
  `test/test_measurements.py` holds each to its page, script and transcript,
  rerunning them under `EXTRACT_MEASURE_RERUN=1`.
- `doc/ai/cli/tool/screencast.md` says how to capture for the reader.
- Two PDF fixtures, `degraded.pdf` and `drawn-scan.pdf`, and the cases
  criteria 4 and 9 of the proposal asked for; a measurement,
  `doc/design/measurement/tree-compat.md`, that a tree 1.2.0 wrote is the
  tree 1.3.0 writes apart from what it adds.
- An embedded image `--ocr` ran on whose ink was too faint to measure
  carries `read: null` and a row saying how many lines were read from it.

### Fixed

- A manifest no longer reports a modification time the document never
  carried. python-docx, python-pptx and openpyxl each synthesize a
  core-properties part, stamped with the clock, for a package that has none;
  the tools asked the library and recorded what it invented. They ask the
  package now, and a document with no core properties gets an empty block.
  Found by comparing two pinned runs, which differed by a second.

### Changed

- The label pass reads a region once with its long straight lines erased,
  in place of twelve overlapping tiles: measured on a slide and a scanned
  page, where the tiles found one label in five and the erased read found
  every one (`doc/design/measurement/label-pass.md`). The tree's `labels`
  keep their meaning and place.
- A screen, or a page `--ocr` read, counts as read only when at least half
  of its ink lies inside words read with confidence. A screen that is a
  diagram under a heading was counted as read and carried no gap row; it now
  keeps its frame, carries an `interpretation` row, and is read again with
  its long straight lines erased, whose words are kept as the screen's
  `labels`.
- Redaction in `screencast-extract` covers the OCR evidence and the labels,
  and a match that crosses lines leaves the line count unchanged.

## [1.2.0] — unreleased

### Added

- Layered configuration files for every tool: `/etc/<tool>.conf`, the XDG
  system and user directories with `conf.d/` fragments, `~/.<tool>.toml`, and
  `.<tool>.toml` in each directory an ancestor walk reaches. TOML, keyed by
  the option names; precedence is command line, environment, file, default.
  `--config FILE` and `<NAME>_EXTRACT_CONFIG` replace the stack;
  `--config-stop MODE` and `<NAME>_EXTRACT_CONFIG_STOP` bound the walk,
  default `ownership,home`. A bad file is exit 2 naming it. `-v` names each
  file read, and the `--json` report lists them under a new `config` key.
  Decision 0006.
### Changed

- Decision 0006 reverses the rule that no tool reads a file: each tool
  now reads its configuration files unless `--config` or
  `<NAME>_EXTRACT_CONFIG` names one, and the suite runs every tool with
  an empty home and its walk held to the working directory.

## [1.1.0] — unreleased

### Added

- `screencast-extract`, a seventh tool, for screen recordings. It samples a
  captured desktop once a second, reduces it to the states it showed, reads
  each with Tesseract, transcribes the audio with whisper.cpp and separates
  the voices with sherpa-onnx. Where a window scrolled over a document it
  rebuilds the document and checks it against the count the window showed,
  recording the check whether it passes or fails; a mismatch is a gap row
  with access `reconciliation`. `--redact-pattern` replaces the operator's
  patterns before the tree is written. The models run as programs from
  weights under `--model-path`; nothing is downloaded, and a missing program
  or weights file is exit 3. Install extra `screencast`.
- Two fixed access spellings, `reconciliation` and `redaction`, beside
  `interpretation` and `extraction`.
- `descriptions` in a screencast manifest: a record per kept frame, keyed on
  its digest, in its never-attempted state, as decision 0004 describes.
- Repeatable options in the shared command line, with one value a line in
  the environment.

### Changed

- An image whose text the tool read into a unit carries no
  `interpretation` row. Only `screencast-extract` reads images, and without
  this every recording would exit 5 under `--strict`.

### Fixed

- Every file written under `asset/` is now linked from the markdown for the
  unit it came from, by a path that resolves from the file carrying the
  link. `pdf-extract` and `xlsx-extract` wrote the file and linked nothing,
  and `accdb-extract` did the same with its per-table CSV, so those assets
  were reachable only through the manifest; `pptx-extract` linked them from
  `slide/NNN.md` with a path that resolved one directory too deep. Measured
  on a private set of extracted documents: a PDF carried dozens of images
  and named none of them in its body. `test_conformance` now asserts the rule
  for every tool that writes assets.

## [1.0.0] — unreleased

First public release.

### Added

- Six extractors — `pdf-extract`, `docx-extract`, `pptx-extract`,
  `xlsx-extract`, `msg-extract`, `accdb-extract` — each rendering one
  document into one tree of markdown, data and assets.
- `gaps` in every manifest: what the tool could not read, as rows carrying
  the unit, the object, the access attempted, the exception where there was
  one, and whether the omission was intended. This is the thing the family
  exists for, and it is in the core of the format rather than beside it.
- `--strict`, which turns any recorded gap into exit 5, in every tool. An
  image the tool wrote out and nobody described is such a gap, so a document
  with one photograph in it exits 5 under the flag.
- Two declared gaps every tool records: `interpretation` for content whose
  bytes the tree carries and whose meaning it does not, and `extraction` for
  content the tree does not carry at all. Every image, attachment and
  embedded object is named in one of them, so a later pass has a work list
  rather than a diff between two arrays.
- `format_version`, one number for the whole family, first in every manifest.
- Ceilings on what one document may cost this host: `--max-cells`,
  `--max-pages`, `--max-slides`, and `--convert-timeout` for the three tools
  that call LibreOffice. Zero lifts a ceiling; hitting one is recorded as a
  gap naming the option that raises it.
- Install extras, one per format, so a user who reads one format installs
  one format's dependencies. The base install has none.

### Fixed

- Thirty-four defects found by building the suite before the packaging, the
  larger ones being: two tools that had never extracted an image and said
  nothing about it; a group shape that discarded an entire deck; a legacy
  `.xls` run that left a converted copy of the source in the temp directory;
  `--soffice` reaching a Windows interpreter untranslated in all three
  converting tools; and nine subprocess calls with no timeout, any of which
  could take a run with it.

### Known limits

- `accdb-extract` needs a Microsoft Access ODBC driver matching the
  interpreter's bitness, which exists on Windows only. It also cannot read
  the SQL of a saved query, because the driver will not read the system
  catalogue without a permission granted from inside Access; each query is
  described by its result columns and the manifest records the gap.
- Legacy `.doc`, `.ppt` and `.xls` need LibreOffice on the host. Neither it
  nor the Access driver is a pip dependency.
- `pdf-extract` reports a page that yields no text rather than guessing at
  it. A scanned page is a gap, not a transcription: this family carries no
  model weights and makes no network call.
