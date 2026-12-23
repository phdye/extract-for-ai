# Screencasts as a seventh tool

Author: Philip Dye
Date: 2026-09-13, rewritten 2026-09-15
Status: accepted 2026-09-15

A screen recording should be extracted by `screencast-extract`, a seventh
tool in this family. The judgment such a run needs belongs in a skill that
points at the tool rather than carrying a copy of it. A recording extracted
by hand, with throwaway scripts kept somewhere other than here, is how a fork
of this family's code starts: the scripts drift, nothing certifies them, and
the second copy is the one that makes the first permanent.

This is the second draft. The first misdiagnosed its own strongest
measurement, named an option that does not do what it was asked to do, and
wrote a verification criterion no real tree can meet. Those are corrected in
place rather than by a third addendum.

## Context

The motivating case is a recorded walkthrough of an application: a captured
desktop, narrated, in which a presenter scrolls through documents, steps
through a slide deck and switches between windows while people talk. Picture
`demo.mp4`, ten minutes, two speakers, one mixed audio track. Rendering such
a recording into a tree in this family's format by hand takes a handful of
scripts (transcribe, dedupe, read, stitch, assemble), and those scripts end
up living beside the recording rather than in this repository.

That placement is the problem. Scripts that do this family's work outside
this family are a fork with a later end date, and more recordings are always
waiting.

Scope is the tool, the format additions it needs, the skill, and the
migration of any tree the hand-built scripts already wrote. Defects in such a
tree's content are not this proposal's business, except as evidence.

## Goals

A seventh tool that keeps the whole contract in `AGENTS.md`: one tree per
document, marker first, the four-key manifest core, gaps counted rather than
implied, the common option set, the documented exit codes.

Speech and screen both recoverable from a capture, each marked for what it
is. Where a document is reconstructed from a scrolled window, the
reconstruction is checked against a number the recording itself supplies,
and the check is recorded whether it passes or fails.

Speakers distinguished wherever the audio allows, named wherever the video
allows, and marked indeterminate everywhere else.

One home for the code. After this lands, no hand-built extraction script
survives anywhere outside this repository.

## Non-goals

**Recordings that are not captured screens.** A filmed meeting, a talking
head, a phone video of a whiteboard: the speech half would work and the
screen half is meaningless. The tool refuses nothing, but it is designed for
a captured desktop and says so.

**Replacing the format-specific tools.** Where the `.pptx` or the `.docx`
shown in a recording can be had, `pptx-extract` and `docx-extract` are better
in every respect, and the recording tree says so in a gap row rather than
competing. The same applies to a cloud recording that arrives with the
meeting application's own named transcript beside it: that transcript
outranks anything inferred here, and the tree points at it.

**Scanned PDFs and screenshot folders.** Both are ordered image series and
share the OCR layer, and neither has a time axis, speech, or anything to
stitch. They are `pdf-extract`'s business and a possible eighth tool's,
respectively, over the same reading module. Settled 2026-09-15.

**Live or streaming input.** The tool reads a file once it is finished.

**Fetching model weights.** The package never opens a socket for a model;
decision 0004 made that structural, and a weights download is the same
socket by another name. Dropped 2026-09-15, not to be re-proposed without a
reason 0004 did not consider.

## The design

### Shape

One block, `recording`, and three unit arrays: `segments` for speech,
`screens` for distinct presented states, `documents` for the texts
reconstructed from scrolled windows. Two unit arrays is not new
(`accdb-extract` carries `tables` beside `queries`); three is, and the unit
table in `Tree-Format.md` gains the row. The body file is `recording.md`. It
holds the whole recording in order, speech interleaved with screen changes,
which is what a reader wants first and what no split view gives them.

    .screencast-extract
    recording.md          the whole recording, in order
    manifest.json
    segment/NNN.md        one stretch of speech
    screen/NNN.md         one presented state
    document/NNN.md       one reconstructed document, with its check
    asset/                kept frames as PNG; transcript and screen index as CSV

A segment carries its start and end in seconds, its text, and a `speaker`
object described below. A screen carries start, end, the application, the
key that made it distinct (a status-bar announcement or a hash, and which),
the text read from it, and, where a frame was kept, why. A document names
the screens it was stitched from and its reconciliation. The tool page,
`doc/design/tool/screencast.md`, carries the full field lists and is a
deliverable of this proposal.

### Reading and describing are two different records

The tool reads text from pixels with Tesseract. That text is extracted
content, mechanical and reproducible, and it lives in the screen unit like
any other tool's text. A description of what a frame shows, in the sense of
decision 0004, is a different thing: it enters the tree from outside the
run, keyed on the frame's digest, in three states. `screencast-extract`
writes that record in its never-attempted state and never fills it. A hand
run that conflates the two ends up inventing a bespoke, unkeyed side file
that reinvents the 0004 record and that its assembler silently requires.

This settles a rule `Tree-Format.md` states too broadly for this tool. Every
image under `asset/` carries an `interpretation` row, "the bytes are in the
tree; nothing read them." A frame whose text the tool read into a unit is
not that. So: a read frame carries no `interpretation` row; a frame kept for
retention only, unread, carries one. Without the amendment every recording
tree exits 5 under `--strict` by construction, since the retention rule
below keeps at least one frame per chapter.

### The pipeline, and what each step costs when it is wrong

Probe, transcribe, sample one frame a second, classify, dedupe, read,
diarize, stitch, reconcile, assemble. Six of those steps carry a decision a
hand run tends to get wrong first.

Classification comes first. Reading every state whole, then again cropped,
then again inverted, is three passes over the same pixels to reach what one
pass with the right treatment would have produced. Identify the application
cheaply first; after that each state is read once, with the treatment its
application needs.

Deduplication asks the application before it asks the pixels. A slide
application's status bar says "Slide 4 of 13"; a word processor reports a
word count; a spreadsheet names the sheet on its tab. A perceptual hash over
the whole frame knows none of that, and will split a single slide into
several states that differ only by the clock and the mouse pointer. Where a
window announces its own state, that announcement is the key. The difference
hash is the fallback, for windows that announce nothing.

Alignment for the stitch is on words, never lines. One letter misread spoils
an entire line as a unit of comparison, while the words around it still
match. At line granularity most windows of a slowly scrolled document appear
to have no overlap at all, which is nonsense.

Dark themes are inverted before reading. Tesseract is trained on dark text
on a light page; from an editor as captured it returns very little, and
inversion recovers most of it.

Transcription takes a vocabulary. The recognizer is passed a list of terms
it has no reason to know (product names, a team's own acronyms) as context
rather than substitution, and the difference on those words is the
difference between a transcript and a puzzle. The tool takes the list from
`--vocabulary FILE`, never from its own source, because those terms belong
to whoever owns the recording, not to the tool.

### The gate

Stitching overlapping windows into a continuous document is the most
valuable thing this tool does. It is also the easiest thing for it to do
badly, because a failure looks exactly like success: a long, plausible,
readable file. The first draft of this proposal saw a stitched file far over
its document's word count and diagnosed duplication. It was two documents:
a second, similarly named document open in a second window for a stretch of
the recording, joined to the first under the first one's name. Split by
document and each checked against its own count, the over-count vanished.
An illustration, with invented figures:

| Document | On screen | Recovered | |
|---|---|---|---|
| `spec.docx` | 4,000 | 3,700 | -8% |
| `spec-v2.docx` | 6,000 | 2,500 | -58% |

The -58% is not a defect. A window that is up for a minute and a half, with
most of its document never scrolled into view, is a fact about the
recording. Duplication can be real but is small once backward scrolls that
re-show kept text are suppressed.

Four rules follow, and the last two are the ones the first draft lacked.

The gate keys on the document, never on the application. What identifies a
document is the same thing that measures it: a word processor shows a word
count per window, two windows show two numbers, and grouping states by that
count separates the documents without reading a filename. Counts within one
percent are one document, because OCR misreads a digit often enough to
invent a second document from it. In a protected or read-only view a word
processor may report characters instead, so the tool binds by the ratio
where exactly one known document lands in the plausible band, and by the
title bar for the rest.

Counting excludes what the tool inserted. The reconstructions carry
`<!-- state N at MM:SS -->` markers, and counting those as document words
flatters every comparison in the direction that makes the run look better.

The check is recorded whether or not it passes. The manifest carries
`recording.reconciliations[]`, one per document: the document, the unit
(words or characters), the number shown, the number recovered, the tolerance
applied, and the result. A tree with no such record cannot say its file is
double; this record is what would have said so.

The gate is sign-aware. Over the tolerance is the stitcher's fault and
writes a gap row `kind: unintended`; under it is usually a document never
fully shown and writes `kind: declared`, with scope such as "2,500 of 6,000
words shown". Both rows carry the fixed access spelling `reconciliation`,
beside `interpretation` and `extraction`, so a consumer filters on the
access and not on the sentence. The tolerance is `--tolerance PCT`, default
10, recorded in the manifest. Ten is a guess. Several recordings will settle
it.

This is new. No other tool in the family needs it, which is also why this
one is worth building rather than scripting again. Every existing tool reads
a container whose structure is, itself, the truth. This one reads
photographs of a window, where the truth is inferred, so it needs a witness,
and the recording hands it one for free.

### Frames

A recording yields hundreds of distinct states. Their frames are large.
Keeping none makes every reading in the tree unfalsifiable; keeping all of
them puts far too much into a repository. The rule kept: a frame whose text
was read into a unit, the first frame of each chapter, any state held longer
than `--keep-held SECONDS`, default 15. Each screen unit says which case it
is.

### Speakers

The first draft deferred attribution because detecting a meeting
application's active-speaker highlight across versions and themes is the
kind of thing that works on one recording and fails on the next. That was
the wrong candidate. Diarization, which clusters speech by voice
characteristics into anonymous labels (SPEAKER_00 spoke 0:00 to 0:40,
SPEAKER_01 to 1:15, SPEAKER_00 again), is recoverable from any recording
with audio, offline, and does not depend on the meeting application at all.
A label persists for the whole recording. So one clean binding of a label to
a name, made while a participant gallery is on screen, names that speaker
for the rest of the recording as well.

Every segment carries `speaker: {label, name, bound_by}`. The label is
always present where the diarizer found one. The name is filled only when
the same label maps to the same name on more than one highlight detection;
a conflict leaves it null and writes a gap row. The manifest counts segments
bound, labeled only, and unresolved (overlapping speech, no cluster). A gap
row saying attribution "was not attempted" though the video could supply
it is what this replaces.

### Redaction

Every other tool reads a document somebody chose to hand over. This one
turns whatever was on a presenter's screen into greppable text: a token in a
terminal, a connection string in a config file, an unrelated window behind
the shared one, and on the speech side every name spoken aloud.

The common `--redact` does not cover this. `Command-Line.md` defines it as
omitting person-naming metadata from the manifest, and it never touches a
body. It does apply here to the manifest's capture note, which can name the
presenter's microphone and webcam by hardware identifier, and `--redact`
drops that note.

For body text the tool adds `--redact-pattern REGEX`, repeatable, env
`SCREENCAST_EXTRACT_REDACT_PATTERN`, applied to read text and transcript
before the tree is written. Each hit is a declared gap row with access
`redaction`, counted in the `recording` block. Both options are off unless
given, like every option in the common set; the tool ships no pattern of its
own and never redacts by default. The operator's pattern list is the
control; the family has no automatic one, and the proposal says so rather
than implying otherwise.

## Alternatives considered

*Leave the scripts where they are.* Zero work today. It recreates a fork
whose cost is already known. The second copy of a thing is the one that
makes the first copy permanent.

*Put the scripts in the skill.* Skills travel to wherever Claude runs, which
is attractive. It makes a third copy, and it puts code somewhere `pytest`
cannot reach, when this family's whole claim is that its output is certified
at the process boundary.

*Extend `pdf-extract`, treating frames as pages.* A recording has three unit
kinds plus a time axis; a PDF has neither. The block would have to grow
speech, timing, application state. At that point it is a second tool wearing
the first one's name.

*One tool for recordings and image-series PDFs.* What they share is the
reading layer: crop, invert, Tesseract, the 0004 record, the Tesseract
dependency. What they do not share is everything else: a PDF has a page
order the container vouches for and nothing to dedupe, stitch, transcribe or
reconcile, and it already has a tool that owns the `.pdf-extract` marker.
The shared part is a module, not a tool.

*Scene detection instead of sampling plus hashing.* `ffmpeg` will emit
keyframes on scene change directly, which is cheaper than sampling a frame
a second. It gives no duration for a state, and duration is what the
retention rule and the body's structure run on. Worth revisiting if sampling
becomes the bottleneck.

*Ship without stitching.* This removes the reconciliation failure entirely,
because nothing is assembled. It also removes the most useful output in the
tree. The gate is what makes stitching defensible; without the gate this
alternative would be the right answer.

*Speaker names from the highlight alone.* Fails on reliability: the evidence
that highlight detection survives an update to the meeting application
cannot exist before the recordings that would supply it, and a wrong name is
worse than none. Diarization as the backbone, with the highlight as an
opportunistic binding that fails to null rather than to a wrong name, is the
shape that survives.

*A skill, no tool.* Rejected on repeatability. A procedure a model follows
produces a different tree every time; the format's guarantees are about
what a reader may rely on.

## The skill

A skill is cheap to write, cheap to delete, and changes nothing on disk: a
two-way door that needs no proposal of its own. It is in this document
because its content is decided by the tool's design; written first, it would
be a skill about scripts that are about to move.

What the skill carries is judgment, not code: when a recording is worth
extracting at all, how to choose the transcription model against the wall
clock available, where to get weights when one environment has no route to
them and another does, how to read a failed reconciliation, when to stop and
say a reconstruction is not trustworthy. It names the tool. It is written
after the tool lands.

## Cross-cutting

### Compatibility

`format_version` does not advance. A seventh block is an addition; nothing
in the six existing shapes changes. `Tree-Format.md` changes in four places,
all additions or narrowings a reader of an existing tree can ignore: the
unit table gains `screencast  recording  segments, screens, documents`; the
`interpretation` rule is narrowed to frames nothing read; `reconciliation`
and `redaction` join the fixed access spellings; and `reconciliations` is
documented as a block-level record.

### Dependencies

The family's base install has no dependencies. This tool needs four
external converters, each diagnosed with exit 3 and a message naming what
was looked for, the way `.doc` is diagnosed when LibreOffice is absent:
`ffmpeg` for probing, sampling and audio; Tesseract for reading; a speech
recognizer; a diarizer. Both models require their weights already on disk,
at a path given by `--model-path` (env `SCREENCAST_EXTRACT_MODEL_PATH`), and
never fetch them.

How the two model engines are invoked was open when this was written. A
recognizer binary on PATH is the shape the family already has for
LibreOffice; a pip library with downloads disabled is the shape a hand run
typically uses. Both are real. Which of them runs on the designated host's
platforms is a fact to measure, not to argue.

### Migration

Any tree a hand-built run already wrote is rebuilt under the real tool and
the two compared unit by unit. Differences are expected in exactly three
places: reconstructed documents move to `document/`, whatever the hand run
called its reconstruction record becomes `reconciliations` plus the
`documents` array, and segments gain `speaker`. Everywhere else they should
agree. The hand-built scripts are deleted in the same change that lands the
tool, not in a follow-up. A fork that survives its replacement by one commit
tends to survive it by a year.

### Idempotency

Nothing here installs or configures anything; the family's reseed rule
covers the tree.

### Failure and rollback

Unchanged from the family. The tree is reseeded on every run, the marker is
written first, a directory without a marker is refused unless `--force` says
otherwise. A run interrupted mid-transcription leaves a tree with no marker
and no manifest, which the next run replaces.

## Verification criteria

1. `python -m pytest test -q` exits 0 with `screencast-extract` cases
   present, on the designated host platform and not only in a sandbox.
2. `test_conformance.py` holds `screencast-extract` to the four-key core
   against a fixture recording, alongside the other six, and asserts that
   every file under `asset/` resolves from some markdown in the tree.
3. For a fixture recording of known content, the marker names the tool and
   a body file that exists, and every segment, screen and document file is
   where the manifest says.
4. For a fixture whose drawn status bar states a word count, the
   reconstructed document's count is within the default tolerance and the
   manifest carries a `reconciliations` entry with `result: agreed`. For a
   second fixture whose status bar overstates the count, the tree carries a
   gap row with access `reconciliation` and `kind: declared` naming both
   numbers; for a third whose frames repeat a window, the row is
   `kind: unintended`. A gate nobody has watched fail is not a gate.
5. A fixture in which every kept frame was read exits 0 under `--strict`;
   a fixture with one retention-only frame exits 5 and its tree carries
   exactly one `interpretation` row.
6. With each of the four converters absent in turn, the tool exits 3 and
   names the one it wanted.
7. For a fixture with two synthesized voices, every segment carries a
   `speaker.label`, the two labels are consistent across the recording, and
   `speaker.name` is null with a gap row where no binding was possible.
8. `--redact-pattern` applied to a fixture containing a known token yields
   a tree in which `git grep` for the token returns nothing, and one
   `redaction` gap row per occurrence.
9. No hand-built extraction script survives outside this repository, and
   any tree such a script wrote rebuilds from this tool.

The fixtures are synthesized, not captured: `ffmpeg`-rendered frame
sequences of known text with a drawn status bar, silent audio for the
screen cases, a few seconds of synthesized speech for the segment cases,
each small enough to commit. Building them is most of the implementation
cost, and `Verification-Plan.md` gains a section saying how.

## Open questions

All four below were settled in the decision log.

Which engine shape for speech and diarization. Two candidates survive
tier 1 "correctness" of the decision ladder: a binary on PATH, and a pip
library with downloads disabled. The discriminating fact is which runs on
every platform the designated host covers, with weights on disk and no
network. Measure both; the tier reads the evidence.

Which transcription model is the default. Provisionally the large model, on
the family's preference for completeness over cost and because a wrong
transcript is the one loss this tool cannot record as a gap. The first draft
asserted that a small model mangles domain terms without saying the small
model was run. The measurement that settles it: both models on the same
recording, scored against the terms known to be spoken. If the small model
comes within a few names, the default flips.

The tolerance. Ten percent, a guess. More recordings decide it.

Whether the diarizer's pretrained weights are gated. Some are published
behind a license acceptance, which affects how an operator obtains them and
not whether the tool runs offline once they exist. To verify when the engine
is chosen.

## Decision log

Entries are appended as the implementation settles questions this document
left open or answered differently. Each names the tier of the decision
ladder that discriminated.

**2026-09-15, the name.** `video-extract` promised a generic video, which
the non-goals refuse. The operator chose `screencast-extract` from four
candidates: `screencast`, `screen`, `recording` and `meeting`. "Screencast"
is the established term for a captured desktop, usually narrated. `screen`
collides with a possible screenshot tool, `recording` is as broad as
"video", and `meeting` excludes a solo walkthrough. The manifest block keeps
the name `recording`, the way `pdf-extract` writes `document`: the block
names what the tree holds, not the tool. An input has no single extension,
so the tool passes its install extra to the shared runner by name. Operator
call, not a ladder question.

**2026-09-15, accepted.** The operator accepted this document, which
authorizes the implementation and the landing without further confirmation.

**2026-09-15, the file.** Renamed from `recordings-as-a-seventh-tool.md`,
and its title with it, so that the document is found under the tool's
name. Operator's instruction.

**2026-09-15, how the models run.** Programs on PATH: whisper.cpp's
`whisper-cli` and sherpa-onnx's diarizer, with weights under
`--model-path`. Tier 1 "correctness", on measurement: both shapes ran
offline on the designated host, and the library shape cannot be installed
on one of its platforms, where the libraries it needs publish no wheel.
sherpa-onnx's Whisper decoder was eliminated at tier 1 too: it takes no
prompt, and the vocabulary is one. Measurement in
`doc/design/measurement/engine-shape.md`; decision 0005. The diarizer's
original pyannote weights are gated; the ONNX export sherpa-onnx publishes
is not, and it is the one used. That closes the last open question.

**2026-09-15, the cluster threshold.** An option, `--cluster-threshold`,
default 0.9. sherpa-onnx documents 0.9 as the starting point, and at that
value it separates the speakers of an ordinary recorded meeting, while two
synthesized voices were heard as one until 0.3. The value
depends on the voices, so it is the operator's. Tier 6 "flexibility": it
costs nothing secured above. The speaker cases pass 0.3 and say why.

**2026-09-15, the retention rule.** "A frame whose text was read into a
unit" cannot be a retention reason once the tool reads every state with OCR:
it would keep every frame, the bulk the rule exists to avoid. In a hand
extraction it meant a frame a model had described, and decision 0004 moves
description out of the run. The tool keeps chapter openings, where a chapter
is a stretch in one application, and states held `--keep-held` seconds or
longer. Of the kept frames, one nothing was read from carries the
`interpretation` row, which is what criterion 5 tests. Tier 1
"correctness".

**2026-09-15, which announcements key a state.** Only a slide number. A
word count shows on every scroll position of a document, so keying on it
would merge a scrolled document into one state and lose all but one window.
The word count identifies and measures the document; it groups states and
does not merge them. Tier 1 "correctness". A hash run whose two ends show
different slide numbers is split, because two slides can sit within the
hash threshold.

**2026-09-15, no text-similarity merge.** A hand extraction may merge
neighboring states whose OCR words agree closely. Two windows of a slowly
scrolled document agree that closely, and the merge keeps one of them. The
stitcher already drops the overlap. Tier 1 "correctness".

**2026-09-15, silence.** A track whose peak is below -60 dB is not given to
the recognizer, which writes sentences into silence. Tier 1 "correctness".
The programs and weights are still required before work starts, for any
recording with an audio stream.

**2026-09-15, documents without a status-bar count.** A deck is witnessed by
its announced slide total. Spreadsheets, editors and browsers are one
document per application, reconciled as `unwitnessed` with a declared row,
so the record exists for every document as the proposal requires. Tier 7
"default".

**2026-09-15, criterion 4's third fixture.** A window shown again cannot
push a rebuild over its count: the stitcher the proposal requires drops a
window scrolled back to. The fixture repeats a window, and the case asserts
it was dropped, and its status bar understates the document, which is what
drives the rebuild over and writes the `unintended` row. The gate is watched
failing either way. Tier 1 "correctness".

**2026-09-15, names.** No sighting method ships. Nothing yet shows that
reading a meeting application's active-speaker highlight holds across its
versions, and the evidence is recordings not yet made (tier 2
"reliability"). The binding rule is built and certified; every label is
unnamed and rowed with access `attribution`. The goal "named wherever the
video allows" is unmet in this release.

**2026-09-15, options the proposal did not list.** `--ffmpeg`,
`--tesseract`, `--whisper` and `--diarizer`, on the precedent of `--soffice`;
`--max-duration`, because every tool that can be asked for unbounded work
carries a ceiling; `--convert-timeout`, on the converting tools' precedent.
Tier 7 "default". `--redact-pattern` made the shared parser take repeatable
options; the Architecture tripwire counts that as one parameter added for
one caller.

**2026-09-15, frames are flat under `asset/`.** `NNN-frame.png` rather than
`frame/NNN.png`: the conformance case lists `asset/` one level deep and
requires each entry to be linked, and a subdirectory is an entry no link can
name. Tier 1 "correctness".

**2026-09-15, the tool page.** Written in the same series as the code, not
before it, and committed ahead of it. The field lists it carries are the
ones the code writes. A deviation from "written before code", recorded here.

**2026-09-15, the default model.** The large model stays. The measurement
named under the open questions was run, with its rule fixed before the run:
flip to the small model if it loses at most two of the terms the large model
recovered and recovers at least 90 percent of the large model's occurrences.
The small model lost a term and fell well short of the occurrence bar. Tier 1
"correctness", on measurement: the loss is the one this tool cannot record as
a gap. The measurement is in `doc/design/measurement/default-model.md`.

**2026-09-15, classification as measured.** "Identify the application from
a strip of the title bar" did not hold: an office application's window may
show its ribbon rather than its title, and a slide application shared
through a meeting may carry the meeting application's name. Classification
now rests on what only one application shows, and the strips are read
enlarged, at four times their size, which recovered counts and slide numbers
that twice the size lost. Tier 1 "correctness", on measurement. The same run
found program output decoded in the Windows code page, which emptied every
frame with a curly quote; `run_command` now decodes UTF-8.

**2026-09-15, the first full rebuild.** It failed in one way that matters:
whisper.cpp, conditioning each window on the last, looped for most of the
recording, and the transcript came out far shorter than it should have. The
tool now carries no text between windows and repeats the vocabulary in each,
and a run of three identical segments is a gap row. Tier 1 "correctness".
The loop did not reproduce on a short excerpt, so the evidence for the fix
is a second full run. The same run found a word count read with its leading
digit lost, which made a document of it; such a count now folds into the one
it came from. Tier 1 "correctness". It also kept more frames than the hand
run, because a chapter is a stretch in one application and a presenter who
switches often opens many chapters.

**2026-09-15, the second full rebuild, and the migration.** With the
recognizer carrying no text between windows, the rebuild found no repeated
run and followed the hand run's transcript minute by minute across the
whole recording. The rebuilt documents reconciled close to the hand run's
figures, and the diarizer separated the speakers into labels, a few of them
carrying most of the speech. The rebuilt tree replaces the hand-built one
under the tool's own slug, so a rerun reseeds it in place, and the hand
run's model readings moved beside it as a `.figures.md`.

**2026-09-17, what the skill is for.** The operator's call: the skill is
the reasoning layer, and it interprets the images, diagrams and other
visual content the tool could not. That widens "judgment, not code" above
without contradicting decision 0004: the tool still describes nothing, and
the skill is the session that writes descriptions from outside the run. It
writes them beside the tree as `<tree>.figures.md`, keyed on each frame's
digest, because the tool does not yet carry its `descriptions` records
across a reseed. Operator call, not a ladder question.
