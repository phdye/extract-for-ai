# Recording what could not be read

Read when: you are writing extraction code that touches a library which can
refuse.

    from extract_for_ai.common import Gaps, unit, ABSENT

The row this produces is described in `../tree/gap.md`. This page is the
producing side.

## The container

    gaps = Gaps()
    len(gaps)        # how many rows
    list(gaps)       # the rows, in the order recorded

One per document. `manifest_core` takes it and writes `list(gaps)` as the
manifest's `gaps` key.

## Naming where

    unit("slide", 14)                      -> {"kind": "slide", "number": 14}
    unit("sheet", 3, "FY26 Actuals")       -> kind, number and name
    unit("document")                       -> kind alone

`kind` is the format's own noun, because an aggregator across mixed documents
groups on it without knowing which tool wrote which tree.

## The two recorders

    gaps.record(where, obj, access, error, scope="shape")
    gaps.declare(where, obj, access, detail, scope="shape")

`record` is a library refusing an access nobody could have enumerated in
advance; it takes the exception and stores its type and message.

`declare` is an omission the tool intends, recorded so the count stays
honest; `error` in the row is null and `detail` carries the reason.

`scope` says how much was lost — a shape, a slide, the document. Both return
the row they appended, so a caller that needs to roll one back can hold it.

## The family's two declared omissions

Use these rather than spelling the access yourself. A vocabulary written out
five times is a vocabulary that drifts, and consumers filter on `access`.

    gaps.uninterpreted(where, name, detail)   # access: "interpretation"
    gaps.unextracted(where, name, detail)     # access: "extraction"

`uninterpreted` means the bytes are in the tree and nothing read them: call it
for every image, attachment and embedded object you write out. `unextracted`
means the object is in the document and its bytes are not in the tree at all.
A later pass can act on the first and can do nothing with the second, which is
why they are different accesses and not different sentences.

Two more accesses have a fixed spelling and no helper; pass them to
`declare` or `record` as written. `reconciliation` is a rebuilt text that
disagrees with the count its source showed, or that nothing measured.
`redaction` is text matching an operator's pattern, replaced before the
tree was written. `../tree/gap.md` has all four.

Skip `uninterpreted` for an image whose text you read into a unit: its
content is in the tree.

Do not call `uninterpreted` for a table written as CSV. The cells are in the
tree; that is the content, transposed.

## Probing instead of guarding

    value = gaps.probe(where, shape, "text_frame.text")
    if value is not ABSENT:
        ...

`probe` walks a dotted attribute path off a library object and records a row
when the walk raises. The path being a string is not decoration: a string
cannot carry logic belonging to this repository, so the helper is
structurally incapable of swallowing a defect in the tool. The same string
becomes the `access` field, so the record cannot drift out of step with what
was attempted.

    value = gaps.probe_call(where, "slide.shapes[4]", lambda: shapes[4])

The escape hatch for an access a dotted path cannot spell: indexing,
iteration, a call. The thunk holds library reads and nothing else, and every
use is read on that basis.

## ABSENT is not None

`ABSENT` is what a probe returns when the library refused. `None` is what a
library returns when it read the document and found nothing there. The
difference is the whole point, and it is why a fallback value is never
written to a tree: a value recovered by falling back cannot be told from one
that was read.

`ABSENT` is falsy, so `if not value` covers both, and `value is ABSENT` is
the test when they must be told apart.

## Naming the object

`name_of(obj, given=None)` is what the recorders use: the caller's name if
given, then the object's `name` or `title`, then its type name. Pass a name
whenever you have one — a gap row whose `object` reads `Shape` helps nobody.
