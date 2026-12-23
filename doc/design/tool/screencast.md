# screencast-extract

## What this format hides

A screen recording holds no text at all. It holds pictures of a desktop
thirty or sixty times a second and, usually, one mixed audio track. Every
word in a tree this tool writes was inferred: read off pixels by OCR, or off
a waveform by a speech model. That is a different footing from the other six
tools, whose containers carry their text, and it is why this tool checks its
own work where the recording offers something to check against.

The recording also hides structure the other tools get for free. Nothing
says where one slide ends and the next begins, which window was in front, or
which of the voices was speaking. Each of those is recovered by a rule below,
and each rule records where it could not decide.

It is built for a captured desktop. A filmed meeting or a phone video of a
whiteboard runs, and its speech is recovered, but the screen half means
nothing and the tool does not pretend otherwise.

## The pipeline

    probe       ffprobe: duration, streams, the container's own tags
    sample      ffmpeg: one frame a second, JPEG, in a scratch directory
    hash        a 1024-bit difference hash per frame; runs of frames within
                40 bits of the run's first frame are one picture
    classify    Tesseract over the top and bottom strips of each run
    key         a slide number in the status bar joins runs a hash split and
                splits runs a hash joined; anything else keeps the hash
    read        Tesseract once per state: dark frames inverted, Office
                windows cropped to their content, everything else whole;
                the operator's vocabulary as its user words; words with
                boxes and confidences, and the share of the ink they
                cover; a label pass where that share is under half
    listen      ffmpeg to 16 kHz mono; a peak below -60 dB is silence and is
                not transcribed
    transcribe  whisper.cpp, with the operator's vocabulary as a prompt in
                every window and no text carried between windows
    diarize     sherpa-onnx: anonymous labels, SPEAKER_00 and on
    group       which document each state shows
    stitch      overlapping windows of one document joined into one text
    reconcile   the text checked against the count its window showed
    redact      the operator's patterns, over every string read
    keep        which frames the tree carries
    write

### Distinct states

A per-second sample is mostly repetition. The difference hash compares each
frame with the first frame of the current run rather than with its
neighbour, because a slow scroll changes a little each second and a chain of
small changes would otherwise swallow a whole document.

Where a window announces its own state, the announcement decides. Only
PowerPoint's "Slide N of M" fixes the whole view, so only it merges states;
on the recording this was designed against, a hash alone split one slide into
five states that differed by a clock and a pointer. A word count is not such
an announcement: every scroll position of a document shows the same count,
and merging on it would keep one window of the document and discard the
rest. A run the hash joined but whose two ends show different slide numbers
is read frame by frame and split where the number changes.

### Which application

An announcement only one application makes decides first: a slide number
is PowerPoint, a word or character count is Word. Then the top strip. On a
captured Office window it shows the ribbon's tabs rather than a title, and
PowerPoint's ribbon has a "Present in Teams" button, so a tab only one
application has is the evidence: Transitions or Animations for PowerPoint,
Mailings for Word, Formulas for Excel, VS Code's "Selection View Go Run"
menu, a browser's strip of tabs each ending in a close mark. An
application's own name counts where a title bar shows one. Last, the bottom
strip: Excel's "press ENTER or choose Paste", and the page control under a
Teams gallery. Anything else is `other`, which says the tool does not know.

The first run over a real recording, before these rules, classified every
slide as Teams. The rules are measured on that one recording.

### Reading

Text off a state comes from its middle frame, read once, enlarged twice
over: Tesseract wants body text about 28 pixels tall and a 1318 by 822
capture draws it at 14. A frame whose mean grey level is under 110 is read
inverted, below its title bar. A light Office window is read with its ribbon,
thumbnail rail and status bar cropped away, by fractions of the frame
measured on that capture. The title and status strips are read separately,
each inverted if its own pixels are dark.

The two strips are read at four times their size, the status strip as sparse
text: at twice the size, as a block, a count of 4758 words came back as
"475swords" and one slide number in three was lost.

Tesseract is asked for its TSV, so every word comes back with a box and a
confidence. The lines, boxes in frame pixels, go to `ocr/screen-NNN.json`;
the manifest's screen entry carries the engine, the traineddata digest per
language, the scale and mode, the length-weighted confidence and the
coverage. The model set is whatever the host's Tesseract has, or the
directory `--tessdata` names: `tessdata_fast`, `tessdata_best` and
`tessdata` read the measured material within half a point of each other,
so none is required and the one used is recorded instead. 2x is kept for
the same reason: 3x, 4x and scaling to a measured capital height read no
better (`../measurement/ocr-reading.md`).

A state is read when at least half of its ink -- pixels more than 60 grey
levels from the region's most common level -- lies inside words read at
confidence 60 or more. Ink rather than area, because a title alone covers
1.2 percent of a slide's area and a diagram under a title 1.5 percent: area
cannot tell them apart, and ink put every text slide measured at 0.999 and
every other at 0.14 or less. A state that is not read is read again as
sparse text with its long straight lines erased first -- a run of ink
forty pixels or longer, horizontal or vertical, painted out, which is what
a box, an arrow or a rule is and a word is not. Read whole, a box-and-arrow
diagram gave up none of its labels at either page mode; read as twelve
overlapping tiles it gave up all of them on a slide and one in five on a
scanned page, whatever the tiles' size, and read with its lines erased it
gave up every one on both (`../measurement/label-pass.md`). The words that
pass finds and the first did not are the state's labels, kept apart from
its text. A state whose words
average below `--ocr-floor`, 80 by default, is a `recognition` row; the
floor is provisional, measured per line and applied per state.

One frame per state, the middle one. The sharpest of nine and line-wise
agreement over five or nine read synthesized compressed video within an
eighth of a point of it, for five to nine times the reads.

The operator's `--vocabulary` goes to Tesseract as its user words, and the
state's `ocr` block records the list's count and digest. Measured on the
same material with every token of the truth as the list, the most a list
could know, mean error moved by under three tenths of a point, a tie, and
error on the identifier lines a list is written for by one to one and three
quarters points with every LSTM set. A pattern file moved nothing, so there is no option
for one (`../measurement/ocr-vocabulary.md`).

This is extracted content, reproducible from the same bytes, and it lives in
the screen unit. It is not a description in the sense of decision 0004.

### Documents

A run of states in one application is not a run of states in one document.
Word's status bar shows a word count, which both identifies a document and
measures it: two windows show two numbers. States are grouped by that count.
Counts within one percent are one document, because OCR reads 4758 as 4788
often enough to invent a second one, and so is a count that is another with
its first digit gone: the same recording read 4758 as 758 on enough frames
to make a document of it. Below three states a count is noise. A
state showing two counts goes to neither document and is a gap row. A state
with no count is bound, in order, by a character count (Word's Protected
View measures in characters) where exactly one document lands in the band of
4.5 to 8.5 characters a word, by a title seen beside exactly one count, and
by lying between two states that agree. What none of those places is a gap
row.

A deck is keyed on the slide total its status bar announces; its text is
each slide's text once, in slide order. Excel, code editors and browsers are
one document per application, with nothing on screen to measure them.

### Stitching

Consecutive windows of one document overlap by however far the reader
scrolled. The tail of what is kept is aligned against the new window on
words, never on lines: one misread letter spoils a whole line as a unit of
comparison while the words around it still match. At line granularity the
hand extraction found no overlap for most windows of a document being
scrolled slowly.

A window that aligns with nothing is a jump. Its lines are checked against
everything kept, by a signature of their first five and last three words; a
window that adds less than a fifth new lines is a reader scrolling back and
adds nothing. A `<!-- state N at MM:SS -->` comment marks where each window's
contribution begins, and a `jump` comment where one aligned with nothing.

### The gate

Each document is checked against the number its recording showed: words for
Word, slides for a deck. Counting excludes the comments the stitcher
inserted, which flattered every comparison by several percent in the
direction that makes a run look better.

    agreed       within --tolerance, 10 percent by default
    over         more recovered than shown: the stitcher's fault; a gap row,
                 kind unintended
    under        less recovered than shown: usually a document never fully
                 scrolled into view; a gap row, kind declared, scope "N of M
                 words shown"
    unwitnessed  nothing on screen measured it; a declared gap row

Every check is written to `recording.reconciliations`, whatever its result.
The gap rows use the access `reconciliation`.

The first draft of the proposal read a stitched file at more than double its
document's count as duplication, on a private recording. It was two
documents under one name. Split by count and checked separately each came in
short, and the one far short was a document the presenter had open for only
a minute or two.

### Speech

whisper.cpp reads the audio thirty seconds at a time. By default it gives
each window the text of the windows before it, and on the first full run
over a private meeting recording that sent it into a loop early on: one
sentence every thirty seconds for most of the rest. The tool turns that
off (`-mc 0`) and repeats the vocabulary in every window instead
(`--carry-initial-prompt`), which is what the hand extraction did through
another library and why its transcript was whole. Three or more identical
segments in a row are a gap row with access `transcription`, kind
unintended, and `recording.speech.repeated_runs` names them, so a loop that
happens for any other reason is reported rather than passed off as speech.

### Speakers

The diarizer clusters speech by voice into labels that hold for the whole
recording. A recognized segment takes the label whose turns cover at least
half of it; two labels over that line, or none, leave it unresolved.

`--cluster-threshold` decides how alike two stretches must sound to be one
voice. sherpa-onnx documents 0.9 as the starting point when the number of
speakers is unknown, and at that value it separates the speakers of an
ordinary recorded meeting. Two synthesized voices from one formant
synthesizer were heard as one until the threshold came down to 0.3. It depends on
the voices and on the embedding model, so it is the operator's.

A label is named when at least two on-screen sightings of a name beside the
active speaker agree and none disagrees. No sighting method ships yet:
nothing has shown that reading Teams' active-speaker highlight survives a
Teams update, and a wrong name is worse than none. So every label is
unnamed, and each is a declared gap row with access `attribution`. The
binding rule is in place for the method that earns it.

### Frames

The tree keeps the frame of each chapter opening, where a chapter is a
stretch in one application, and of any state held `--keep-held` seconds or
longer, 15 by default. Zero keeps every frame. On a private recording
measured, the tool kept roughly one state in eight, a frame count close to
what a hand extraction by a slightly different rule kept, and a small
fraction of what keeping every state would have cost on disk.

Kept frames are cut again from the source as PNG at the second the state
was read from. A kept frame whose text was read carries no `interpretation`
row, because its content is in the screen unit. A kept frame nothing was
read from carries one. Every kept frame has a description record in its
never-attempted state, keyed on its SHA-256, under `descriptions`.

### Redaction

This tool turns whatever was on a presenter's screen into greppable text: a
token in a terminal, a connection string, a window behind the shared one.
`--redact-pattern REGEX`, repeatable, and `SCREENCAST_EXTRACT_REDACT_PATTERN`
with one pattern a line, replace every match in the title, status and body
text of every state and in every transcribed segment, before anything is
grouped, stitched or written. Each match is a declared gap row with access
`redaction`. No pattern ships with the tool and nothing is redacted by
default. The operator's list is the control.

`--redact` keeps its family meaning. Here it drops the container's capture
note, which on the recording measured named the presenter's microphone and
camera.

## The tree, and this format's block

    recording.md          the whole recording, speech and screens by time,
                          then the documents
    segment/NNN.md        one speaker's stretch, 60 seconds at most
    screen/NNN.md         one state: application, key, treatment, frame,
                          text
    document/NNN.md       one rebuilt document with its check
    asset/NNN-frame.png   a kept frame
    asset/transcript.csv  every recognized segment
    asset/screen.csv      every state
    ocr/screen-NNN.json   one state's lines, labels, boxes and confidences
    context/NNN-frame.json
                          what a describer of that frame is shown
    manifest.json

`recording` carries what the container said (`duration_s`, `container`,
`title`, `created`, `capture_note` unless redacted, `video`, `audio`), the
converter versions, `sampling`, `speech` (engine, model, peak level, whether
silent, language, counts, and the vocabulary as a term count and a digest,
never the terms), `speakers` (engine, threshold, labels, names, and the
counts of segments bound, labeled only and unresolved), the screen counts,
`screens_read`, `screens_not_read`, `ocr` (engine, models, language,
floor, coverage threshold), `frames_kept`, `keep_held_s`,
`tolerance_percent`, `reconciliations` and `redaction`.

Three unit arrays:

    segments    number, markdown, start_s, end_s, speaker {label, name,
                bound_by}, text, confidence per recognized segment
    screens     number, markdown, start_s, end_s, application,
                key {by: announcement | hash, value}, treatment,
                characters, text, read, ocr {provenance, confidence,
                coverage, read, lines, labels, evidence}, labels,
                frame {asset, kept_because} or null
    documents   number, markdown, name, kind (word, deck, stretch),
                application, screens, windows {windows, used, jumps,
                revisits}, reconciliation

`assets` lists every file under `asset/`; images carry `screen`, `sha256`,
`kept_because`, `read` and `coverage`. A frame is kept for a chapter
opening, for a hold of `--keep-held` seconds, or because its state was not
read: that frame is the only copy of the content a later pass can describe.
`descriptions` maps each image digest to its record, in the shape
`../Tree-Format.md` gives, and `descriptions_owed` lists those not written.
Each kept frame's context bundle carries its screen's time, application,
title and status, the lines and labels read, the text of the states before
and after, and the speech that overlaps it.

Redaction runs over the text, the evidence lines and the labels as one
reading, before any of them is written; a match that crosses lines is
replaced on its first and leaves its newlines, so the text and the lines
still agree.

## Converters and weights

    ffmpeg, ffprobe                            --ffmpeg
    tesseract                                  --tesseract, --tessdata,
                                               --ocr-language
    whisper-cli (whisper.cpp)                  --whisper
    sherpa-onnx-offline-speaker-diarization    --diarizer

Each is found on PATH or at the path its option names. Each absent one is
exit 3 naming what was looked for, found before any work starts; so is a
Tesseract with no traineddata for a language `--ocr-language` names. The speech
pair is needed only when the recording has an audio stream.

Under `--model-path`:

    ggml-<model>.bin                 --model, large-v3 by default
    diarization/segmentation.onnx    sherpa-onnx's export of pyannote
                                     segmentation 3.0
    diarization/embedding.onnx       a speaker embedding model; NeMo
                                     TitaNet small is the one measured

Nothing is downloaded. A missing file is exit 3 naming the path. The
recognizer is budgeted `--convert-timeout` plus six times the recording's
length, the diarizer the same plus twice.

Both programs rather than Python libraries, on evidence. `faster-whisper`
and the `sherpa-onnx` wheel both ran offline on the designated host, but
neither they nor `ctranslate2` nor `onnxruntime` publish a wheel for the
Cygwin interpreter the wrappers fall back to, and the programs run from
either. The measurement is `doc/design/measurement/engine-shape.md`.

## Where it departs from the common contract

The tool is named for what it reads rather than for an extension, because a
recording has no one extension; the install extra is `screencast`.

`--redact-pattern` is the family's first repeatable option.

A tree can exit 5 under `--strict` on a clean run when anything was declared:
an unwitnessed document, an unnamed voice, a frame nothing read, a screen
that is mostly not text, a screen read with low confidence. Those are facts
about the recording, and the flag reports them.

## The bar

Through the wrapper, against synthesized recordings committed under
`test/fixture/screencast/`: the marker and every unit file; the gate agreed,
under and over, each with its row; a window scrolled back to taken once; a
slide shown twice merged on its status bar; the one interpretation row for a
frame nothing read, and none for a clean recording under `--strict`; a
diagram not read, keeping its frame with one row, its labels recovered by
the label pass and absent from its text; every screen's evidence file and
provenance; a recognition row per screen under a floor of 100 and none at
the default; a language with no model and an empty model directory each
exiting 3; a context bundle per kept frame, named by digest, and every
unwritten record owed; each
missing converter and weights file exiting 3; two voices labeled and
alternating, each unnamed and rowed; a redacted token absent from every file,
with the control run holding it; reseeding and refusal.

Directly, in `test_reading.py`: the TSV parser over arbitrary text, boxes in
source pixels, lines in Tesseract's order with paragraph breaks,
length-weighted confidence, ink coverage bounded and monotone in its boxes,
labels deduplicated by text and place, and the lexicon. In
`test_descriptions.py`: the record, the bundle and the evidence file.

Directly, in `test_recording.py`: every rule in `extract_for_ai.recording`,
with property cases over the partition of frames into runs, the verdict of
the gate, redaction, the grouping of arbitrary OCR text, the stitching of
arbitrary text and the partition of speech into units.

## Not verified

The quality of OCR, transcription and diarization. The fixtures are drawn
in one font and spoken by one synthesizer, which certifies how the tool
carries what the programs return, not how well they read a real screen.

The crop fractions were measured on one capture of Office on Windows 11.
Another theme or another resolution may crop text away, and nothing checks.

Classification by title bar is exercised on the titles the fixtures draw
and on a table of strings, not on real window chrome beyond the one
recording.

The default tolerance of 10 percent and the default cluster threshold of 0.9
each rest on one recording. On that recording's full length the threshold
separated 26 labels, most of them holding a handful of segments; the
five-minute excerpt it was chosen on separated three.

The loop the recognizer fell into was seen once, on the full recording, and
did not recur on its first ten minutes with either setting. The fix rests on
that run and on what the setting does. No case drives the tool into a loop:
the repeated-run rule is certified directly, and its gap row is not.

Rocky Linux 8 is unmeasured. The published whisper.cpp binary for Linux
needs glibc 2.34 and Rocky 8 carries 2.28, so there it has to be built from
source; the sherpa-onnx static binary needs 2.17.
