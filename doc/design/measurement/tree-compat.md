# Measurement: what 1.3.0 changed in a tree 1.2.0 wrote

Taken 2026-09-17 on the designated host, for the last clause of
verification criterion 5 of
`doc/proposal/reading-pixels-and-describing-them.md`: that without
`--ocr` the tree is "identical to today's apart from the new assets". The
landing left that clause unverified. Whether it holds is a fact about two
programs over one document, so both were run and their trees compared.

## What was run

`tree-compat/measure.sh` takes the package as it was at the 1.2.0 release,
the commit `OLD_REF` names, with `git archive`, and
runs its `pdf-extract` and the checkout's over `test/fixture/pdf/pixels.pdf`
-- a text page, a vector diagram with labels and a caption, a scanned page
and a photograph with a caption -- in the same interpreter with the same
pinned libraries, with an empty configuration file so that no operator
setting reaches either. `tree_compat.py` then compares the two trees:

- every file the old tree has must be in the new one;
- every file added must be a rendered page or figure under `asset/`, a
  bundle under `context/`, or evidence under `ocr/`;
- every markdown file must match line for line once the lines that link
  a new asset, and blank lines, are set aside;
- every key the old manifest had must hold its value in the new one,
  entries that name a new asset set aside, and the keys the new one adds
  are listed rather than faulted;
- the marker must match but for the version it names;
- every other file must match byte for byte.

## What came back

    q15_files_removed=none
    q15_files_added=only the new assets, context and ocr
    q15_common_files=identical
    q15_tree=compatible

Nine files in the old tree, sixteen in the new: three assets for the
diagram page (its rendering, its figure as PNG and as SVG) and a bundle
for each of the four pictures. All nine common files identical under the
rules above. The manifest keys 1.3.0 added: `descriptions` and
`descriptions_owed`, which the PDF tree did not have before; per page
`rendered`, `figures` and `text_source`; per asset `role`, `read` and
`sha256`; and `document.render`, `pages_rendered`, `figures` and
`pages_read_by_ocr`. The one line of the old tree that changed is the
warning on stderr, which is not in the tree.

## What it settles

Criterion 5's last clause, recorded in the proposal's decision log. The
comparison is not a case in the suite: a permanent fixture of a 1.2.0
tree would fail the next time the body's text extraction improves, which
is not what the criterion asks; the rerun asks it of the release before
the change, whenever it is asked.

## To run it again

`tree-compat/measure.sh`, with an interpreter, a log directory and
`OLD_REF` in the environment. It seeds its own venv with the pins
`bin/pdf-extract` uses, needs a clone that holds the 1.2.0 release for the
old ref, and writes
`tree-compat/results-<date>.txt`. Each verdict line of the committed
transcript was reproduced by a second run.

## Not verified

One document. A PDF with features `pixels.pdf` lacks -- forms, links,
attachments, encryption, outlines -- was not compared, and the body's
handling of those is the same code in both versions only by inspection.
