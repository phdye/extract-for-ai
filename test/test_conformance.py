"""Every tool against one model.

`doc/design/Tree-Format.md` says what a manifest carries.  Until this
module existed, that was prose: six tools agreed where someone had
remembered and drifted where nobody had looked, and the drift was found by
accident during an unrelated consolidation.

The point of the module is that non-conformance is a printed list rather
than a discovery.  A tool that does not meet the model yet is marked
`xfail(strict=True)` with its reason, so the suite stays green and the list
stays visible -- and when that tool starts conforming, the strict marker
fails and the exemption has to be removed in the commit that earns it.  An
exemption that can rot is how `gaps` went missing from three tools in the
first place.

The fixture for each format is the one its own module already builds.  Six
new fixtures would be six new things to keep true.
"""

import json
import os
import re
import sys
import urllib.parse

import pytest

import entry

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, 'bin')
sys.path.insert(0, HERE)

import test_extractors as shared                              # noqa: E402
import test_docx_extract as docx_cases                        # noqa: E402
import test_pptx_extract as pptx_cases                        # noqa: E402
import test_xlsx_extract as xlsx_cases                        # noqa: E402
import test_screencast_extract as screencast_cases            # noqa: E402


# --- one document per format, built by the module that owns the format -----

def a_pdf(tmpdir):
    path = shared.a_pdf(tmpdir)
    return path, os.path.join(str(tmpdir), 'doc'), {}


def a_msg(tmpdir):
    path, tree, environment = shared.a_stubbed_msg(
        tmpdir, {'body': 'text', 'attachments': []})
    return path, tree, environment


def an_accdb(tmpdir):
    # The stub keys its objects by name, so this is a mapping and not a
    # list.  A clean database: one readable table, nothing blocked.
    path, tree, environment = shared.a_stubbed_accdb(
        tmpdir, {'People': {'kind': 'TABLE', 'columns': ['id', 'name'],
                            'rows': [[1, 'Ada']]}})
    return path, tree, environment


def a_screencast(tmpdir):
    path, environment = screencast_cases.a_recording(tmpdir, 'agreed')
    return path, os.path.join(str(tmpdir), 'agreed'), environment


def a_pptx(tmpdir):
    path = pptx_cases.a_deck(tmpdir)
    return path, os.path.join(str(tmpdir), 'deck'), {}


def a_docx(tmpdir):
    path = docx_cases.a_docx(tmpdir, docx_cases.PROSE)
    return path, os.path.join(str(tmpdir), 'sample'), {}


def an_xlsx(tmpdir):
    path = xlsx_cases.workbook(tmpdir)
    return path, os.path.join(str(tmpdir), 'book'), {}


# A tool, the fixture that feeds it, and why it does not meet the model yet.
# The reason is not decoration: it is what a later reader needs in order to
# tell an exemption that is still true from one nobody removed.
#
# The column is empty as of 2026-09-11.  It stays because the next format
# added to the family will arrive not meeting the model, and this is where
# it says so with a date on it rather than quietly failing somebody's build.
TOOLS = (
    ('pdf-extract', a_pdf, None),
    ('pptx-extract', a_pptx, None),
    ('xlsx-extract', an_xlsx, None),
    ('docx-extract', a_docx, None),
    ('msg-extract', a_msg, None),
    ('accdb-extract', an_accdb, None),
    ('screencast-extract', a_screencast, None),
)

CONFORMING = [(name, build) for name, build, why in TOOLS if why is None]
EVERY = [
    pytest.param(name, build,
                 marks=([] if why is None
                        else [pytest.mark.xfail(strict=True, reason=why)]))
    for name, build, why in TOOLS
]

pytestmark = pytest.mark.skipif(
    not all(entry.available(name)
            for name, _, _ in TOOLS),
    reason='the extractors are not in this tree')


def extracted(tool, build, tmpdir):
    source, tree, environment = build(tmpdir)
    code, _, err = shared.run(tool, source, env=environment)
    assert code == 0, err
    return tree


def manifest_of(tree):
    with open(os.path.join(tree, 'manifest.json'), encoding='utf-8') as handle:
        return json.load(handle)


# --- the four keys ----------------------------------------------------------

@pytest.mark.parametrize('tool,build', CONFORMING)
def test_the_three_settled_keys_are_present(tool, build, tmpdir):
    manifest = manifest_of(extracted(tool, build, tmpdir))
    assert isinstance(manifest.get('format_version'), int)
    assert isinstance(manifest.get('generator'), dict)
    assert isinstance(manifest.get('source'), dict)


@pytest.mark.parametrize('tool,build', EVERY)
def test_the_manifest_carries_a_gaps_array(tool, build, tmpdir):
    """The fourth key.  Absence means unknown, never zero, and since
    2026-09-11 it is a defect rather than a permitted variation."""
    manifest = manifest_of(extracted(tool, build, tmpdir))
    assert isinstance(manifest.get('gaps'), list), sorted(manifest)


@pytest.mark.parametrize('tool,build', EVERY)
def test_a_clean_run_leaves_the_gaps_array_empty(tool, build, tmpdir):
    manifest = manifest_of(extracted(tool, build, tmpdir))
    assert manifest.get('gaps') == []


@pytest.mark.parametrize('tool,build', CONFORMING)
def test_the_generator_names_the_tool_its_version_and_the_body(
        tool, build, tmpdir):
    generator = manifest_of(extracted(tool, build, tmpdir))['generator']
    assert generator.get('name') == tool
    assert generator.get('version')
    assert generator.get('generated')
    assert generator.get('body')


@pytest.mark.parametrize('tool,build', CONFORMING)
def test_the_source_names_a_filename_and_never_a_path(tool, build, tmpdir):
    source = manifest_of(extracted(tool, build, tmpdir))['source']
    assert source.get('filename') == os.path.basename(source['filename'])
    assert 'path' not in source
    assert len(source.get('sha256', '')) == 64
    assert isinstance(source.get('size_bytes'), int)
    assert isinstance(source.get('converted'), bool)


# --- what a unit costs to read ---------------------------------------------

# The format block is the dictionary named for the tree's own noun, and the
# noun is the stem of the body the generator names: `document.md` and
# `document`, `deck.md` and `deck`, `workbook.md` and `workbook`.  Derived
# from the manifest rather than tabled here, so a format added later is
# covered the day it lands rather than the day somebody remembers this list.


def unit_entries(manifest):
    """Every entry that names a markdown file of its own, wherever a tool
    files them.  Four tools keep one array, `accdb-extract` keeps two and
    `screencast-extract` three, and none of that is this module's business:
    a unit is an entry with a `markdown` key."""
    for key, value in sorted(manifest.items()):
        if not isinstance(value, list):
            continue
        for entry in value:
            if isinstance(entry, dict) and entry.get('markdown'):
                yield entry


def format_block(manifest):
    noun = os.path.splitext(manifest['generator']['body'])[0]
    block = manifest.get(noun)
    assert isinstance(block, dict), (noun, sorted(manifest))
    return block


@pytest.mark.parametrize('tool,build', CONFORMING)
def test_every_unit_entry_says_how_long_its_file_is(tool, build, tmpdir):
    """Criterion 8 of `one-command.md`.  A retrieval layer deciding what to
    pull into a context window wants the size from the manifest rather than
    by opening every file, which is the repository's whole stated purpose;
    `pdf-extract` and `msg-extract` recorded a nearby number, the length of
    the text they had extracted, and the other five recorded nothing."""
    tree = extracted(tool, build, tmpdir)
    for entry in unit_entries(manifest_of(tree)):
        path = os.path.join(tree, entry['markdown'])
        with open(path, encoding='utf-8') as handle:
            written = len(handle.read())
        assert entry.get('characters') == written, entry['markdown']


@pytest.mark.parametrize('tool,build', CONFORMING)
def test_the_format_block_sums_its_units(tool, build, tmpdir):
    """So a reader budgeting for the whole document and one budgeting per
    unit are reading the same number.  A tool whose tree has no unit array
    -- `msg-extract` has one file and no parts -- counts the body, which is
    the same rule with one unit."""
    tree = extracted(tool, build, tmpdir)
    manifest = manifest_of(tree)
    units = list(unit_entries(manifest))
    if units:
        expected = sum(e['characters'] for e in units)
    else:
        body = os.path.join(tree, manifest['generator']['body'])
        with open(body, encoding='utf-8') as handle:
            expected = len(handle.read())
    assert format_block(manifest).get('characters') == expected


# --- the gap row ------------------------------------------------------------

ROW = ('unit', 'object', 'access', 'error', 'detail', 'scope', 'kind')


@pytest.mark.parametrize('tool,build', CONFORMING)
def test_every_gap_row_carries_the_shared_fields(tool, build, tmpdir):
    """Vacuous on a clean document and not therefore pointless: it is what
    stops a tool inventing its own row the day it records one."""
    for row in manifest_of(extracted(tool, build, tmpdir))['gaps']:
        assert set(ROW) <= set(row), sorted(row)
        assert row['kind'] in ('declared', 'unintended')


# --- the tree around the manifest -------------------------------------------

@pytest.mark.parametrize('tool,build', CONFORMING)
def test_the_marker_names_its_tool_and_the_body(tool, build, tmpdir):
    tree = extracted(tool, build, tmpdir)
    marker = os.path.join(tree, '.' + tool)
    assert os.path.isfile(marker), sorted(os.listdir(tree))
    with open(marker, encoding='utf-8') as handle:
        text = handle.read()
    assert tool in text
    body = [l for l in text.splitlines() if l.startswith('body: ')]
    assert body, text
    assert os.path.isfile(os.path.join(tree, body[0][len('body: '):]))


@pytest.mark.parametrize('tool,build', CONFORMING)
def test_the_marker_and_the_manifest_name_the_same_body(tool, build, tmpdir):
    tree = extracted(tool, build, tmpdir)
    with open(os.path.join(tree, '.' + tool), encoding='utf-8') as handle:
        marker = handle.read()
    named = [l for l in marker.splitlines() if l.startswith('body: ')][0]
    assert manifest_of(tree)['generator']['body'] == named[len('body: '):]


# --- the assets the tree carries --------------------------------------------

# The clean-document fixtures above deliberately carry nothing a tool has to
# leave unread, and an extracted image is exactly that, so most of them write
# no assets at all.  A vacuous case here would have passed on the day the
# defect was measured, which is the failure this module exists to prevent.
# So this one test brings its own documents -- still built by the module that
# owns each format -- each chosen to put at least one file in `asset/`.
#
# `msg-extract` is absent: its attachments live under `attachment/` and it
# writes no asset array at all.

def a_pdf_with_an_image(tmpdir):
    path = shared.a_pdf(tmpdir, pages=1,
                        xobjects=[(shared.IMAGE, shared.PIXELS)])
    return path, os.path.join(str(tmpdir), 'doc'), {}


def a_deck_with_a_picture(tmpdir):
    path = pptx_cases.a_deck_with_a_picture(tmpdir, 'a diagram')
    return path, os.path.join(str(tmpdir), 'deck'), {}


def a_docx_with_a_picture(tmpdir):
    path = docx_cases.a_docx(tmpdir, [('heading', 'Pictures'),
                                      ('picture', 'a diagram')])
    return path, os.path.join(str(tmpdir), 'sample'), {}


CARRYING_ASSETS = (
    ('pdf-extract', a_pdf_with_an_image),
    ('pptx-extract', a_deck_with_a_picture),
    ('docx-extract', a_docx_with_a_picture),
    ('xlsx-extract', an_xlsx),
    ('accdb-extract', an_accdb),
    ('screencast-extract', a_screencast),
)

LINK = re.compile(r'\]\(([^)\s]+)\)')


def linked_files(tree):
    """Every path the tree's markdown links to, resolved against the file
    that links it.  Resolution is the point: the same link cannot serve both
    copies of the text, since the body sits at the root and a unit file one
    directory down, and the wrong one is silent -- it resolves to a file that
    is not there and the reader concludes nothing was extracted.  A check
    that only looked for the filename would pass a tree whose links all point
    nowhere, which is what `pptx-extract` wrote until 2026-09-13."""
    found = set()
    for base, _, names in os.walk(tree):
        for name in names:
            if not name.endswith('.md'):
                continue
            with open(os.path.join(base, name), encoding='utf-8') as handle:
                text = handle.read()
            for target in LINK.findall(text):
                if '://' in target:
                    continue
                target = urllib.parse.unquote(target.split('#')[0])
                found.add(os.path.normpath(os.path.join(base, target)))
    return found


@pytest.mark.parametrize('tool,build', CARRYING_ASSETS)
def test_every_asset_is_reachable_from_the_body(tool, build, tmpdir):
    """A file under `asset/` is named by the markdown for the unit it came
    from.  Named only in the manifest, it is reachable only by a reader who
    opens the manifest, and the tree's contract is that the body is the
    document and the unit files are its parts -- one reading strategy, not
    one per tool.  Measured on 2026-09-13: a 39-page PDF wrote 74 images and
    linked none of them."""
    tree = extracted(tool, build, tmpdir)
    assets = os.path.join(tree, 'asset')
    written = sorted(os.listdir(assets)) if os.path.isdir(assets) else []
    assert written, 'the fixture no longer exercises this test'
    linked = linked_files(tree)
    orphans = [name for name in written
               if os.path.normpath(os.path.join(assets, name)) not in linked]
    assert not orphans, orphans
