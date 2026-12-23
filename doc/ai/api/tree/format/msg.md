# The msg block

Read when: you are parsing a manifest whose `generator.name` is
`msg-extract`.

Body file `message.md`. No unit directory: a message is not split. No
`assets` array either; attachments are their own.

The tree is named for the message subject rather than the filename. It is the
one place a tool derives the tree name from content, because a folder saved
out of a mailbox holds files whose names differ only in a timestamp.

## `message`

    subject           the subject line, or empty
    date              the sent date as the library gave it
    message_id        the internet message id, or empty
    body_form         plain, html or none
    characters        the length of the body that was taken
    thread            the quoted-depth measurement
    parties           sender and recipients; emptied under --redact
    attachment_count  how many the message carried

`body_form` is the field to check before quoting anything. `plain` is what
the sender typed. `html` means there was no plain body and the markup was
flattened to get text, so emphasis, tables and links are gone even though the
words are there; that is recorded as a gap row too. `none` means nothing was
readable — including the case where the only body was RTF, which this tool
does not read at all.

`thread` carries the quoted depth. A reply holds the whole conversation
beneath it, so a hundred messages in a thread hold the first message a
hundred times. Nothing is deduplicated, because removing it would be a
judgement about what the reader may see; counting it is a fact, and it is
enough to sort originals from echoes.

## `attachments`

    attachment       the name on disk, under attachment/
    declared_name    the name the message gave it
    nested_message   whether the attachment is itself a message
    bytes            its size
    written          false when --no-attachments, or when the write failed

The two names differ when Windows would not take the declared one — a
reserved device name, a name that is only dots, a name carrying separators,
or no name at all. The declared name is kept here whatever the name on disk
becomes.

A nested message is written as a file and not descended into. A message
inside a message inside a message is one attachment, not a tree.

## Redaction

`--redact` empties `parties` in the manifest. The sender and recipients stay
in `message.md`, where they are the message rather than metadata about it.
