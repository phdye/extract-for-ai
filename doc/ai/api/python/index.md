# The Python package

Read when: you are importing `extract_for_ai` rather than running a console
script.

    pip install "extract-for-ai[all]"
    import extract_for_ai

The package is one version constant, seven extractor modules, one shared
module, and four modules that one or two extractors import. There is no
class hierarchy and no plugin registry; a tool is a module with a `main`,
and the shared half is a set of functions it selects from.

## Route

<!-- route-table:begin -->
| Read when | Page |
|---|---|
| you are deciding whether to depend on something in this package. | [contract.md](contract.md) |
| you want an extraction to happen inside your process. | [entry-point.md](entry-point.md) |
| you are writing extraction code that touches a library which can refuse. | [gap.md](gap.md) |
| you need one of the small shared helpers and want its exact behavior. | [leaf.md](leaf.md) |
| you are producing output that has to conform to the family's format. | [manifest.md](manifest.md) |
| you are adding a format to the family. | [new-tool.md](new-tool.md) |
| you are giving a tool the family's option set, or driving one without its `main`. | [option.md](option.md) |
<!-- route-table:end -->

## The modules

    extract_for_ai.__version__        the version, and the only copy of it
    extract_for_ai.common             the shared half
    extract_for_ai.docx_extract       Word
    extract_for_ai.pptx_extract       PowerPoint
    extract_for_ai.xlsx_extract       spreadsheets
    extract_for_ai.pdf_extract        PDF
    extract_for_ai.msg_extract        Outlook messages
    extract_for_ai.accdb_extract      Access
    extract_for_ai.screencast_extract screen recordings

    extract_for_ai.media              ffmpeg, whisper.cpp, sherpa-onnx calls
    extract_for_ai.reading            Tesseract, coverage and the label pass;
                                      screencast and pdf
    extract_for_ai.drawing            vector drawings, renderings and SVG,
                                      through pypdfium2; pdf only
    extract_for_ai.recording          the recording rules, no programs run

Each extractor module exposes `main(argv=None)` returning an exit code, and
`extract_one(source, options, console)` doing the work for one document.

## Four layers in `common`

Dependencies point downward only, and nothing in a lower layer knows a format
exists.

**Layer 0, leaf facilities.** Blind to format, no opinion about control flow:
`sha256_of`, `slugify`, `native_path`, `to_windows_path`, `write_text`,
`write_json`, `md_escape_cell`, `iso`, `env_flag`, `env_value`,
`run_command`, `ceiling`, and the `Gaps` container. `leaf.md`, `gap.md`.

**Layer 1, the tree and the manifest.** Where a tree comes into being and
what a manifest promises: `prepare_destination`, `marker_text`,
`source_record`, `generator`, `manifest_core`, `soffice_convert`, and the
pieces a picture needs: `description_record`, `write_context`,
`write_evidence`, `descriptions_owed`. `manifest.md`.

**Layer 2, the command line.** `build_parser`, `configure` and the walk
beneath it, `settle`, `resolve_volume`, `Console`, and `run`, which is a convenience composed from the other four
rather than the only way in. `option.md`.

**Layer 3, format opinion.** Everything else, in each tool, shared with
nobody. This is the product, and it is the layer that must not be unified.

## Reuse is à la carte

Shared code is a set of facilities a tool selects from, not a frame it
submits to. `run` exists because five tools fit one shape; every piece it
uses stays public and independently callable, so a sixth that does not fit
composes rather than forcing a new parameter into `run`.

The tripwire, written down because the failure is gradual: when a change to a
shared function adds a parameter whose only job is to preserve one caller's
behavior, the abstraction is one caller behind reality. At three, split the
function rather than widening it again.
