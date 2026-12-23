# Decision records

One settlement apiece, extracted from wherever it was argued so it can be
found without reading the argument. Append-only: a reversal is a new record
pointing back at the one it replaces, never an edit to it.

A record stands alone. The proposal that produced it may be long, may be
superseded, and in some projects is not even in version control; the record
has to survive all three.

| # | Decision | Date |
|---|---|---|
| [0001](0001-design-documents-under-doc-design.md) | Design documents live under `doc/design/`, one document per unit | 2026-09-09 |
| [0002](0002-the-tree-format-carries-a-version.md) | Every manifest carries `format_version`, one number for the family | 2026-09-09 |
| [0003](0003-the-shared-half-stays-one-module.md) | The shared half stays a single module through the consolidation | 2026-09-09 |
| [0004](0004-a-description-enters-the-tree-from-outside-the-run.md) | A description enters the tree from outside the run; the package calls no model | 2026-09-09 |
| [0005](0005-a-screencast-runs-its-models-as-programs.md) | A screencast runs its models as programs, from weights on disk; nothing is fetched | 2026-09-15 |
| [0006](0006-every-tool-reads-layered-configuration-files.md) | Every tool reads layered configuration files, and a run reports which | 2026-09-17 |
| [0007](0007-pixels-are-read-and-what-is-not-is-prepared.md) | Pixels are read where they can be, and what cannot be is prepared for description | 2026-09-17 |
| [0008](0008-the-dispatcher-runs-the-tools-as-processes.md) | The dispatcher runs the tools as processes, through their own command lines | 2026-09-17 |
| [0009](0009-the-run-that-writes-the-trees-writes-the-maps.md) | The run that writes the trees writes the maps | 2026-09-17 |
| [0010](0010-a-map-row-says-what-the-document-is.md) | A map row says what the document is, quoted from the body or copied from a sidecar | 2026-09-18 |
| [0011](0011-the-excerpt-reads-past-furniture.md) | The excerpt reads past furniture, and stops at the next heading | 2026-09-18 |
| [0012](0012-a-directory-the-caller-excludes.md) | A directory the caller excludes, on both commands | 2026-09-18 |
| [0013](0013-what-a-document-is-about-is-read-not-matched.md) | What a document is about is read, not matched; the excerpt is a floor and the sidecar the ceiling | 2026-09-18 |
| [0014](0014-the-bytes-choose-the-office-reader.md) | The bytes choose the Office reader, and an encrypted package is refused | 2026-12-23 |
