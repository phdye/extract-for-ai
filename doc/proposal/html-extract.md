# An eighth tool: html-extract

Author: Philip Dye
Date: 2026-09-17, rewritten the same day on review
Status: draft 2026-09-17, awaiting acceptance
Measured on: the designated host; `doc/design/measurement/canvas-shape.md`

A saved web page should be extracted by `html-extract`, an eighth tool in
this family, with two readers behind one writer: one for ordinary markup,
and one for the canvas page that a hosted site builder serves, whose content
is not in its markup at all. What such a page shows and its file does not
contain becomes gap rows, which is the reason to build a tool and not borrow
a converter.

## Context

Picture a saved copy of a website: an invented intranet site,
`example-intranet`, saved page by page as `.html` files, with the files
behind one page's document library saved beside them. The binaries among
those files go through `docx-extract` or `xlsx-extract`; they need nothing
new. The pages have no tool.

Some of those pages are canvas pages. A canvas page is large, and the words
a reader came for are not in its markup: the page serves its content as JSON
inside a JavaScript string inside a script block. Whatever saved the copy
then has to dig the text out itself, by pattern, and write it beside the
HTML. That puts the reading logic for a whole family of documents inside one
fetch script, and what it writes is not a tree: no marker, no manifest, no
digest, so nothing downstream can verify or classify it.

Text dug out that way is lossy in ways nobody chose. A converter that strips
tags drops every hyperlink. A page whose substance is a document library
comes out as a few lines, which reads as a page with nothing on it, when its
contents are the files in a named library.

Web pages are not peculiar to one site. Any page saved for reference raises
the same need; most of them are plain markup.

## Goals

1. One saved HTML file becomes one tree that keeps the whole contract in
   `doc/design/Tree-Format.md`.
2. Everything the page displays and the file does not contain is a gap row
   a consumer can filter on, by the fixed accesses. Silence about a web part
   is a defect.
3. Everything the file does contain reaches the tree: text, headings, lists,
   tables; links as links.
4. A fetch script keeps fetching and stops reading.

## Non-goals

**Fetching, signing in, crawling.** The tool reads a file that exists. No
tool in this family opens a socket; this one will be tempted more than
most: a remote image is named, never fetched.

**Running scripts, or applying stylesheets.** Content that arrives by
script at view time is a gap row. Text a stylesheet would hide is in the
file and is in the body; the tool reads markup, not a rendering.

**Picking out the main content.** Navigation, headers and footers are kept,
in order, labeled. A heuristic that drops the chrome drops a footer's
contact details on the page where they were the point; it does so
silently.

**Web archives and saved-page folders.** `.mhtml` is a different container
and would be a different reader. The `_files/` directory a browser writes
beside a complete save is not read; its images become the same rows as any
other image the file only points at.

**Anything named for one organization or product owner.** `AGENTS.md` rules
it out, so the tool is `html-extract` with a reader for the canvas shape
inside it.

## The design

### Shape

    <slug>/
        .html-extract     body: page.md
        manifest.json
        page.md           the whole page, in reading order
        section/NNN.md    the same text, split at headings
        asset/            what the file itself carries

Input is one `.html` or `.htm` file. The console script, the extra and the
module are `html-extract`, `extract-for-ai[html]` and
`extract_for_ai.html_extract`, by the naming rule. The option set is the
common one; nothing is added.

The format block is `page`; the unit array is `sections`:

    page.title        from <title>, or the canvas's title area
    page.reader       markup, or canvas
    page.path         the server-relative path, where a canvas context
                      states it
    page.url          from <link rel="canonical"> or og:url, where stated
    page.base         from <base href>, where stated
    page.encoding     what the bytes were decoded as, and what said so
    page.controls     canvas only: a count per kind of control
    sections[]        number, title, level, landmark, markdown, assets
    external_links[]  section, text, url: docx-extract's key and shape

`source` stays a filename, a digest and a size. Where a page came from is
recorded only as far as the file says so itself, which is what `page.path`,
`page.url` and `page.base` are.

### Choosing the reader

A file carrying the canvas page-context assignment, the marker named in
`doc/design/measurement/canvas-shape.md`, is read as a canvas. Anything else
is markup. The markup of a canvas page is never read as content, since it is
the application shell around the content and would produce a confident tree
of menus.

### The canvas reader

The shape is the one the measurement page records. The argument of the
page-context call is unescaped as a JavaScript string and read as JSON; the
canvas content inside it is read as JSON again and is the list of controls,
in position order on every page measured. The list is sorted by position
anyway.

A text part's HTML goes through the same fragment converter the markup
reader uses, so a link in a text part is a link in the body.

Every other web part is handled by one rule with no list of kinds behind
it. The text and links the server rendered for it are written into the body
beneath a line naming the part's kind. Its own data is written whole to
`asset/NNN-<kind>-KK.json`, kind `data`, linked from the body, because a
chart's points and a countdown's date are in the file and nowhere else.
Then the rows:

| what the part is | row |
|---|---|
| document library, or list | `extraction`, declared: names the library or list URL; its items are not in the file |
| any part naming images | `extraction`, declared, one per image URL |
| any part the tool has no renderer for | `interpretation`, declared: names the JSON asset; its properties are in the tree and nothing read them |

For example, an invented landing page whose banner part shows three tiles,
"Handbook", "Calendar" and "Contacts", each a link to a child page, comes out
as three tile titles and three links: the page's navigation to its children,
which a tag-stripping converter never held.

Where the context is present and a step fails, the failure is one row
through `Gaps.record`, `unit("document")`, access naming the step, scope
`document`, with the exception. The body holds the title and says the
canvas could not be read. The run exits 0, or 5 under `--strict`. A page is
not discarded for one refusal; that is the family's rule.

### The markup reader

The standard library's `html.parser`, driven as an event stream, with the
implied end tags HTML allows (`p`, `li`, `td`, `tr`, `dt`, `dd`, `option`)
closed by the reader.

Dropped whole: `script`, `style`, `template`, comments. Kept: everything
else, `noscript` included, since a page that fills itself by script shows
its `noscript` text to exactly the kind of reader this tool is.

Headings become headings. Every heading of any level opens a section, its
level recorded in the section's entry; whatever precedes the first is
section 000, as in `docx-extract`. A page with no heading is one section.
Each section's entry records the landmark it sat in, `main`, `nav`,
`header`, `footer`, `aside` or none, from the element or its `role`, so a
reader can pass over the chrome without the tool having judged what chrome
is.

A link is written `[text](href)` with the `href` as the file has it, and
recorded in `external_links`. A relative one stays relative; `page.base`
and `page.url` are there for whoever resolves it.

A table is a markdown table in the text and a CSV under `asset/`, kind
`data`, as `docx-extract` writes them. A table inside a cell is rendered
after the row that held it.

An image with a `data:` source is decoded into `asset/`, linked from both
the body and its section, and carries an `interpretation` row. An inline
`svg` is written as it stands, kind `vector`, and carries none. Any other
image keeps its `![alt](src)` in the text, with an `extraction` row
naming the source. `iframe`, `video`, `audio`, `object` and `embed` get the
same row.

The bytes are decoded by a byte-order mark, else by the `meta` charset in
the first 1,024 bytes, else as UTF-8. Replacement characters in the result
are a recorded gap, scope `document`, naming the encoding tried.

Exit 4 is for a file that is not HTML whatever its name: one with a NUL
byte in its first 8,192, or with no element at all.

### What strict means here

A page holding a document library exits 5 under `--strict` by
construction, as a document holding one undescribed photograph does. That
is the flag doing what `Tree-Format.md` says it does.

## Decisions, with the tier that settled each

Tiers are those of the decision ladder.

1. The canvas is decoded as structure, not matched by pattern. Both were
   run over every page measured, `doc/design/measurement/canvas-shape.md`.
   They find the same text in text parts and the same links. The pattern
   reader sees none of the other web parts. Tier 1 "correctness".
2. Body `page.md`, unit `section/`, block `page`. `document` is taken
   twice already. Tier 7 "default": the format's own noun, as the other
   seven chose.
3. Sections split at every heading. `docx-extract` splits at Heading 1
   alone, which suits a long document. The text parts measured use a single
   lower heading level and nothing else, so any rule naming a level makes
   each such page one section; a page is short enough that a section per
   heading costs a few small files. Tier 1 "correctness" for the pages
   measured; the level in each entry keeps the hierarchy.
4. `format_version` stays 1. `Tree-Format.md`: it advances when a reader of
   the previous version would be wrong; a new tool's block is a key such a
   reader ignores. A citation, not a decision.
5. An undecodable canvas is a gap and not exit 4. The accepted
   `gaps-not-aborts.md`: a refusal costs what it refused. Exit 4 keeps its
   meaning, a file that will not parse as what it claims to be.
6. The parser is `html.parser`. The candidates were that, `html5lib`,
   `lxml`, and either behind `beautifulsoup4`. All four can be made correct
   for text, links and tables in reading order, given the implied end tags.
   None separates at tier 2 "reliability" or tier 3 "robustness": none
   raises on malformed input; the tool executes nothing. Tier 4
   "battle-tested, proportionate and auditable": the standard library's
   parser is what `beautifulsoup4` itself falls back to, adds no pin to
   carry and nothing to install, and is a file anyone can read. The choice
   is internal; one requirements line reverses it, so it is settled by the
   malformed-input cases under Verification and not by a measurement of its
   own; should they fail, `html5lib` is next, being pure Python; the change
   is a dated addendum here.
7. Chrome is kept and labeled. Tier 1 "correctness": dropping can lose
   content and keeping cannot.
8. Fixtures are written by a script in an `html` directory under
   `test/fixture/`, as the
   recordings are; no third party's page is committed to a repository
   that ships. The shape they imitate is pinned by the measurement page.
   Tier 1 "correctness", on licensing.

## Alternatives considered

**Leave the reading in the fetch script.** Its output cannot be verified
by anything downstream; the next site saved copies the code.

**Hand-write manifests for the saved pages.** A hand-built tree is what the
determinism requirement guards against; it does not survive a second
save.

**An HTML-to-markdown converter in place of the tool.** It answers the
markup reader and knows nothing of a canvas, of gap rows, or of the tree.
As a component of the markup reader it would be a pinned dependency doing
what a small reader over `html.parser` does, with its own opinions about
tables and links to be argued with.

**Render the page in a headless browser.** It would see what a person
sees. It needs a browser on PATH, runs whatever the page ships, and for a
canvas page needs the signed-in session the fetch script had. Out of scale
with a family whose tools read files.

**Name the tool for the site builder.** Most saved pages are not that
product's; `AGENTS.md` forbids the name.

## Cross-cutting

### Compatibility

A new tool with a new block. Nothing existing changes. The count of tools in
`Tree-Format.md`, `Architecture.md`, `AGENTS.md` and `README.md` moves from
seven to eight.

### Dependencies

None. The wrapper's requirements file in `bin/` exists, empty of pins, so
the wrapper's stamp logic has a file to compare.

### Migration

For whoever saves a copy of a website with a script of their own, after the
release that carries this tool: the script drops its own HTML-to-text
reading and its text output, keeps whatever it needs to fetch a library's
files, and writes each page's bytes as served. A script that decodes with
replacement and re-encodes makes the digest a tree records a digest of a
rewritten file.

### Idempotency

Nothing reads a clock but `generator.generated`. Assets are numbered in
document order.

### Security

The tool parses hostile input by definition. It executes nothing, fetches
nothing, and writes only under the tree, with asset names made by
`slugify` from kinds and counters, never from the page.

### What adding a tool owes

From `doc/ai/api/python/new-tool.md` and what the seventh tool touched: the
module; an `html-extract` wrapper in `bin/` and its requirements file; the
script entry and the extra in `pyproject.toml`; `MANIFEST.in`; an `html.md`
design page in `doc/design/tool/` and its line in
`test_design_docs.REQUIRED`; an `html.md` page in each of `doc/ai/cli/tool/`
and `doc/ai/api/tree/format/`, with regenerated route tables; a fixture
and a row in the conformance and command-line contract cases; the import
table in `test_recording.py` if an edge is added; a decision record; the
changelog, under 1.3.0 if that is still unreleased when this lands and 1.4.0
otherwise.

## Verification criteria

1. `test_conformance.py` holds `html-extract` to the four-key core against
   a fixture of its own, beside the other seven; every file under
   `asset/` resolves from some markdown in the tree.
2. A canvas fixture with two text parts, a document-library part and a part
   of a kind the tool has never heard of yields: both texts in order, every
   `href` as a markdown link and in `external_links`; one `extraction` row
   naming the library; one `interpretation` row naming a JSON asset that
   exists and is linked; `page.reader` `canvas`; `page.controls` counting
   four.
3. That fixture exits 5 under `--strict` and 0 without. A canvas fixture of
   text parts alone exits 0 under `--strict`.
4. A canvas fixture whose inner JSON is truncated yields a tree with one
   `unintended` row of scope `document` naming the step, with exit 0.
5. A markup fixture yields a section per heading with its level and its
   landmark recorded; a table as markdown and as CSV; a `data:` image in
   `asset/` with its row; a remote image, an `iframe` and a `video` as
   `extraction` rows; no `script`, `style` or comment text anywhere in the
   tree.
6. Malformed markup, each as a case: unclosed `p`, `li` and `td`;
   misnested inline tags; `</` inside a script string; an entity with no
   semicolon; a `meta` charset that disagrees with a byte-order mark. The
   text comes out in source order with nothing from a script in it.
7. A file with a NUL byte exits 4. A `.pdf` renamed `.html` exits 4. A
   `.txt` exits 2.
8. Two runs over each fixture produce identical trees,
   `generator.generated` set aside, as the existing idempotency cases
   compare them.
9. `python3 -m pytest test -q` against the wrappers and the console-entry
   run against the installed distribution are green on the designated host.
10. `test_design_docs.py` and `test_ai_docs.py` pass with the new pages
    present.
11. Over real saved canvas pages, the tree holds no fewer words than a
    tag-stripping converter's output and every hyperlink the page carries,
    and a page holding a document library carries its `extraction` row.

## Implementation plan

1. The canvas reader against synthesized fixtures, criteria 2 to 4. The
   least understood part goes first.
2. The markup reader and the fragment converter they share, criteria 5
   to 7.
3. The tree, the manifest, conformance and idempotency, criteria 1 and 8.
4. The documents and the counts of eight, criterion 10, in the same commits
   as the code they describe.
5. The release, then criterion 11 over real saved pages.

## Open questions

None needs the operator. Where plain-text files from a saved site are filed
is a question for whatever collection holds the trees, not for this tool.

## Not verified

The canvas shape rests on a handful of pages from one site on one day; the
measurement page says what that does not cover. Nothing here has met an
older, server-control page from the same kind of site builder. The design
treats one as markup, which for such a page may be mostly chrome.

## Decision log

2026-09-17. First draft, committed as it stood. It described the fetch
script's reader as decoding JSON, which it does not; listed fewer kinds of
web part than the pages hold; set "reproduces the fetch script's text" as a
bar when that text has no links; and left the format block, the parser, the
asset rules and exit 4 unstated.

2026-09-17. Rewritten on review, with the measurement. The measurement
corrected the rewrite in turn: a first version split sections at the two
top heading levels on the strength of one page's text; the text parts use a
lower level.
