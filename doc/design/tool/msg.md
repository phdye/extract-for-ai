# msg-extract

## What this format hides

A `.msg` is an OLE compound file holding MAPI properties, which is to say a
mail message stored as a small database rather than as a document. The body
may exist as plain text, as HTML, as RTF, or as none of those; the parties
are property streams rather than a header block; and an attachment may itself
be a message, arbitrarily deep.

The part that matters most for a reader is the one nothing else preserves:
the conversation underneath. A reply carries the message it replies to, which
carries the one before it, and a naive extraction makes a four-line answer
look like a forty-line document. The quoted depth is counted rather than
removed, because removing it is a judgement about what the reader wants and
counting it is a fact.

## What the library refuses, and which refusals become gaps

`extract-msg` hands back attachments in more than one shape, and one of them
is neither bytes nor a nested message. That case used to be a bare
`continue`: the attachment was simply not in the tree and nothing said so.

Rows are written for:

- an attachment the library returns in a shape this tool cannot write
- an attachment whose write failed, with the exception
- a body that survives only as HTML, whose markup was flattened to get text —
  emphasis, tables and links are gone, and that is a loss even though the
  words are there
- a message with no body in any form
- an `htmlBody` access that raised
- every attachment it does write out, declared as carried but not read

The last one lands in `gaps` although attachments have an array of their own.
Which array the bytes went to is a fact about this format; what a reader
counting unread content wants is one place to look.

## The tree, and this format's block

    message.md           the message, its headers, the parties
    attachment/*         each attachment under a safe name
    manifest.json

`message` carries the subject, the date, the message id, the body form
(`plain`, `html` or `none`), the character count, the quoted depth, the
parties and the attachment count.

## Where it departs from the common contract

**The tree is named for the subject, not the file.** A folder saved out of a
mailbox holds messages whose filenames differ only in a timestamp, and the
subject is what a reader would look for. This is the one place a tool derives
the tree name from content rather than from the filename, and it is
deliberate.

There is no `assets` array. An attachment is a part of the message rather
than something extracted from one, so attachments are their own array with
their declared name beside the name on disk.

`--attachments` and `--headers` both default on.

## The bar

Tree shape, marker, manifest fields, exit codes, reseed idempotency, and one
case per attachment name Windows will not take: a reserved device name with
an extension and without, a name that is only dots, a name carrying
separators, and an absent name. The declared name is kept in the manifest
whatever the name on disk becomes.

The fixtures replace `extract_msg` with a stand-in on `PYTHONPATH`, because a
`.msg` cannot be assembled from the standard library. Everything above the
library is the shipped article.

## Not verified

RTF bodies are not read at all. A message whose only body is RTF is recorded
as having no body in any form, which is true of what this tool can read and
not of what the file holds.

Nested messages are written as files and not descended into; a message inside
a message inside a message is one attachment, not a tree.
