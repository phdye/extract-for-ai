# The screencast block

Read when: you are parsing a manifest whose `generator.name` is
`screencast-extract`.

Body file `recording.md`: speech and screens interleaved by time, then the
rebuilt documents. Units under `segment/`, `screen/` and `document/`, each
numbered from 001. `generator.libraries` names `pillow`. No per-unit JSON is
written.

Every word here was inferred: screen text is OCR, speech is machine
transcription. `recording.reconciliations` is the check on the first.

## `recording`

    duration_s              what the container states
    container               ffprobe's format name
    title, created          the container's own tags, or null
    capture_note            the container's comment tag; dropped under
                            --redact
    video                   codec, width, height, frame_rate
    audio                   codec, sample_rate, channels; null if none
    converters              ffmpeg and tesseract versions; whisper-cli,
                            speech-model and diarizer when there was audio
    sampling                frames_per_second, seconds_read,
                            hash_threshold_bits_of_1024
    speech                  engine, model, peak_db, silent, language,
                            segments, words, vocabulary; null if no audio
    speakers                engine, cluster_threshold, labels, names,
                            segments_bound, segments_labeled_only,
                            segments_unresolved; null if no audio
    screens                 how many states
    screens_by_application  application to count
    screens_with_text       states from which any text was read
    screens_read            states whose ink lies mostly in read words
    screens_not_read        states with ink that is mostly not
    ocr                     engine, models (language to traineddata
                            digest), language, floor, coverage_read
    frames_kept             how many frames are under asset/
    keep_held_s             the --keep-held in force
    tolerance_percent       the --tolerance in force
    reconciliations         one record per document, whatever its result
    redaction               patterns (a count), hits

`speech.vocabulary` is `{terms, sha256}` or null: a count and a digest,
never the terms. `speakers.names` is empty today; no method names a voice.

A reconciliation carries `document`, `unit` (words or slides), `shown`,
`recovered`, `tolerance_percent`, `drift_percent` and `result`: `agreed`,
`over`, `under` or `unwitnessed`. The last has `shown` and `drift_percent`
null. Gap rows for the same documents use the access `reconciliation`.

`seconds_read` below `duration_s` means `--max-duration` cut the run; a gap
row says so.

## `segments`

    number       001 upward
    markdown     "segment/NNN.md"
    start_s      end_s
    speaker      {label, name, bound_by}; label is SPEAKER_00 and on, or
                 null where no single voice covered the speech
    text         the recognized text, redacted
    confidence   one value per recognized segment joined into this unit

A unit is one speaker's stretch, 60 seconds at most.

## `screens`

    number       001 upward
    markdown     "screen/NNN.md"
    start_s      end_s
    application  powerpoint, word, excel, editor, browser, teams or other
    key          {by, value}: by is "announcement" or "hash"; value is
                 [slide, total] for an announcement, else null
    treatment    how the frame was read: inverted, cropped, whole frame
    characters   length of text
    text         what OCR read, redacted
    read         true, false, or null where the screen had no ink
    ocr          engine, models, language, scale, psm, treatment,
                 vocabulary ({terms, sha256}, only where --vocabulary was
                 given), confidence, coverage, read, lines, labels, and
                 evidence, "ocr/screen-NNN.json"
    labels       words the label pass found apart from the text, redacted
    frame        {asset, kept_because} or null

`other` means the tool did not know the application.

## `documents`

    number          001 upward
    markdown        "document/NNN.md"
    name            a title taken from its states, or a generated one
    kind            word, deck or stretch
    application
    screens         the state numbers it was rebuilt from
    windows         windows, used; jumps and revisits unless a deck
    reconciliation  the same record as in recording.reconciliations

A document's text carries `<!-- state N at MM:SS -->` comments where each
window's contribution begins. They are not counted by the gate.

## Also at the top level

`assets`: each kept frame, kind `image`, with `screen`, `sha256`,
`kept_because`, `read` and `coverage`; and `transcript.csv` and
`screen.csv`, kind `data`, with `unit` naming all segments or all screens. A
frame with `read` true carries no `interpretation` row, because its content
is in its screen unit. One with `read` false carries one. `kept_because`
holds `chapter opening`, `held N s or longer` or `not read`.

`descriptions` and `descriptions_owed`, one record per kept frame; see
`../asset.md`. A frame's bundle adds the screen's time, application, title
and status, and what was said while it was up.

## `ocr/screen-NNN.json`

One per screen, whether or not its frame was kept:

    region      [left, top, right, bottom] in frame pixels: the part read
    provenance  engine, models, language, scale, psm, treatment, and
                vocabulary where --vocabulary was given
    confidence  length-weighted mean over the screen's words
    coverage    share of the region's ink inside confident words
    lines       [{text, box, confidence}], Tesseract's reading order
    labels      words the label pass found apart from the text

Redaction applies here as in the text.
