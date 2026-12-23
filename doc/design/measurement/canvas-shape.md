# Measurement: how a canvas page carries its content

Taken 2026-09-17 on the designated host, for the question
`doc/proposal/html-extract.md` turns on: how the reader for the canvas page
a hosted site builder serves finds the page's content. Two candidates
survived on argument. One is the pair of patterns a fetch script already
used over these same pages; the other decodes the structure the page
serves. Which of them sees what a page holds is a fact about the pages, so
both were run over all of them.

The pages were private: a handful of saved pages of one team site, part of
a private document corpus. This page records the candidates, the verdict
words and what they settle, and none of the figures the pages yielded.

## What was run

`canvas-shape.py`, over the saved pages: a table-of-contents page and its
children, saved as served, each close to a megabyte.

    candidate A   find every `innerHTML` and `titleHTML` value in the raw
                  file, escaped once or twice, and unescape what matched
    candidate B   take the argument of
                  `spClientSidePageContext=JSON.parse('...')` as a
                  JavaScript string, read that as JSON, and read
                  `page.Content.CanvasContent1` inside it as JSON again,
                  which is a list of controls

The script numbers pages in name order and never names one.

## What came back

    verdict structured_decode=all-pages
    verdict pattern_reader_text=close-to-structured
    verdict pattern_reader_links=kept
    verdict text_part_headings=h3-and-below
    verdict controls_listed_in_position_order=all
    verdict context_names_its_own_page=all
    verdict web_parts_beside_text=present
    verdict web_parts_carry_content_in_the_file=yes

The web parts found beside the text were of several kinds: banners, a hero,
a document library, a people list, charts and a countdown timer.

## What it settles

Both candidates find the text parts, and find them whole: the word counts
agree to within the few words of tile titles that A picks up on one page,
and every hyperlink survives either way. On text alone there is nothing to
choose.

The web parts decide it.

A large share of the controls on these pages are web parts, and candidate A
cannot see one of them. It returns strings with no control around them, so
it cannot say that a document library stands where three lines of text were
found, which is the defect the proposal exists to end. The fetch script
needed a third pattern for that one kind. Candidate B returns each control
with its kind, its properties and the text and links the server rendered
for it, words and links that are in the saved bytes and that A never
reports. Some of those links are the tiles of the table-of-contents page,
the page's own navigation to its children.

B also gives "present and undecodable" a meaning, since each of its three
steps either succeeds or names the error that stopped it. A has one failure
mode, no matches, which is also what a page with no canvas looks like.

Three smaller facts came with it. The text parts use `h3` for their
headings and no other level, so a rule that splits sections at `h1` or `h2`
would make each page one section. The controls are listed in the order of
their `position` on every page, so the list can be read as it stands and
sorted only as a guard. The decoded context names the page's own
server-relative path, at `spPageContextInfo.serverRequestPath`.

Candidate B, at tier 1 "correctness" of the decision ladder: a reader that
cannot enumerate the controls cannot be made to declare the ones it does
not read.

## To run it again

    canvas-shape.py DIRECTORY

or with `CANVAS_SHAPE_PAGES` naming the directory. One is required. The row
in `test/spike-regen.tsv` is `SKIP`: the pages belong to the site they were
saved from and cannot be tracked here, so no rerun in this repository can
defend the verdicts. The script is beside this page for anyone holding such
pages.

## Not verified

A handful of pages, one tenant, one day. Nothing here says the shape holds
for a classic page, for a page served to an anonymous visitor, or for a
later release of the site builder; the reader has to treat a page without
the context as ordinary markup and a context it cannot decode as a loss to
record.

`context_names_its_own_page` matches the saved file's name against the
context, so it holds only where a page was saved under its own name.

The verdicts were not recomputed by a second method.
