# Agent instructions

Machine-specific facts — which Cygwin root, which interpreter, which shell —
live in uncommitted workstation notes outside this tree. Read them before
running anything here.

For anything about the tools themselves — an option, an exit code, a
manifest key, what a tree holds — start at `doc/ai/index.md`. Its first
section answers most questions outright, and the rest of `doc/ai/` is one
page per question. `doc/design/` is the reasoning behind all of it.

## What this repository is

Seven extractors and the module they share. Six read a document; the
seventh, `screencast-extract`, reads a screen recording, and carries three
modules of its own. Nothing here is specific to any organization, document
set or engagement. A comment that cannot be understood without knowing whose
documents the tool was first pointed at is a defect; state the rule and give
an example that identifies nobody.

## Layout

    bin/    the development wrappers, <name>-extract, and each one's pinned
            requirements
    src/    the package: one module per tool, `common.py` the shared half,
            `recording.py` and `media.py`, which only the screencast tool
            uses, `drawing.py`, which only the PDF tool uses, and
            `reading.py`, which both use
    test/   pytest modules, run against the wrappers as subprocesses;
            test/fixture/ holds the committed recordings and the script
            that made them
    doc/    anything written for a reader with no history here.
            doc/design/ says why; doc/ai/ is layered reference for the CLI
            and the API, written to be read a page at a time

## Measurements

A question that turns on how a program or a host behaves is measured, not
recalled, and the measurement lives in this repository at
`doc/design/measurement/`: one page per question, `<name>.md`, and beside
it `<name>/` holding the script, `measure.sh`, its dated transcript,
`results-<YYYY-MM-DD>.txt`, and whatever pins its inputs. That directory
is this project's spike location. The transcript opens with a provenance
header -- script, date, host, program versions -- and its findings are
`verdict` lines whose words a rerun must reproduce; the numbers beside
them are context and may move. A decision that rests on a measurement
cites the page and names the tier of the decision ladder that
discriminated. Every runnable script is a row in `test/spike-regen.tsv`,
which `test/test_measurements.py` holds to its files, and reruns under
`EXTRACT_MEASURE_RERUN=1` on the designated host. Nothing under
`doc/design/measurement/` but the pages ships.

## The contract every tool keeps

Adding a tool means keeping all of it.

One tree per document, named for the document and reseeded on every run: a
tool never merges into a tree, and refuses to replace a directory it did not
write unless `--force` says otherwise. The marker file `.<name>-extract` is
written first, says which tool owns the tree, and carries a `body:` line
naming the file that holds the whole document.

The manifest records provenance — source filename, SHA-256, size — and an
index of the parts. `source.filename`, not `source.path`: the path is
relative to wherever the tool ran and does not resolve against the tree.

Whatever the format hides, the tree says so and the manifest counts it.
Silence reads as absence, and absence is a lie when the content was simply
unreachable. That covers content the tree carries without reading, too: an
image written to `asset/` is bytes on disk and nothing in the body, and it is
declared rather than left to look like a document with nothing in it.

The option set is common: `--output`, `--config`, `--config-stop`,
`--force`, `--dry-run`, `--redact`, `--json`, the volume flags, `--color`,
`--help`, `--version`. Every option has an environment counterpart prefixed
`<NAME>_EXTRACT_`, and every one but the two `--config` options a key in the
tool's layered configuration files. Exit 0 success,
1 failure, 2 usage error, 3 a converter or a model's weights were needed and
missing, 4 an input could not be parsed.

No tool opens a socket. `screencast-extract` runs speech models from weights
on disk, through programs on PATH, and never downloads one.

## Python

Everything here needs 3.12: the tools, and the interpreter the suite runs
on.

The suite drives every tool as a subprocess through its wrapper, and never
imports one. That rule used to rest on a version gap too wide to import
across, and it no longer does; it stays for a different reason. A case that
imports a function and asserts on its return value passes cheerfully while
the wrapper, the option parsing or the tree is broken, so the process
boundary is where a tool's behavior gets certified.

The package is nonetheless a public interface as of 2026-09-12:
`extract_for_ai.common`, each module's `main` and `extract_one`, and the
version constant are documented for outside callers in `doc/ai/api/python/`
and keep their meaning within a major version. What the suite certifies is
still the exit codes and the tree, so those signatures rest on that document
rather than on a case. Do not change one without changing the other.

Where a fixture the standard library cannot write stands between a case and
that interface, replace the third-party library underneath the tool rather
than reaching past it. `test/test_extractors.py` does this twice.

`common.py` is the shared half rather than a tool, so `test/test_gaps.py`
and `test/test_descriptions.py` import it directly; `recording.py` holds the
screencast tool's decisions with no programs or pixels, so
`test/test_recording.py` imports that; and the pure halves of `reading.py`
and `drawing.py` are imported by `test/test_reading.py` and
`test/test_drawing.py`. The import graph between these modules is held in
`test/test_recording.py`: a new edge is a change to that table. `test/test_bounds.py` and `test/test_config.py` import `common` for
what a subprocess cannot reach: a converter's timeout, and the walk for
configuration files, whose stop modes depend on the directory tree and the
invoking user. Those are the only imports of the package in `test/` besides
the contract checks' use of `common`.

The suite starts every tool with an empty home and XDG directories and the
project walk held to the working directory, in `test/entry.py`, so an
operator's own configuration files cannot change a case. A file under
`/etc` cannot be moved that way, and the suite refuses to run beside one.

Each tool's wrapper builds its own virtual environment from its pinned
requirements file, and rebuilds it whenever that file differs from the
stamp. Every checkout's wrapper shares one venv per tool, which is why the
comparison is by content. Pin exact versions, and pin transitively where a version that
matters can arrive as somebody else's dependency.

The suite has requirements of its own, in `test/suite.requirements.txt`.
They go in the interpreter that runs pytest, never in a tool's virtual
environment, which the wrapper reseeds without warning. A suite dependency
that is missing fails the run; it must not turn into a skip, because a
module that quietly stops collecting takes its cases out of the count while
the run still reports success.

The screencast cases need what that tool needs: ffmpeg, ffprobe, Tesseract,
whisper-cli and sherpa-onnx-offline-speaker-diarization on PATH, and
`SCREENCAST_EXTRACT_MODEL_PATH` naming a directory with `ggml-tiny.en.bin`
and `diarization/segmentation.onnx` and `embedding.onnx`. Where that is not
set the module refuses to collect, by the same rule. `test/test_pdf_pixels.py`
needs Tesseract on PATH for the `--ocr` cases, and refuses to collect
without it.

`test/test_ai_docs.py` runs `ai-docs-check` over `doc/ai/`, found through
`AI_DOCS_CHECK` and then PATH, and skips naming the variable where neither
yields it. On the designated host set `AI_DOCS_CHECK` to the path of
`ai-docs-check`; a skip there is a gate not run.
After editing a page's `Read when:` line, regenerate the route tables with
`ai-docs-check --write doc/ai`; never edit between the markers.

## Before committing

    python3 -m pytest test -q

A tool that gained a behaviour gains a case for it. A defect found by hand
gains a case that would have caught it.
