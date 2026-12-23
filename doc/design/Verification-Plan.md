# Verification plan

The bar, the gates, and what counts as proof.

## The method, in one paragraph

No case imports a tool. Every case drives one as a subprocess and reads what
came back: the exit code, stdout, stderr, and the tree on disk. That is the
interface a caller has, so it is the interface under test. A case that
imported a function could pass while the command it stands for was broken.

## What counts as proof

A reproduction that fails on demand before the fix and passes after it,
observed rather than predicted. "It should work" is a hypothesis; "it works,
here is the run" is a result.

A case written after a fix tests the fix. A case watched failing first tests
the defect. Every case added to this suite was watched failing.

## The modules, and what each is for

    test_screencast_extract.py
                           screencast against its bar, over committed
                           recordings
    test_recording.py      the screencast tool's decisions, reached
                           directly, with property cases; and the import
                           graph between the modules beside the tools
    test_reading.py        the shared reader's pure half: Tesseract's TSV,
                           ink coverage, labels, the lexicon
    test_drawing.py        the PDF drawing module's pure half: clusters,
                           coordinates, captions, the SVG document
    test_descriptions.py   the description record, the context bundle and
                           the OCR evidence file
    test_pdf_pixels.py     pdf-extract's renderings, drawings, bundles and
                           --ocr, over committed documents
    test_ai_docs.py        doc/ai/ against ai-docs-check, and every option
                           a tool accepts named there
    test_measurements.py   every measurement under doc/design/measurement/
                           against its registry, and rerun on request
    test_extractors.py     the four tools with library stand-ins or
                           hand-built fixtures: pdf, msg, accdb, and the
                           cross-tool cases
    test_docx_extract.py   docx against its bar
    test_pptx_extract.py   pptx against its bar
    test_xlsx_extract.py   xlsx against its bar
    test_gaps.py           the gap machinery itself, reached directly
    test_bounds.py         what a hostile or broken document may cost
    test_cli_contract.py   every tool against the common command-line contract
    test_conformance.py    every tool against the manifest core
    test_packaging.py      the distribution metadata against the code
    test_fuzz.py           malformed documents, seeded and reproducible
    test_design_docs.py    these documents, held to their own shape

The last five are parametrized over every tool and are the reason a new
format cannot arrive quietly: it fails them until it conforms. The seventh,
screencast, arrived that way on 2026-09-15.

## Fixtures

Built in code, never committed as binaries, with two exceptions that carry
their generator beside them: the recordings below, and
`test/fixture/pdf/`, whose scanned pages are drawn with a font not every
host has. Otherwise a `.pdf` is assembled from literal bytes; `.docx`, `.pptx` and `.xlsx` are built with `zipfile` or the
library that writes them.

Two formats have no such route. A `.msg` is an OLE compound file and an
`.accdb` needs Microsoft's engine to exist at all, so those cases replace the
*library* underneath the tool — a stand-in `extract_msg` and a stand-in
`pyodbc` on `PYTHONPATH` — while everything above stays the shipped article.
That is not a mock of the tool: the wrapper, the virtualenv, the parser, the
tree and the exit code are all real, and the boundary crossed is the one the
tool itself crosses.

The fuzz corpus is generated from fixed seeds rather than committed, so a
mutation is a number in a diff and a failure names the seed that rebuilds it.

## Recordings

A screen recording is the one fixture that is committed as a binary. It is
drawn and spoken by programs a host may not have -- a TrueType font, a
speech synthesizer, an H.264 encoder -- and a fixture that only some hosts
can build is a case only some hosts run.

`test/fixture/screencast/make.py` is how they were made. It draws each frame
with Pillow at the size of a real capture: a title bar, a ribbon, a status bar
saying what the window says about itself, and a document scrolled six lines a
second. `ffmpeg` encodes the frames at one a second with silent audio, or with
two voices from espeak-ng where a case needs speech. `expected.json` beside
the recordings holds what each one contains -- the true word count, the count
drawn in the status bar, the slide total, the token to redact -- and the cases
read it rather than repeating the numbers. Seven recordings, about 1.6 MB in
all.

Each case is built so that the rule under test is the only thing that can
make it pass. The document shown twice is scrolled back to after the reader
has moved past it. The slide shown twice has a tooltip drawn over it, which
moves a difference hash past its threshold and adds no words. The picture
kept for its duration has no text on it at all.

Two things the recordings cannot do. They are drawn in one font and spoken
by one synthesizer, so they certify how the tool carries what OCR and the
models return, not how well those programs read a real screen. And the
synthesizer's two voices sound alike to a speaker model trained on people: at
the diarizer's default threshold it hears one speaker, so the speaker cases
pass `--cluster-threshold 0.3`, which `expected.json` records.

The cases need the programs and the weights the tool needs, and
`SCREENCAST_EXTRACT_MODEL_PATH` naming the weights. Without it the module
refuses to collect, which fails the run: the same rule as a missing suite
dependency. `SCREENCAST_EXTRACT_TEST_MODEL` picks the speech model, `tiny.en`
unless set.

## Gates

Each phase of the accepted plan ends with all of these:

1. The suite exits 0 on the designated host, with the run logged.
2. The conformance suite passes for every tool with no exemptions.
3. Every new case was watched failing first.
4. Modes are correct: a tracked file is executable if and only if its first
   two bytes are a shebang.
5. No tracked file names the untracked working-notes tree.

The packaging gates run at their own phase: `python -m build` produces both
artifacts, `twine check` passes, a clean virtualenv install of `[all]` runs
every console script, and `[pdf]` installs `pypdf` and `pypdfium2` without
`pyodbc`.

## The designated host

A run counts on one machine, and a run anywhere else does not. CI is not a
substitute for it; what CI adds is the second platform and the second
interpreter, which is where two latent defects were found on 2026-09-09 —
one of them a silent skip of fifty-five cases that had been reporting
success.

## An exemption is a strict expected failure

A tool that does not yet meet the model is marked `xfail(strict=True)` with
its reason, so the suite stays green and the list prints on every run. When
that tool starts conforming the marker fails, and the exemption comes out in
the commit that earns it.

A skip would hide it. That is not a hypothetical: a conformance fixture for
`accdb-extract` was wrong for a week and nothing could see it, because that
tool was exempt from every case that would have run it.

## Not verified

Coverage is measured and reported and no threshold is enforced. A number
nobody may fail is a number nobody reads.

The fuzz corpus is thirty-two cases over four formats, and a recording is
not fuzzed through the tool: the rules that read its OCR text are driven with
arbitrary text in `test_recording.py`, and ffprobe stands between the tool
and a malformed container. It is a bar rather
than a search: nothing here runs a fuzzer for hours, and the two formats
without native fixtures are not fuzzed at all.

Criterion 17, CI green on two platforms, is unmet. The workflow is written
and this repository has no remote, so it has never run.
