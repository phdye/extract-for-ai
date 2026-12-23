# Writing a tree and its manifest

Read when: you are producing output that has to conform to the family's
format.

Layer 1 of `common`. The rules these enforce are in `../tree/manifest.md`.

## Starting the tree

    common.prepare_destination(destination, marker, prog, version, force,
                               console, body="document.md", legacy=(),
                               noun="document")

Refuses a symbolic link outright. Refuses an existing directory that carries
neither `marker` nor any name in `legacy`, unless `force`. Otherwise deletes
what is there, creates the directory, and writes the marker as its first
file.

`legacy` names markers a previous name of this tool wrote; a tree carrying
one is yours to replace and is replaced with the current marker, so the old
name leaves on the first run rather than lingering.

Raises `SourceError` for every refusal, so the caller reports and moves to
the next document.

## Starting the manifest

    manifest = common.manifest_core(prog, version, source, native, gaps,
                                    body=None, libraries=())
    manifest.update({"deck": {...}, "slides": [...], "assets": [...]})
    common.write_json(os.path.join(destination, "manifest.json"), manifest)

`manifest_core` returns `format_version`, `generator` and `source`, plus
`gaps` when `gaps` is not None. A tool cannot omit one of the four without
going out of its way, because there is no other way to begin a manifest —
which is the point, and what turns the format from a rule into a property.

`native` is the tuple of extensions this tool reads without conversion; it is
what decides `source.converted`, unless the keyword `converted` is passed. A
tool that chose its reader from the bytes passes it, since a workbook named
`.xls` that is really a zip was not converted. `source_record` takes the
same keyword.

`office_container(source, noun, streams)` reads the first bytes and returns
`"ooxml"` for a zip, `"legacy"` for a compound file holding one of
`streams`, and None for anything else. It raises `SourceError` with exit 4
for a compound file holding `EncryptedPackage`, and for one holding none of
`streams`. `compound_names(path)` is the directory reader under it.

`libraries` names the third-party packages whose versions to record. Pass
them. A gap belongs to the release that refused an access, not to the format,
and a manifest without this cannot attribute one.

Passing `gaps=None` omits the key, and that is not a convenience: a tool that
records nothing must not publish an empty array, because an empty array says
"nothing was lost" and absence says "unknown". Do not reach for it in new
code.

## The pieces underneath

    common.generator(prog, version, body=None, libraries=())
    common.source_record(source, native_extensions)
    common.marker_text(prog, version, body, noun="document")

Each stays public and independently callable, for a tool that does not fit
the shared flow. `manifest_core` composes the first two; `prepare_destination`
uses the third.

`source_record` takes the basename and never the path. A path is relative to
wherever the tool ran and resolves against nothing in the tree.

## Writing files

    common.write_json(path, payload)     # indent 2, ensure_ascii False, \n
    common.write_text(path, text)        # utf-8, newline="\n"

Both write LF regardless of platform, which keeps a tree byte-identical
across two runs on different hosts and keeps it out of trouble in version
control. Use them rather than `open` directly.

## Converting a legacy binary

    common.soffice_convert(source, destination, extension, soffice, console,
                           prog, timeout=None)

One implementation for the three tools that convert, because the three things
that make it safe are easy to get right once and easy to omit in a copy.

The binary is validated here rather than by the caller: a named converter
that is not there is a missing converter, which is exit 3, and without the
check the call raises `FileNotFoundError` and reaches the caller as exit 1,
sending a reader looking for a defect in the document.

The conversion runs against a profile directory of its own, which is a hazard
on its own account and also the documented reason a headless conversion
misbehaves while the invoking user has LibreOffice open. The staging
directory is a context manager and the converted file is moved out before the
block exits, so no copy of the source's contents outlives the run.

Raises `SourceError` with `EXIT_CONVERT` on a missing binary, a failed
conversion, or a timeout.

## Pictures a later pass will describe

    common.description_record(asset, context=None)
    common.write_context(destination, asset, bundle)  -> {path, sha256}
    common.write_evidence(destination, name, payload) -> "ocr/<name>.json"
    common.descriptions_owed(descriptions, coverage)  -> [digest, ...]

`description_record` returns a record in its never-attempted state with every
field a describer fills present and null. `write_context` writes
`context/<asset stem>.json` and returns the pointer the record carries;
`write_evidence` writes one region's OCR lines under `ocr/`. Both refuse a
name that is not one file with `ValueError`. `descriptions_owed` takes the
`descriptions` map and a digest-to-coverage map and returns the digests not
written: unmeasured first, then lowest coverage, then by asset name.

Nothing here fills a record. Decision 0004: a description enters the tree
from outside the run. `test_descriptions.py` holds these to that contract.

## The format version

    common.FORMAT_VERSION

Advance it when a reader written against the previous version would be
wrong, and not when a field is added that such a reader ignores. It belongs
to the family: advancing it for one tool advances it for all seven, which is
the alternative to seven numbers over one contract and a reader working out
which governs the field in front of it.
