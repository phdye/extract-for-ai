"""pdf-extract and the pictures a PDF holds, against the bar.

Driven through the wrapper.  The documents are hand-built and committed
under `test/fixture/pdf/`, with what each holds in `expected.json`;
`make.py` beside them is how they were made.  The `--ocr` cases run
Tesseract, which the screencast cases need too: a host without it fails
here rather than skipping.

The bar:

  Drawings.  A page that draws vector content is rendered, and each drawing
  on it is written as PNG and as SVG, the SVG well formed and carrying the
  drawing's labels as text.  A page-sized background is not a drawing.  A
  page of text or a scan is not rendered.  With --no-render nothing is
  rendered and each page's drawings are an extraction row.  A page past the
  pixel ceiling is a rendering row, not an allocation.  The same document
  renders to the same bytes twice.

  Rows.  Each PNG the tree carries is an interpretation row; an SVG is not,
  being the drawing transposed, as a CSV is a table.

  Context.  Every picture has a bundle under `context/` that its record
  names by digest; a drawing's bundle holds its labels, its caption and
  the text around it.  Every record not written is owed.

  OCR.  Off by default, and Tesseract is then not needed.  With --ocr a
  page with no text layer is read, its text marked as OCR in the body and
  the manifest, its lines under `ocr/`, and its scan no longer an
  interpretation row.  A missing Tesseract is exit 3.  A degraded scan is
  a recognition row at the default floor, and a clean one is not; a scan
  too faint for its ink to be measured says so in its row.  A scanned
  drawing is not read, keeps its row, and the label pass finds every
  label the page reader skipped.

  Options.  A resolution outside 1 to 600 is a usage error.
"""

import hashlib
import json
import os
import shutil
import xml.etree.ElementTree as ET

import pytest

import entry

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, 'fixture', 'pdf')
TOOL = 'pdf-extract'
SVG = '{http://www.w3.org/2000/svg}'

with open(os.path.join(FIXTURES, 'expected.json'), encoding='utf-8') as _h:
    EXPECTED = json.load(_h)

if not shutil.which('tesseract'):
    raise RuntimeError('tesseract is not on PATH.  The --ocr cases run it; '
                       'see doc/design/tool/pdf.md.')

pytestmark = pytest.mark.skipif(not entry.available(TOOL),
                                reason='the extractor is not in this tree')


def extract(tmpdir, name, *arguments):
    """(code, stdout, stderr, tree) for one fixture."""
    path = os.path.join(str(tmpdir), name + '.pdf')
    shutil.copyfile(os.path.join(FIXTURES, name + '.pdf'), path)
    code, out, err = entry.invoke(TOOL, list(arguments) + [path])
    return code, out, err, os.path.join(str(tmpdir), name)


def manifest_of(tree):
    with open(os.path.join(tree, 'manifest.json'), encoding='utf-8') as h:
        return json.load(h)


def rows(manifest, access):
    return [r for r in manifest['gaps'] if r['access'] == access]


def text_of(tree, *parts):
    with open(os.path.join(tree, *parts), encoding='utf-8') as handle:
        return handle.read()


def digest(tree, *parts):
    with open(os.path.join(tree, *parts), 'rb') as handle:
        return hashlib.sha256(handle.read()).hexdigest()


@pytest.fixture(scope='module')
def pixels(tmpdir_factory):
    return extract(tmpdir_factory.mktemp('pixels'), 'pixels')


@pytest.fixture(scope='module')
def read(tmpdir_factory):
    return extract(tmpdir_factory.mktemp('ocr'), 'pixels', '--ocr')


@pytest.fixture(scope='module')
def degraded(tmpdir_factory):
    return extract(tmpdir_factory.mktemp('degraded'), 'degraded', '--ocr')


@pytest.fixture(scope='module')
def drawn(tmpdir_factory):
    return extract(tmpdir_factory.mktemp('drawn'), 'drawn-scan', '--ocr')


# --- drawings ---------------------------------------------------------------

def test_a_page_that_draws_is_rendered_with_its_drawing(pixels):
    code, _, err, tree = pixels
    assert code == 0, err
    manifest = manifest_of(tree)
    pages = {p['number']: p for p in manifest['pages']}
    assert [n for n, p in sorted(pages.items()) if p['rendered']] == \
        EXPECTED['pixels']['drawn_pages']
    assert pages[2]['figures'] == EXPECTED['pixels']['figures']
    assert pages[1]['figures'] == 0, 'text alone is not a drawing'
    assert pages[3]['figures'] == 0, 'a scan is not a drawing'
    assert manifest['document']['pages_rendered'] == 1
    assert manifest['document']['render'] == {'enabled': True, 'dpi': 150}
    names = sorted(a['asset'] for a in manifest['assets'])
    assert names == ['002-fig-01.png', '002-fig-01.svg', '002-page.png',
                     '003-img-01.png', '004-img-01.png'], names
    for name in names:
        assert name in pages[int(name[:3])]['assets']
    with open(os.path.join(tree, 'asset', '002-page.png'), 'rb') as handle:
        assert handle.read(8) == b'\x89PNG\r\n\x1a\n'


def test_the_drawing_is_svg_with_its_labels_as_text(pixels):
    tree = pixels[3]
    root = ET.fromstring(text_of(tree, 'asset', '002-fig-01.svg'))
    texts = [t.text for t in root.iter(SVG + 'text')]
    assert sorted(texts) == sorted(EXPECTED['pixels']['labels']), texts
    assert len(list(root.iter(SVG + 'path'))) >= 15
    record = [a for a in manifest_of(tree)['assets']
              if a['asset'] == '002-fig-01.svg'][0]
    assert record['kind'] == 'vector'
    assert record['labels'] == len(EXPECTED['pixels']['labels'])
    assert record['sha256'] == digest(tree, 'asset', '002-fig-01.svg')


def test_every_png_is_a_row_and_the_svg_is_not(pixels):
    manifest = manifest_of(pixels[3])
    found = sorted(r['object'] for r in rows(manifest, 'interpretation'))
    assert found == ['002-fig-01.png', '002-page.png', '003-img-01.png',
                     '004-img-01.png'], found


def test_the_page_links_the_png_and_the_svg(pixels):
    page = text_of(pixels[3], 'page', '002.md')
    assert '](../asset/002-fig-01.png)' in page
    assert '](../asset/002-fig-01.svg)' in page
    assert '](../asset/002-page.png)' in page
    body = text_of(pixels[3], 'document.md')
    assert '](asset/002-fig-01.svg)' in body


def test_rendering_off_leaves_the_drawings_as_a_row(tmpdir):
    code, _, err, tree = extract(tmpdir, 'pixels', '--no-render')
    assert code == 0, err
    manifest = manifest_of(tree)
    assert [a['asset'] for a in manifest['assets']] == \
        ['003-img-01.png', '004-img-01.png']
    found = rows(manifest, 'extraction')
    assert [(r['unit'], r['object']) for r in found] == \
        [({'kind': 'page', 'number': 2}, 'drawings')]
    assert manifest['document']['render']['enabled'] is False


def test_a_page_past_the_pixel_ceiling_is_a_row(tmpdir):
    code, _, err, tree = extract(tmpdir, 'huge')
    assert code == 0, err
    manifest = manifest_of(tree)
    found = rows(manifest, 'rendering')
    assert len(found) == 1, manifest['gaps']
    assert found[0]['kind'] == 'declared'
    assert 'ceiling' in found[0]['detail']
    assert manifest['assets'] == []


def test_the_same_document_renders_to_the_same_bytes(pixels, tmpdir):
    """The description record is keyed on the digest.  A rendering that
    moved by a byte between runs would orphan every description."""
    code, _, err, again = extract(tmpdir, 'pixels')
    assert code == 0, err
    first = {a['asset']: a['sha256'] for a in manifest_of(pixels[3])['assets']}
    second = {a['asset']: a['sha256'] for a in manifest_of(again)['assets']}
    assert first == second


def test_the_resolution_can_be_set(tmpdir):
    code, _, err, tree = extract(tmpdir, 'pixels', '--render-dpi', '72')
    assert code == 0, err
    with open(os.path.join(tree, 'asset', '002-page.png'), 'rb') as handle:
        head = handle.read(24)
    width = int.from_bytes(head[16:20], 'big')
    height = int.from_bytes(head[20:24], 'big')
    assert (width, height) == (612, 792)


@pytest.mark.parametrize('value', ['0', '601', 'fine'])
def test_a_resolution_out_of_range_is_a_usage_error(tmpdir, value):
    code, _, err, _ = extract(tmpdir, 'pixels', '--render-dpi', value)
    assert code == 2, err


# --- context ----------------------------------------------------------------

def bundle_of(tree, manifest, asset):
    record = [r for r in manifest['descriptions'].values()
              if r['asset'] == asset][0]
    pointer = record['context']
    assert pointer['sha256'] == digest(tree, pointer['path'])
    return record, json.loads(text_of(tree, pointer['path']))


def test_every_picture_has_a_bundle_its_record_names(pixels):
    tree = pixels[3]
    manifest = manifest_of(tree)
    images = [a for a in manifest['assets'] if a['kind'] == 'image']
    assert sorted(manifest['descriptions']) == \
        sorted(a['sha256'] for a in images)
    for image in images:
        record, bundle = bundle_of(tree, manifest, image['asset'])
        assert record['state'] == 'never_attempted'
        assert bundle['sha256'] == image['sha256']
        assert bundle['unit'] == {'kind': 'page', 'number': image['page']}
    assert sorted(manifest['descriptions_owed']) == \
        sorted(manifest['descriptions'])
    assert sorted(os.listdir(os.path.join(tree, 'context'))) == sorted(
        os.path.splitext(a['asset'])[0] + '.json' for a in images)


def test_a_drawings_bundle_holds_its_labels_caption_and_surroundings(pixels):
    tree = pixels[3]
    _, bundle = bundle_of(tree, manifest_of(tree), '002-fig-01.png')
    assert bundle['role'] == 'figure'
    assert sorted(bundle['labels']) == sorted(EXPECTED['pixels']['labels'])
    assert bundle['caption'] == EXPECTED['pixels']['caption']
    assert 'Process flow' in bundle['before']
    assert any('Rejected records' in line for line in bundle['after'])
    left, bottom, right, top = bundle['box']
    assert left < right and bottom < top
    assert bundle['render_dpi'] == 150


def test_an_embedded_images_bundle_holds_its_pages_text(pixels):
    tree = pixels[3]
    _, bundle = bundle_of(tree, manifest_of(tree), '004-img-01.png')
    assert bundle['role'] == 'embedded'
    assert any('Figure 2' in line for line in bundle['before'])


# --- OCR --------------------------------------------------------------------

def test_without_ocr_a_scan_is_a_page_without_text(pixels):
    manifest = manifest_of(pixels[3])
    page = manifest['pages'][2]
    assert page['text_source'] is None
    assert 'ocr' not in page
    assert 'ocr' not in manifest['document']
    assert manifest['document']['pages_read_by_ocr'] == 0
    assert not os.path.exists(os.path.join(pixels[3], 'ocr'))


def test_ocr_reads_a_scan_and_says_so(read):
    code, _, err, tree = read
    assert code == 0, err
    manifest = manifest_of(tree)
    page = manifest['pages'][2]
    assert page['text_source'] == 'ocr'
    assert page['ocr']['read'] is True, page['ocr']
    assert page['ocr']['render_dpi'] == 300
    assert page['ocr']['evidence'] == 'ocr/page-003.json'
    evidence = json.loads(text_of(tree, 'ocr', 'page-003.json'))
    assert evidence['lines']
    text = text_of(tree, 'page', '003.md')
    for word in EXPECTED['pixels']['scan_words']:
        assert word in text
    assert 'read by OCR' in text
    assert manifest['document']['pages_read_by_ocr'] == 1
    assert manifest['document']['pages_without_text'] == 1
    assert manifest['document']['ocr']['language'] == 'eng'
    assert [p['text_source'] for p in manifest['pages']] == \
        ['file', 'file', 'ocr', 'file']


def test_a_scan_ocr_read_is_not_an_interpretation_row(read):
    manifest = manifest_of(read[3])
    found = sorted(r['object'] for r in rows(manifest, 'interpretation'))
    assert '003-img-01.png' not in found
    assert '004-img-01.png' in found
    scan = [a for a in manifest['assets'] if a['asset'] == '003-img-01.png']
    assert scan[0]['read'] is True


def test_degraded_text_is_a_recognition_row_and_clean_text_is_not(
        degraded, read):
    """Criterion 4: the same typeset page, degraded until Tesseract still
    reads most of its words but doubts them, writes a recognition row at
    the default floor; the clean scan writes none."""
    code, _, err, tree = degraded
    assert code == 0, err
    manifest = manifest_of(tree)
    found = rows(manifest, 'recognition')
    assert len(found) == 1 and found[0]['kind'] == 'declared', found
    assert 'confidence' in found[0]['detail']
    page = manifest['pages'][0]
    assert page['text_source'] == 'ocr'
    assert page['ocr']['confidence'] < manifest['document']['ocr']['floor']
    text = text_of(tree, 'page', '001.md')
    for word in EXPECTED['degraded']['scan_words']:
        assert word in text
    assert rows(manifest_of(read[3]), 'recognition') == []


def test_a_scan_too_faint_to_measure_says_so(degraded):
    """The degraded scan's ink sits within the reader's ink delta of its
    background, so its coverage cannot be measured: its asset is neither
    read nor unread, and its row says what was read from it and that the
    rest is unknown."""
    manifest = manifest_of(degraded[3])
    page = manifest['pages'][0]
    assert page['ocr']['coverage'] is None
    scan = [a for a in manifest['assets'] if a['asset'] == '001-img-01.png']
    assert scan[0]['read'] is None
    found = [r for r in rows(manifest, 'interpretation')
             if r['object'] == '001-img-01.png']
    assert len(found) == 1
    assert 'too faint' in found[0]['detail']
    assert '%d lines' % page['ocr']['lines'] in found[0]['detail']


def test_a_scanned_diagrams_labels_are_found_by_the_label_pass(drawn):
    """Criterion 9: a scanned drawing is mostly lines, so the page reader
    covers little of its ink and the page is not read; the label pass
    then finds every label the page reader skipped, and the page's
    markdown lists them apart from its text."""
    code, _, err, tree = drawn
    assert code == 0, err
    manifest = manifest_of(tree)
    page = manifest['pages'][0]
    assert page['text_source'] == 'ocr'
    assert page['ocr']['read'] is False
    assert page['ocr']['coverage'] < 0.5
    assert EXPECTED['drawn-scan']['heading'] in text_of(tree, 'page',
                                                         '001.md')
    evidence = json.loads(text_of(tree, 'ocr', 'page-001.json'))
    labels = [w['text'] for w in evidence['labels']]
    for label in EXPECTED['drawn-scan']['labels']:
        assert label in labels, labels
        assert '`%s`' % label in text_of(tree, 'page', '001.md')
    assert page['ocr']['labels'] == len(labels)
    scan = [a for a in manifest['assets'] if a['asset'] == '001-img-01.png']
    assert scan[0]['read'] is False
    assert [r['object'] for r in rows(manifest, 'interpretation')] == \
        ['001-img-01.png']


def test_ocr_without_tesseract_exits_3(tmpdir):
    code, _, err, _ = extract(tmpdir, 'pixels', '--ocr', '--tesseract',
                              os.path.join(str(tmpdir), 'no-tesseract'))
    assert code == 3, err
    assert 'Tesseract' in err


def test_tesseract_is_not_needed_without_ocr(tmpdir):
    code, _, err, _ = extract(tmpdir, 'pixels', '--tesseract',
                              os.path.join(str(tmpdir), 'no-tesseract'))
    assert code == 0, err


def test_strict_sees_the_pictures(tmpdir):
    code, _, err, _ = extract(tmpdir, 'pixels', '--strict')
    assert code == 5, err
