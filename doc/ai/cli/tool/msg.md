# msg-extract

Read when: you are running msg-extract on an Outlook message, or want what it
alone does: headers, bodies, attachments.

Shared behavior is in `../option.md`.

    msg-extract [options] <message>...

    reads      .msg
    writes     <slug>/ with message.md, attachment/*, manifest.json
    marker     .msg-extract
    env        MSG_EXTRACT_
    extra      pip install "extract-for-ai[msg]"
    json key   results
    config     .msg-extract.toml and the rest in ../config.md

## Its own options

    --attachments           write attachments to attachment/  [default]
    --no-attachments        index them in the manifest only
    --headers               keep the full internet header block  [default]
    --no-headers            drop it; the manifest still names the parties
    --source                keep a copy of the message as source.msg
    --no-source             do not  [default]

## The tree is named for the subject

This is the one tool that derives the tree name from content rather than
from the filename, and it is deliberate. A folder saved out of a mailbox
holds messages whose filenames differ only in a timestamp, and the subject is
what a reader would look for.

## No unit directory, and no assets array

A message is not split into units, so there is no `section/` equivalent. And
an attachment is a part of the message rather than something extracted from
one, so attachments are their own array with the declared name beside the
name on disk, and there is no `assets` key at all.

## The body exists in up to three forms

Plain, HTML, RTF, or none. The plain body is preferred, because it is what
the sender typed; the HTML one is taken only when there is no plain body, and
`message.body_form` records which was used so a reader knows whether markup
was flattened underneath. Taking HTML is itself a gap row: emphasis, tables
and links are gone even though the words are there.

RTF bodies are not read at all. A message whose only body is RTF is recorded
as having no body in any form, which is true of what this tool can read and
not of what the file holds.

## A thread is not a message

A reply carries the whole conversation quoted beneath it, so a hundred
messages in a thread hold the first message a hundred times. Nothing is
deduplicated — that would be the tool deciding what a reader may see — but
the quoted depth is measured and recorded, which is enough to sort originals
from echoes.

## Attachment names

One saved under a name Windows will not take, or under no name at all, is
written by index rather than skipped. The declared name is kept in the
manifest whatever the name on disk becomes.

An attachment may itself be a message. Outlook nests them; a nested message
is written as a file and not descended into.

## Gaps you will see

An attachment the library returns in a shape this tool cannot write. An
attachment whose write failed, with the exception. An HTML-only body. A
message with no body in any form. Every attachment it does write, declared
`interpretation` — which lands in `gaps` although attachments have an array
of their own, because a reader counting unread content wants one place to
look.
