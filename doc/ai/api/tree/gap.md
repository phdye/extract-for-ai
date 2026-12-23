# Gaps

Read when: you want to know what a tree does not hold, or what to do next
about it.

This is the thing this family does that comparable tools do not. Every
converter will tell you how much to trust a document. None of them tells you
which object is missing from the output.

## The row

    {
      "unit":   {"kind": "slide", "number": 14},
      "object": "Diagram 3",
      "access": "shape.text_frame",
      "error":  "NotImplementedError",
      "detail": "...",
      "scope":  "shape",
      "kind":   "unintended"
    }

| Field | What it holds |
|---|---|
| `unit` | Where it happened: `kind`, plus `number` and `name` where they apply |
| `object` | What the object was called |
| `access` | The attribute path or operation attempted |
| `error` | The exception type, or `null` for a declared omission |
| `detail` | The message, or the reason for the omission |
| `scope` | How much was lost: a shape, a slide, the document |
| `kind` | `unintended` or `declared` |

`unit.kind` is the format's own noun — slide, sheet, page, section, table,
query, attachment, recording, screen, speech, document — so an aggregator across mixed documents can group on it
without knowing which tool wrote which tree.

## The two kinds

`unintended` is a library refusing an access nobody could have enumerated in
advance. `error` names the exception.

`declared` is an omission the tool intends and records so the count stays
honest. `error` is null.

Both are things a reader will not find in the tree, which is why they share
one array; the field keeps them apart without making every consumer merge
two.

## The vocabulary that matters most

Six accesses have a fixed spelling, because a consumer filters on
`access` and not on the sentence beside it.

    interpretation   the bytes are in the tree; nothing read them
    extraction       the object is in the document; its bytes are not in
                     the tree at all
    reconciliation   a rebuilt text disagrees with the count its source
                     showed, or nothing showed one
    redaction        text matching an operator's pattern was replaced
                     before the tree was written
    recognition      text was read from pixels, and the reader's own
                     confidence in it was below the run's floor
    rendering        a page that draws vector content was not rendered;
                     its drawings are not in the tree

That split is what makes the array usable by a later pass. Something can be
done about an `interpretation` row, which names bytes on disk — a model can
describe the image, and a sidecar can carry the transcript. Nothing can be
done about an `extraction` row, which names content that never arrived.

Every image written under `asset/` carries an `interpretation` row, unless
the tool read its content into a unit, and so does every attachment and
embedded object. Read means most of the image's ink lies inside words OCR
read with confidence: a screen or a scanned page that meets that carries no
row, and one that yields a heading over a diagram still does. A CSV asset
and an SVG drawing carry none: each is the content, transposed, and a reader
can use it as it stands. An author's alt text does not settle the question
either, because it is a label the body already carries rather than a reading
of the image.

## Absence means unknown

A manifest without the key was written by a tool that predates this rule or
by one that is not finished. It never means zero. Treat it as a defect to be
fixed rather than a state to handle.

## What a caller does with them

    jq '[.gaps[] | select(.kind == "unintended")]' manifest.json

Those are the ones that mean the tool hit something it could not read, and
they are worth a human look.

    jq '[.gaps[] | select(.access == "interpretation") | .object]' manifest.json

Those are files under `asset/`, on disk, waiting for a pass that can read
them.

    jq '[.gaps[] | select(.access == "extraction")]' manifest.json

Those are losses. Going back to the source document is the only remedy.

    jq '[.gaps[] | select(.access == "reconciliation")]' manifest.json

Those are rebuilt documents whose text does not match, or could not be
checked against, the count the source showed. The numbers are in
`recording.reconciliations`.

    jq '[.gaps[] | select(.access == "redaction")] | length' manifest.json

That is how many matches of the operator's patterns were replaced.

    jq '[.gaps[] | select(.access == "recognition")]' manifest.json

Those are units whose text may be misread. The row names the file under
`ocr/` holding every line with its confidence.

For the pictures a later pass should describe, read `descriptions_owed`
rather than the rows: it lists the records not yet written, least-read
first, and each record names the context bundle to hand the describer. See
`asset.md`.

## `--strict`

Turns any row into exit 5. Without it the rows are written and the exit code
is unchanged, because a gap is a fact about the document rather than a
failure of the run.

One consequence is worth stating where it will be found: a document holding a
single undescribed photograph exits 5 under `--strict`, because the tool
carried a picture it could not read. A caller who wants to fail only on
errors has codes 1 through 4 and should not pass the flag.
