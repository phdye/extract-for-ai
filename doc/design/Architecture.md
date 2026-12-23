# Architecture

What this family is, and where the line between a tool and the shared half
falls.

## The claim

Seven programs turn one document into one tree a machine can read, on a host
with no network, and name whatever they could not recover rather than leaving
it silently absent. One of them runs speech models, from weights the operator
put on disk; none fetches anything.

The last clause is the architecture. Everything below is a consequence of
making it true seven times without seven chances to get it wrong.

## Four layers

Dependencies point downward only. Nothing in a lower layer knows a format
exists.

**Layer 0 — leaf facilities.** Pure or nearly so, blind to format, with no
opinion about control flow: `sha256_of`, `slugify`, `native_path`,
`to_windows_path`, `write_text`, `write_json`, `md_escape_cell`, `safe_name`,
`env_flag`, `env_value`, `run_command`, and the `Gaps` container with
`record`, `declare` and `probe`.

A leaf earns its place by three tests: it can be certified on its own, it
would read the same in a repository that had never heard of documents, and
calling it twice with the same arguments does the same thing.

**Layer 1 — the tree and the manifest.** Where a tree comes into being and
what a manifest promises: `prepare_destination`, `marker_text`,
`source_record`, `generator`, `soffice_convert`, and `manifest_core`.

This is the layer that turns the format from a rule into a property. A tool
cannot omit one of the four core keys without going out of its way, because
there is no other way to begin a manifest.

**Layer 2 — the command line.** `build_parser`, `configure` and the
configuration-file walk beneath it, `settle`, `resolve_volume`, `Console`,
and `run`, which is a convenience composed from the other four
rather than the only way in. A tool that does not fit the shared flow
composes the pieces itself.

**Layer 3 — format opinion.** Everything else, in each tool, shared with
nobody: `read_sheet`, `walk_shapes`, `recover_embedding`, `read_pages`. This
is the product, and it is the layer that must not be unified.

## The modules beside the tools

`screencast-extract` is larger than the others and is split along the same
lines, into three modules beside the tool, one of which `pdf-extract` also
uses, and `pdf-extract` has one of its own:

    recording   Layer 3, but pure: every decision the tool makes, taking
                values and returning values, with no pixels, no programs and
                no tree.  Split out so each rule is certified by calling it.
    reading     Layer 0 for any picture of text: crop, invert, enlarge,
                Tesseract, and the measures of how well that went --
                confidence, ink coverage, the label pass with lines erased.
                `pdf-extract --ocr` uses it rather than a copy.
    media       Layer 0 for recordings: ffmpeg, ffprobe, whisper.cpp and the
                sherpa-onnx diarizer, each through `run_command`.

    drawing     Layer 0 for PDF pages as pictures: vector drawings found
                and clustered, pages rendered under a pixel ceiling, a
                drawing written as SVG, through pypdfium2.

`recording` and `drawing` import nothing from the package. `reading` and
`media` import only `common`. `screencast-extract` imports `common`,
`media`, `reading` and `recording`; `pdf-extract` imports `common`,
`drawing` and `reading`. `test_recording.py` holds the
graph: an import outside it fails there, by name.

## The two commands above the tools

`extract-for-ai` and `extract-for-ai-map` sit above layer 3 rather than in
it. Neither reads a document and neither imports a tool for its work.

    dispatch    the walk, the extension table, the mirrored layout, the
                batches and the run report.  Its only interface to a tool is
                the command line every other caller has: it starts the tool
                as a process and reads the report back through --json.
    mapper      MAP.md above the trees, counted from the files rather than
                read out of the manifests.

Both need the standard library and nothing else, which is why neither has an
extra and neither wrapper builds a virtualenv.

The dispatcher runs the tools as processes because in a checkout it cannot do
anything else: each tool has a virtualenv of its own built from its own pins,
so nothing can import two of them into one interpreter. Decision record 0008
carries the argument, and relieves 0003 of the case that would have forced
the shared half into a package.

It imports the tool modules for one thing only -- their `NATIVE` and `LEGACY`
declarations, which is where its extension table comes from. Every module is
importable with the standard library alone; each one's third-party import
sits inside the function that needs it. So a ninth tool joins the table by
existing, and the dispatcher carries no list of formats that could drift from
the tools'.

## Why the core is small

The field has run this experiment. Apache Tika normalises metadata across a
thousand file types and its own roadmap calls the result of insufficient
separation "somewhat suboptimal"; the remedy is two-tier, with common
properties in a standard vocabulary and format-specific properties kept in
their own namespaces. Unstructured.io ships a small common core and leaves
`sent_from`, `page_name` and `header_footer_type` unnormalised on purpose.

So: four mandatory keys, one optional block that six of seven write, and one
block per format that nothing tries to reconcile. A large mandatory core is a
core that tools cheat on.

## Why `gaps` is in the core and `assets` is not

A message has no slides and a workbook of numbers has no pictures, so
requiring `assets` would make a tool write an array it has no meaning for.

Every format hides something. A tool that cannot say what it lost is not a
tool with a feature switched off — it is not doing the thing this family
exists to do, and half a family that records gaps is worth much less than
none, because a consumer cannot tell which half it is holding.

The survey behind that decision is in
`doc/proposal/common-core-and-layers.md`, with its sources: none of the
comparable tools records what it could not read. Docling reports a quality
grade per page and its own documentation says the score does not identify
which content failed.

## Reuse is à la carte

Shared code is a set of facilities a tool selects from, not a frame it
submits to. `run` exists because five tools fit one shape; every piece it
uses stays public and independently callable, so a sixth that does not fit
composes rather than forcing a new parameter into it.

The tripwire, written down because the failure is gradual: when a change to a
shared function adds a parameter whose only job is to preserve one caller's
behaviour, the abstraction is one caller behind reality. Record it in the
commit body. At three, split the function rather than widening it again.

## What runs where

Each tool is a console script over a module in `src/extract_for_ai/`. The
wrappers in `bin/` are for development: they build a per-tool virtualenv and
run the package from the checkout.

The suite never imports a tool. It drives each one as a subprocess, so what
is certified is the exit code and the tree on disk — the interface a caller
actually has. `test/entry.py` decides whether that subprocess is the
development wrapper or the installed console script, and both must pass.

## Not verified

The layer rule is prose for the six older tools. Nothing rejects an import
that points upward among them, and nothing draws their graph; a tool
importing another tool would be caught in review and by nothing else. The
screencast modules are the exception, above.

The claim that Layer 0 is free of format opinion is a reading of the code
rather than a check.
