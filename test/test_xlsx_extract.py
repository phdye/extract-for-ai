"""xlsx-extract, against the bar set before any of these were written.

The tool is exercised through its wrapper rather than imported.  The
subprocess boundary is not a concession: the wrapper, the exit codes and
the tree on disk are the whole interface, and a case that imported the
module would check none of them while passing on a tool whose wrapper,
option parsing or output tree was broken.

The bar:

  Faithfulness.  Every sheet in, every sheet out, in workbook order, with the
  numbering stable whether or not a sheet is empty or hidden.  A cell's value
  and its formula are separate facts and both survive.  A formula with no
  cached result says so rather than rendering as an empty cell.

  Merged spans.  The value reaches every cell of the span, and the count of
  cells filled that way is recorded, so the tree never implies the source
  held a value in each of them.

  Extent.  Trailing rows and columns that carry formatting but no value are
  not rendered.  A workbook styled to the bottom of the sheet must not
  produce ten thousand empty markdown rows.

  Headers.  The row that heads the grid is found, not assumed.  When no row
  qualifies the whole grid is still rendered, with no row promoted.

  Escaping.  A pipe or a newline inside a cell does not break the table.

  Large sheets.  A sheet of more data rows than --sample-over says renders
  in its unit as the header, five rows, a line saying how many rows there
  are and where, and a profile of every column.  The body, the sheet's JSON
  and its CSV still hold every row, and nothing is a gap.  The counts and
  the order of the profile are functions of the cells, so two runs agree.

  Idempotence.  A second run over the same workbook replaces the tree and
  produces the same bytes, the manifest's generation timestamp excepted.  A
  directory the tool did not write is refused unless --force says otherwise.

  Interface.  --help and --version exit 0, a usage error exits 2, and an
  unparseable workbook exits 4.

  Gaps.  Whatever the tool could not read is a row in the manifest naming
  the sheet it was lost from, and the manifest carries the array whether or
  not anything was lost, so absent means unknown rather than none.  A gap
  costs the access, never the workbook: the run still exits 0.  --strict is
  what turns a recorded gap into exit 5, and nothing else does.

  Litter.  A run leaves nothing outside its output tree.  Converting a
  legacy .xls writes a full copy of the workbook's contents somewhere, and
  that somewhere is gone by the time the tool exits.
"""

import json
import os
import re
import shutil
import struct
import subprocess
import zipfile
import zlib

import pytest

import entry

# Imported, not importorskip'd.  openpyxl writes the workbook fixtures below
# and is pinned in test/suite.requirements.txt; where it is absent this
# module cannot run, and skipping would take fifty-five cases out of the run
# while leaving the run reporting success.  A broken environment should say
# so at collection.
import openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = 'xlsx-extract'

pytestmark = pytest.mark.skipif(
    not entry.available(TOOL), reason='xlsx-extract is not available')


def run(*arguments, **keywords):
    """The wrapper, with its output captured.  Returns (code, out, err).

    `env` names variables to set for the run, on top of this process's own;
    the temp-directory cases need the tool to make its scratch space
    somewhere they can inspect afterwards.
    """
    return entry.invoke(TOOL, arguments, keywords.get('env'))


def workbook(tmpdir, name='book.xlsx', build=None):
    """A fixture workbook on disk, shaped by `build(wb)`."""
    book = openpyxl.Workbook()
    if build is not None:
        build(book)
    path = os.path.join(str(tmpdir), name)
    book.save(path)
    return path


def extract(tmpdir, build=None, name='book.xlsx', *arguments):
    path = workbook(tmpdir, name, build)
    code, out, err = run(*(list(arguments) + [path]))
    assert code == 0, err
    tree = os.path.join(str(tmpdir),
                        os.path.splitext(name)[0].lower().replace('.', '-'))
    return tree


def read(tree, *parts):
    with open(os.path.join(tree, *parts), encoding='utf-8') as handle:
        return handle.read()


def manifest_of(tree):
    return json.loads(read(tree, 'manifest.json'))


def grid(book):
    sheet = book.active
    sheet.title = 'Master'
    sheet['A1'] = 'Application'
    sheet['B1'] = 'Interface'
    sheet['A2'] = 'WMS'
    sheet['B2'] = 'Nightly parcel feed'


# --- the interface ---------------------------------------------------------

def test_help_exits_zero():
    code, out, _ = run('--help')
    assert code == 0
    assert 'Usage:' in out


def test_version_exits_zero():
    code, out, _ = run('--version')
    assert code == 0
    assert out.strip().startswith('xlsx-extract ')


def test_no_workbook_is_a_usage_error():
    assert run()[0] == 2


def test_an_unknown_option_is_a_usage_error():
    assert run('--nonsense')[0] == 2


def test_an_output_that_is_not_a_directory_is_a_usage_error(tmpdir):
    path = workbook(tmpdir, build=grid)
    assert run('-o', os.path.join(str(tmpdir), 'nope'), path)[0] == 2


def test_a_file_that_is_not_a_workbook_fails(tmpdir):
    bad = os.path.join(str(tmpdir), 'broken.xlsx')
    with open(bad, 'w') as handle:
        handle.write('this is not a zip archive')
    code, _, err = run(bad)
    assert code == 4
    assert 'broken.xlsx' in err


def test_a_missing_file_fails(tmpdir):
    code, _, err = run(os.path.join(str(tmpdir), 'absent.xlsx'))
    assert code == 1
    assert 'no such file' in err


# --- the tree --------------------------------------------------------------

def test_the_tree_holds_what_the_usage_says(tmpdir):
    tree = extract(tmpdir, grid)
    for name in ('.xlsx-extract', 'workbook.md', 'manifest.json',
                 'source.xlsx', 'sheet', 'asset'):
        assert os.path.exists(os.path.join(tree, name)), name


def test_the_marker_names_the_tool(tmpdir):
    tree = extract(tmpdir, grid)
    assert 'xlsx-extract' in read(tree, '.xlsx-extract')


def test_every_sheet_becomes_a_file_and_a_csv(tmpdir):
    def build(book):
        grid(book)
        book.create_sheet('Second')['A1'] = 'x'
    tree = extract(tmpdir, build)
    assert sorted(os.listdir(os.path.join(tree, 'sheet'))) == [
        '001.json', '001.md', '002.json', '002.md']
    assert len(os.listdir(os.path.join(tree, 'asset'))) == 2


def test_the_manifest_carries_the_format_version(tmpdir):
    tree = extract(tmpdir, grid, 'book.xlsx')
    assert manifest_of(tree)['format_version'] == 1


def test_the_manifest_names_the_source_by_filename(tmpdir):
    """The reader matches on this; `path` is relative to the invocation."""
    tree = extract(tmpdir, grid, 'Crossref.v2.xlsx')
    source = manifest_of(tree)['source']
    assert source['filename'] == 'Crossref.v2.xlsx'
    assert 'path' not in source, sorted(source)


def test_the_manifest_carries_a_digest_of_the_source(tmpdir):
    tree = extract(tmpdir, grid)
    assert len(manifest_of(tree)['source']['sha256']) == 64


def test_the_workbook_file_holds_every_sheet(tmpdir):
    def build(book):
        grid(book)
        book.create_sheet('Second')['A1'] = 'only here'
    body = read(extract(tmpdir, build), 'workbook.md')
    assert '## Master' in body and '## Second' in body
    assert 'only here' in body


def test_a_sheet_file_stands_alone(tmpdir):
    """One sheet read on its own opens with a level-one heading, not two."""
    tree = extract(tmpdir, grid)
    assert read(tree, 'sheet', '001.md').startswith('# Master')


# --- values, formulas and types --------------------------------------------

def test_a_value_and_its_formula_are_both_kept(tmpdir):
    """openpyxl surrenders one or the other per load, never both."""
    def build(book):
        sheet = book.active
        sheet['A1'] = 'total'
        sheet['A2'] = '=SUM(B1:B9)'
    tree = extract(tmpdir, build)
    cells = json.loads(read(tree, 'sheet', '001.json'))['cells']
    assert cells[1][0]['formula'] == '=SUM(B1:B9)'


def test_a_plain_cell_carries_no_empty_keys(tmpdir):
    """Absent means default.  Carried in full, a record is three nulls and a
    copy of its own text, which came to 6.7 MB of sheet JSON on these two
    workbooks against 228 KB of source."""
    tree = extract(tmpdir, grid)
    cell = json.loads(read(tree, 'sheet', '001.json'))['cells'][0][0]
    assert list(cell) == ['text']


def test_a_value_that_differs_from_its_rendering_is_kept(tmpdir):
    """There the text is a rendering and the value is the datum.

    A date is the clearest case: rendered ISO, stored as a datetime whose own
    str() puts a space where the T belongs.  A float does not show it --
    openpyxl hands 2026.0 back as an int, so the two agree and the key goes.
    """
    import datetime
    def build(book):
        book.active['A1'] = datetime.datetime(2026, 4, 17, 11, 2)
    cell = json.loads(read(extract(tmpdir, build), 'sheet',
                           '001.json'))['cells'][0][0]
    assert cell['text'] == '2026-04-17T11:02:00'
    assert cell['value'] == '2026-04-17T11:02:00'


def test_a_formula_with_no_cached_result_says_so(tmpdir):
    """A workbook written by a library has no cache; rendering the cell as
    empty would read as missing data rather than as unevaluated."""
    def build(book):
        book.active['A1'] = '=SUM(B1:B9)'
    tree = extract(tmpdir, build)
    assert 'unevaluated' in read(tree, 'sheet', '001.md')
    assert manifest_of(tree)['workbook']['unevaluated_formulas'] == 1


def test_formulas_can_be_suppressed(tmpdir):
    def build(book):
        book.active['A1'] = '=SUM(B1:B9)'
    tree = extract(tmpdir, build, 'book.xlsx', '--no-formulas')
    assert '=SUM' not in read(tree, 'sheet', '001.md')


def test_an_integral_float_loses_its_trailing_zero(tmpdir):
    """`2026.0` for a year reads as a defect in the source."""
    def build(book):
        book.active['A1'] = 2026.0
    assert read(extract(tmpdir, build), 'asset',
                '001-sheet.csv').strip() == '2026'


def test_a_date_becomes_iso(tmpdir):
    import datetime
    def build(book):
        book.active['A1'] = datetime.datetime(2026, 4, 17, 11, 2)
    assert '2026-04-17' in read(extract(tmpdir, build), 'sheet', '001.md')


def test_a_boolean_is_a_word_not_a_number(tmpdir):
    def build(book):
        book.active['A1'] = True
    assert 'TRUE' in read(extract(tmpdir, build), 'sheet', '001.md')


# --- merged spans ----------------------------------------------------------

def test_a_merged_span_reaches_every_cell_it_covers(tmpdir):
    """The value sits in the top-left only; a row label merged down three
    rows would otherwise attach to the first row and vanish from the rest."""
    def build(book):
        sheet = book.active
        sheet['A1'] = 'Group A'
        sheet['B1'] = 'one'
        sheet['B2'] = 'two'
        sheet.merge_cells('A1:A2')
    tree = extract(tmpdir, build)
    rows = read(tree, 'asset', '001-sheet.csv').strip().split('\n')
    assert rows[0].startswith('Group A') and rows[1].startswith('Group A')


def test_filling_a_merged_span_is_counted(tmpdir):
    """So nothing pretends the source held a value in each cell."""
    def build(book):
        sheet = book.active
        sheet['A1'] = 'Group A'
        sheet['B2'] = 'two'
        sheet.merge_cells('A1:A2')
    tree = extract(tmpdir, build)
    assert manifest_of(tree)['workbook']['merged_cells_filled'] == 1
    assert 'filled from a merged span' in read(tree, 'sheet', '001.md')


def test_a_filled_cell_records_where_it_came_from(tmpdir):
    def build(book):
        sheet = book.active
        sheet['A1'] = 'Group A'
        sheet['B2'] = 'two'
        sheet.merge_cells('A1:A2')
    cells = json.loads(read(extract(tmpdir, build), 'sheet',
                            '001.json'))['cells']
    assert cells[1][0]['merged_from'] == [1, 1]


# --- extent ----------------------------------------------------------------

def test_rows_with_formatting_and_no_value_are_not_rendered(tmpdir):
    """max_row counts anything ever styled, so a sheet formatted to the
    bottom reports thousands of rows that hold nothing."""
    def build(book):
        sheet = book.active
        sheet['A1'] = 'only row'
        sheet['A500'].font = openpyxl.styles.Font(bold=True)
    tree = extract(tmpdir, build)
    assert manifest_of(tree)['sheets'][0]['rows'] == 1


def test_an_empty_sheet_keeps_its_number(tmpdir):
    """Renumbering around it would move every sheet after it."""
    def build(book):
        book.active['A1'] = 'first'
        book.create_sheet('Blank')
        book.create_sheet('Third')['A1'] = 'third'
    tree = extract(tmpdir, build)
    assert 'Empty sheet' in read(tree, 'sheet', '002.md')
    assert read(tree, 'sheet', '003.md').startswith('# Third')


# --- headers ---------------------------------------------------------------

def test_a_header_below_a_metadata_block_is_found(tmpdir):
    """Every per-application sheet in these workbooks opens with a title and
    a block of key and value rows; assuming row 1 turns the title into
    column names."""
    def build(book):
        sheet = book.active
        sheet['A1'] = 'Nightly Parcel Feed'
        sheet['A2'] = 'Group'
        sheet['B2'] = 'A - Core Inputs'
        for column, value in zip('ABC', ('Interface', 'Direction', 'Note')):
            sheet['%s3' % column] = value
        for column, value in zip('ABC', ('Feed', 'Inbound', 'files')):
            sheet['%s4' % column] = value
    tree = extract(tmpdir, build)
    assert manifest_of(tree)['sheets'][0]['header_row'] == 3
    body = read(tree, 'sheet', '001.md')
    assert '| Interface | Direction | Note |' in body


def test_a_sheet_with_no_header_still_renders_every_row(tmpdir):
    """Nothing is dropped; the search only decides where the table starts."""
    def build(book):
        sheet = book.active
        sheet['A1'] = 'lonely'
    tree = extract(tmpdir, build)
    assert manifest_of(tree)['sheets'][0]['header_row'] is None
    assert 'lonely' in read(tree, 'sheet', '001.md')


def test_rows_above_the_header_are_not_folded_into_the_grid(tmpdir):
    def build(book):
        sheet = book.active
        sheet['A1'] = 'Title of the sheet'
        for column, value in zip('ABC', ('Interface', 'Direction', 'Note')):
            sheet['%s2' % column] = value
        for column, value in zip('ABC', ('Feed', 'Inbound', 'files')):
            sheet['%s3' % column] = value
    body = read(extract(tmpdir, build), 'sheet', '001.md')
    assert body.index('Title of the sheet') < body.index('| Interface')


# --- escaping --------------------------------------------------------------

def test_a_pipe_in_a_cell_does_not_break_the_table(tmpdir):
    def build(book):
        sheet = book.active
        sheet['A1'] = 'a | b'
        sheet['B1'] = 'c'
        sheet['A2'] = 'd'
        sheet['B2'] = 'e'
    assert r'a \| b' in read(extract(tmpdir, build), 'sheet', '001.md')


def test_a_newline_in_a_cell_does_not_break_the_table(tmpdir):
    def build(book):
        sheet = book.active
        sheet['A1'] = 'one\ntwo'
        sheet['B1'] = 'c'
        sheet['A2'] = 'd'
        sheet['B2'] = 'e'
    body = read(extract(tmpdir, build), 'sheet', '001.md')
    assert 'one<br>two' in body


# --- hidden sheets ---------------------------------------------------------

def test_a_hidden_sheet_is_rendered_by_default_and_marked(tmpdir):
    def build(book):
        book.active['A1'] = 'visible'
        book.create_sheet('Working')['A1'] = 'hidden text'
        book['Working'].sheet_state = 'hidden'
    tree = extract(tmpdir, build)
    assert manifest_of(tree)['workbook']['hidden_sheets'] == 1
    assert 'hidden text' in read(tree, 'workbook.md')
    assert 'hidden sheet' in read(tree, 'sheet', '002.md')


def test_no_hidden_leaves_it_indexed_but_unrendered(tmpdir):
    def build(book):
        book.active['A1'] = 'visible'
        book.create_sheet('Working')['A1'] = 'hidden text'
        book['Working'].sheet_state = 'hidden'
    tree = extract(tmpdir, build, 'book.xlsx', '--no-hidden')
    body = read(tree, 'workbook.md')
    assert 'hidden text' not in body
    assert 'not rendered' in body
    assert len(manifest_of(tree)['sheets']) == 2


# --- reseeding -------------------------------------------------------------

def test_a_second_run_reproduces_the_tree(tmpdir):
    path = workbook(tmpdir, 'book.xlsx', grid)
    assert run(path)[0] == 0
    tree = os.path.join(str(tmpdir), 'book')
    first = read(tree, 'workbook.md')
    assert run(path)[0] == 0
    assert read(tree, 'workbook.md') == first


def test_a_second_run_does_not_leave_stale_files_behind(tmpdir):
    """The tree is reseeded, not merged into."""
    path = workbook(tmpdir, 'book.xlsx', grid)
    assert run(path)[0] == 0
    tree = os.path.join(str(tmpdir), 'book')
    litter = os.path.join(tree, 'sheet', '099.md')
    with open(litter, 'w') as handle:
        handle.write('left over from an older run')
    assert run(path)[0] == 0
    assert not os.path.exists(litter)


def test_a_directory_the_tool_did_not_write_is_refused(tmpdir):
    path = workbook(tmpdir, 'book.xlsx', grid)
    os.mkdir(os.path.join(str(tmpdir), 'book'))
    code, _, err = run(path)
    assert code == 1
    assert '--force' in err


def test_force_replaces_it(tmpdir):
    path = workbook(tmpdir, 'book.xlsx', grid)
    os.mkdir(os.path.join(str(tmpdir), 'book'))
    assert run('--force', path)[0] == 0
    assert os.path.exists(os.path.join(str(tmpdir), 'book', 'workbook.md'))


def test_a_dry_run_writes_nothing(tmpdir):
    path = workbook(tmpdir, 'book.xlsx', grid)
    assert run('--dry-run', path)[0] == 0
    assert not os.path.exists(os.path.join(str(tmpdir), 'book'))


# --- metadata --------------------------------------------------------------

def test_the_author_is_omitted_by_default(tmpdir):
    def build(book):
        grid(book)
        book.properties.creator = 'A Person'
    assert 'creator' not in manifest_of(
        extract(tmpdir, build))['workbook']['core_properties']


def test_no_redact_keeps_the_author(tmpdir):
    def build(book):
        grid(book)
        book.properties.creator = 'A Person'
    tree = extract(tmpdir, build, 'book.xlsx', '--no-redact')
    assert manifest_of(tree)['workbook']['core_properties'][
        'creator'] == 'A Person'


def test_the_modified_date_reaches_the_manifest(tmpdir):
    """The doc reader dates an extracted document from this when the text
    carries no date of its own.

    The value cannot be fixtured: openpyxl stamps `modified` with the current
    time on every save, so a workbook written here always reports now.  What
    this pins is that the field arrives, and arrives ISO-shaped, which is
    what the reader slices to ten characters.
    """
    properties = manifest_of(extract(tmpdir, grid))['workbook'][
        'core_properties']
    assert re.match(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}',
                    properties['modified'])


def test_json_reports_the_run_on_stdout(tmpdir):
    path = workbook(tmpdir, 'book.xlsx', grid)
    code, out, _ = run('--json', path)
    assert code == 0
    assert json.loads(out)['workbooks'][0]['sheets'] == 1


# --- gaps ------------------------------------------------------------------
#
# A picture is the one thing this tool reads that a library can refuse a
# single access to, so it is what the gap machinery is exercised through.
# openpyxl cannot write a picture without Pillow, and the suite's own
# requirements do not name Pillow -- the suite writes fixtures and never
# reads one, so a decoder there would buy nothing.  The parts Excel would
# write are injected with zipfile instead: the media file, the drawing, the
# drawing's relationships, and the sheet's relationship to the drawing.
# That is the whole of what the reader follows to find a picture.

SHEET_RELS = b"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relat\
ionships"><Relationship Id="rIdDrawing" Type="http://schemas.openxmlformat\
s.org/officeDocument/2006/relationships/drawing" Target="../drawings/drawi\
ng1.xml"/></Relationships>"""

DRAWING_RELS = b"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relat\
ionships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/\
officeDocument/2006/relationships/image" Target="../media/%s"/></Relations\
hips>"""

DRAWING = b"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spre\
adsheetDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/\
main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relat\
ionships"><xdr:oneCellAnchor><xdr:from><xdr:col>0</xdr:col><xdr:colOff>0</\
xdr:colOff><xdr:row>4</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from><xdr:e\
xt cx="900000" cy="900000"/><xdr:pic><xdr:nvPicPr><xdr:cNvPr id="1" name="\
Picture 1"/><xdr:cNvPicPr/></xdr:nvPicPr><xdr:blipFill><a:blip r:embed="rI\
d1"/><a:stretch><a:fillRect/></a:stretch></xdr:blipFill><xdr:spPr><a:prstG\
eom prst="rect"><a:avLst/></a:prstGeom></xdr:spPr></xdr:pic><xdr:clientDat\
a/></xdr:oneCellAnchor></xdr:wsDr>"""

CONTENT_TYPES = (
    b'<Default Extension="bmp" ContentType="image/bmp"/>'
    b'<Default Extension="png" ContentType="image/png"/>'
    b'<Override PartName="/xl/drawings/drawing1.xml" ContentType="applicat'
    b'ion/vnd.openxmlformats-officedocument.drawing+xml"/>')


def one_pixel_png():
    """A valid one-pixel PNG, assembled rather than pasted.

    A base64 blob nobody can check by eye is a fixture nobody can trust, and
    this one decides whether a case runs or skips."""
    def chunk(kind, payload):
        return (struct.pack('>I', len(payload)) + kind + payload
                + struct.pack('>I', zlib.crc32(kind + payload) & 0xffffffff))
    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(b'\x00\xff\xff\xff'))
            + chunk(b'IEND', b''))


def unreadable_bmp():
    """A BMP header promising a hundred rows above eight bytes of pixels.

    The truncation has to be this shape.  A file of noise is refused when the
    library opens it, and dropped inside the library before this tool sees a
    picture at all; a PNG or a JPEG is handed back verbatim without ever
    being decoded.  A BMP is converted on the way out, so the missing pixels
    are discovered by the one access the tool makes -- which is the failure
    the gap machinery exists to record.
    """
    header = b'BM' + struct.pack('<IHHI', 30054, 0, 0, 54)
    info = struct.pack('<IiiHHIIiiII', 40, 100, 100, 1, 24, 0, 30000,
                       2835, 2835, 0, 0)
    return header + info + b'\x00' * 8


def with_picture(path, blob, media='image1.bmp'):
    """Rewrite the workbook at `path` so its first sheet anchors `blob`."""
    original = path + '.built'
    shutil.move(path, original)
    with zipfile.ZipFile(original) as source:
        items = [(item, source.read(item.filename))
                 for item in source.infolist()]
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as target:
        for item, data in items:
            if item.filename == '[Content_Types].xml':
                data = data.replace(b'</Types>', CONTENT_TYPES + b'</Types>')
            elif item.filename == 'xl/worksheets/sheet1.xml':
                data = data.replace(
                    b'</worksheet>',
                    b'<drawing xmlns:r="http://schemas.openxmlformats.org/of'
                    b'ficeDocument/2006/relationships" r:id="rIdDrawing"/>'
                    b'</worksheet>')
            target.writestr(item.filename, data)
        target.writestr('xl/worksheets/_rels/sheet1.xml.rels', SHEET_RELS)
        target.writestr('xl/drawings/drawing1.xml', DRAWING)
        target.writestr('xl/drawings/_rels/drawing1.xml.rels',
                        DRAWING_RELS % media.encode('ascii'))
        target.writestr('xl/media/' + media, blob)
    os.remove(original)
    return path


def pictured(tmpdir, blob, media='image1.bmp', name='pictured.xlsx'):
    return with_picture(workbook(tmpdir, name, grid), blob, media)


@pytest.fixture(scope='session')
def pictures_are_read(tmpdir_factory):
    """Whether the tool's openpyxl surrenders embedded pictures at all.

    It reads them only with Pillow installed beside it.  Pillow is pinned in
    `bin/xlsx-extract.requirements.txt`, so this should answer yes on any
    correctly seeded environment and the probe is a guard rather than a
    branch anyone expects to take -- it was written when Pillow was absent
    and every picture vanished inside the library with nothing said, which
    is the defect that pinned it.

    Kept because a virtualenv can be seeded wrong, and because the cases
    below prove that a picture the tool cannot read becomes a gap: without
    this, a run where no picture ever arrived would prove exactly the same
    thing and look identical.  Asked once, by running the tool over a
    picture it should be able to read.
    """
    where = tmpdir_factory.mktemp('pictures')
    path = pictured(where, one_pixel_png(), 'image1.png', 'probe.xlsx')
    code, _, err = run(path)
    assert code == 0, err
    tree = os.path.join(str(where), 'probe')
    return any(asset['kind'] == 'image'
               for asset in manifest_of(tree)['assets'])


def needs_pictures(available):
    if not available:
        pytest.skip('openpyxl surrenders no embedded pictures in the tool\'s '
                    'environment: Pillow is pinned but not installed beside '
                    'it, so every picture is dropped inside the library '
                    'before the tool can read or fail to read one. Reseed '
                    'the virtualenv rather than accepting this skip')


def test_a_readable_picture_becomes_an_asset(pictures_are_read, tmpdir):
    """The control.  Without it, a clean gap count proves nothing: a tool
    that never found the picture also records no gap."""
    needs_pictures(pictures_are_read)
    path = pictured(tmpdir, one_pixel_png(), 'image1.png')
    assert run(path)[0] == 0
    tree = os.path.join(str(tmpdir), 'pictured')
    assert [a['asset'] for a in manifest_of(tree)['assets']
            if a['kind'] == 'image'] == ['001-img-01.png']
    rows = manifest_of(tree)['gaps']
    assert [row['access'] for row in rows] == ['interpretation']
    assert rows[0]['object'] == '001-img-01.png'
    assert rows[0]['kind'] == 'declared'


def test_strict_exits_five_on_a_workbook_holding_a_picture(
        pictures_are_read, tmpdir):
    """A picture nobody read is something the workbook said and the tree
    does not carry, which is what the flag is for."""
    needs_pictures(pictures_are_read)
    path = pictured(tmpdir, one_pixel_png(), 'image1.png')
    assert run('--strict', path)[0] == 5


def test_a_sheet_rendered_to_csv_is_not_a_gap(tmpdir):
    """Every sheet becomes a CSV asset, and the rows are the content.  If
    those counted, no workbook would ever exit 0 under --strict."""
    tree = extract(tmpdir, grid)
    assert [row for row in manifest_of(tree)['gaps']
            if row['access'] == 'interpretation'] == []


def test_a_picture_that_cannot_be_read_is_one_gap(pictures_are_read, tmpdir):
    """The reproduction for D12: before the repair this picture vanished
    with no row, no count and no message at any verbosity."""
    needs_pictures(pictures_are_read)
    path = pictured(tmpdir, unreadable_bmp())
    code, _, err = run(path)
    assert code == 0, err
    manifest = manifest_of(os.path.join(str(tmpdir), 'pictured'))
    assert len(manifest['gaps']) == 1
    gap = manifest['gaps'][0]
    assert gap['unit'] == {'kind': 'sheet', 'number': 1, 'name': 'Master'}
    assert gap['scope'] == 'shape'
    assert gap['kind'] == 'unintended'
    assert gap['access'] == 'image._data()'
    assert gap['error'] and gap['detail']
    assert manifest['workbook']['gaps'] == 1


def test_the_workbook_survives_the_picture(pictures_are_read, tmpdir):
    needs_pictures(pictures_are_read)
    path = pictured(tmpdir, unreadable_bmp())
    assert run(path)[0] == 0
    tree = os.path.join(str(tmpdir), 'pictured')
    assert 'Nightly parcel feed' in read(tree, 'workbook.md')
    assert not [a for a in manifest_of(tree)['assets']
                if a['kind'] == 'image']


def test_the_run_report_counts_the_gap(pictures_are_read, tmpdir):
    needs_pictures(pictures_are_read)
    path = pictured(tmpdir, unreadable_bmp())
    code, _, err = run(path)
    assert code == 0
    assert '1 gap' in err


def test_strict_turns_that_gap_into_exit_five(pictures_are_read, tmpdir):
    needs_pictures(pictures_are_read)
    path = pictured(tmpdir, unreadable_bmp())
    assert run('--strict', path)[0] == 5
    assert run(path)[0] == 0
    assert run('--no-strict', path)[0] == 0


def test_the_environment_can_ask_for_strict(pictures_are_read, tmpdir):
    needs_pictures(pictures_are_read)
    path = pictured(tmpdir, unreadable_bmp())
    assert run(path, env={'XLSX_EXTRACT_STRICT': '1'})[0] == 5
    assert run('--no-strict', path,
               env={'XLSX_EXTRACT_STRICT': '1'})[0] == 0


def test_a_clean_workbook_records_no_gaps(tmpdir):
    tree = extract(tmpdir, grid)
    assert manifest_of(tree)['gaps'] == []
    assert manifest_of(tree)['workbook']['gaps'] == 0


def test_strict_on_a_clean_workbook_still_exits_zero(tmpdir):
    path = workbook(tmpdir, 'book.xlsx', grid)
    assert run('--strict', path)[0] == 0


def test_the_generator_names_the_library_it_read_with(tmpdir):
    """A gap belongs to the release that refused the access, so the manifest
    says which release that was."""
    libraries = manifest_of(extract(tmpdir, grid))['generator']['libraries']
    assert re.match(r'^\d+\.\d+', libraries['openpyxl'] or '')


# --- what a run leaves behind ----------------------------------------------

def as_the_tool_sees_it(path):
    """`path` in the form the tool's own interpreter can resolve.

    The tool runs on a different interpreter from this suite -- a Windows one
    on the host this was written for, where a POSIX path from this shell
    means nothing.  The tool translates the workbook paths it is given; a
    temp directory and a --soffice binary it does not, so they are named
    here in the form it can use."""
    try:
        native = subprocess.check_output(
            ['cygpath', '-w', str(path)]).decode().strip()
    except (OSError, subprocess.CalledProcessError):
        return str(path)
    return native or str(path)


def find_soffice():
    """LibreOffice on this host, or None.

    Not on PATH on the machine this suite was written for, where it sits in
    the standard Windows installation directory, so both are looked at."""
    found = soffice_here()
    return as_the_tool_sees_it(found) if found else None


def soffice_here():
    """LibreOffice as this suite's own interpreter can start it, or None."""
    candidates = [os.environ.get('XLSX_EXTRACT_SOFFICE'),
                  shutil.which('soffice'), shutil.which('libreoffice'),
                  '/c/Program Files/LibreOffice/program/soffice.exe',
                  '/usr/bin/soffice', '/usr/bin/libreoffice']
    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            return candidate
    return None


def binary_workbook(tmpdir, name, build):
    """A genuine legacy .xls: an openpyxl workbook that LibreOffice has
    saved in the binary format.  The tool chooses its reader from the bytes,
    so a zip merely named .xls is read directly and never converted."""
    making = tmpdir.mkdir('making')
    stem = os.path.splitext(name)[0]
    source = workbook(making, stem + '.xlsx', build)
    subprocess.run(
        [soffice_here(), '--headless', '--convert-to', 'xls',
         '--outdir', as_the_tool_sees_it(making),
         as_the_tool_sees_it(source)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        timeout=300, check=True)
    path = os.path.join(str(tmpdir), name)
    shutil.move(os.path.join(str(making), stem + '.xls'), path)
    with open(path, 'rb') as handle:
        assert handle.read(4) == b'\xd0\xcf\x11\xe0'
    return path


def temp_env(directory):
    """Point the tool's temporary directory at `directory`, so that what it
    leaves there is this suite's to inspect."""
    native = as_the_tool_sees_it(directory)
    return {'TMPDIR': native, 'TEMP': native, 'TMP': native}


def staging_directories(directory):
    return [name for name in os.listdir(str(directory))
            if name.startswith('xlsx-extract-')]


def test_a_legacy_conversion_leaves_no_staging_directory(tmpdir):
    """The reproduction for D1: every .xls run left a converted copy of the
    whole workbook in the OS temp directory, and nothing ever removed it.

    The fixture is a workbook written by openpyxl and saved as a binary .xls
    by LibreOffice.  It used to be the openpyxl zip under an .xls name, which
    the extension sent to the converter; the tool reads the bytes now, and
    would read that zip directly.
    """
    binary = find_soffice()
    if binary is None:
        pytest.skip('no LibreOffice on this host to convert an .xls with')
    scratch = tmpdir.mkdir('scratch')
    path = binary_workbook(tmpdir, 'legacy.xls', grid)
    code, _, err = run('--soffice', binary, path, env=temp_env(scratch))
    assert code == 0, err
    tree = os.path.join(str(tmpdir), 'legacy')
    assert os.path.exists(os.path.join(tree, 'source.xlsx'))
    assert manifest_of(tree)['source']['converted'] is True
    assert staging_directories(scratch) == []


def test_the_converter_owns_no_directory_it_does_not_remove():
    """The same guarantee, read off the source.

    The case above needs LibreOffice, which not every host has.  This one
    needs nothing, so the defect cannot come back unnoticed on a host where
    the functional case skips.  `mkdtemp` hands back a directory and forgets
    it; the context manager is what removes it.
    """
    source = read(os.path.join(ROOT, 'src', 'extract_for_ai'),
                  'xlsx_extract.py')
    assert 'mkdtemp' not in source
    assert 'tempfile.TemporaryDirectory' in source


def test_an_unreadable_picture_is_never_silently_skipped():
    """The same, for D12: the catch that dropped a picture without a word.

    Where Pillow is absent the cases above skip, and a bare `continue` here
    would go unnoticed for as long as that lasts."""
    source = read(os.path.join(ROOT, 'src', 'extract_for_ai'),
                  'xlsx_extract.py')
    reader = source.split('def read_images(')[1].split('\ndef ')[0]
    assert 'except Exception' not in reader
    assert 'probe_call' in reader


# --- large sheets ----------------------------------------------------------
#
# A worksheet that is a dump of records is not read the way a worksheet
# somebody wrote to be read is.  One extracted on 2026-09-17 put 2,513 rows
# into a unit file of 217,147 bytes, about 54,000 tokens, and a reader who
# opened it to learn what the sheet held spent a context window on the
# subject lines of scheduled jobs.


def records(count, colours=None, notes=True):
    """A sheet of `count` rows under a header, each row naming its number.

    `r001` upward in the first column, so a case can say which rows reached
    a file without counting lines: `r006` is in the tree exactly where every
    row is.
    """
    def build(book):
        sheet = book.active
        sheet.title = 'Log'
        for column, name in zip('ABCD', ('recipient', 'colour', 'amount',
                                         'note')):
            sheet['%s1' % column] = name
        for index in range(1, count + 1):
            row = index + 1
            sheet['A%d' % row] = 'r%03d' % index
            sheet['B%d' % row] = (colours[index % len(colours)] if colours
                                  else 'blue')
            sheet['C%d' % row] = index
            if notes and index % 2:
                sheet['D%d' % row] = 'seen'
    return build


def unit_rows(text):
    """The data rows of the first table in a unit file: every table line
    under the header and its rule, up to the blank line that ends it."""
    lines = text.split('\n')
    start = next(index for index, line in enumerate(lines)
                 if line.startswith('| --- '))
    rows = []
    for line in lines[start + 1:]:
        if not line.startswith('| '):
            break
        rows.append(line)
    return rows


def test_a_sheet_over_the_threshold_shows_five_rows_and_says_so(tmpdir):
    """Criterion 1.  Fifty-one rows under the header, and the unit holds the
    header, five rows, the count and the file that has the rest."""
    tree = extract(tmpdir, records(51))
    unit = read(tree, 'sheet', '001.md')
    assert '| recipient | colour | amount | note |' in unit
    assert len(unit_rows(unit)) == 5
    assert 'r001' in unit and 'r005' in unit and 'r006' not in unit
    assert '51 rows under the header; the first 5 are shown' in unit
    assert '[001-log.csv](../asset/001-log.csv)' in unit
    assert 'workbook.md' in unit
    assert '## Columns' in unit


def test_a_sampled_sheet_keeps_every_row_in_the_tree(tmpdir):
    """Criterion 1, the other half.  Nothing leaves the tree: the body, the
    CSV and the sheet's JSON all still carry row fifty-one."""
    tree = extract(tmpdir, records(51))
    assert 'r051' in read(tree, 'workbook.md')
    csv_rows = read(tree, 'asset', '001-log.csv').strip().split('\n')
    assert len(csv_rows) == 52
    assert csv_rows[-1].startswith('r051')
    cells = json.loads(read(tree, 'sheet', '001.json'))['cells']
    assert cells[-1][0]['text'] == 'r051'


def test_the_manifest_says_how_much_of_a_sheet_the_unit_shows(tmpdir):
    """Criterion 1.  `rendered_rows` is what a reader needs to know before
    deciding whether the unit answers the question."""
    tree = extract(tmpdir, records(51))
    entry_ = manifest_of(tree)['sheets'][0]
    assert entry_['rendered_rows'] == 5
    assert entry_['rows'] == 52


def test_a_sheet_at_the_threshold_is_rendered_whole(tmpdir):
    """Criterion 2.  Fifty rows is not over fifty, and the unit is what the
    tool wrote before this option existed -- which `--sample-over 0` is, by
    criterion 3, so the two are compared byte for byte."""
    whole = read(extract(tmpdir.mkdir('at'), records(50)), 'sheet', '001.md')
    unsampled = read(extract(tmpdir.mkdir('off'), records(50), 'book.xlsx',
                             '--sample-over', '0'), 'sheet', '001.md')
    assert whole == unsampled
    assert '## Columns' not in whole
    assert len(unit_rows(whole)) == 50
    assert manifest_of(extract(tmpdir.mkdir('again'), records(50)))[
        'sheets'][0]['rendered_rows'] == 50


def trees_agree(one, other):
    """Every file of two trees, byte for byte, the generation timestamp set
    aside.  It is the only thing in a tree that is a clock."""
    def files(tree):
        found = {}
        for base, _, names in os.walk(tree):
            for name in sorted(names):
                path = os.path.join(base, name)
                with open(path, 'rb') as handle:
                    found[os.path.relpath(path, tree).replace(os.sep,
                                                              '/')] = \
                        handle.read()
        return found

    left, right = files(one), files(other)
    assert sorted(left) == sorted(right)
    for name in sorted(left):
        if name == 'manifest.json':
            continue
        assert left[name] == right[name], name
    for side in (left, right):
        side['manifest.json'] = json.loads(side['manifest.json'])
        side['manifest.json']['generator'].pop('generated', None)
    assert left['manifest.json'] == right['manifest.json']
    return left['manifest.json']


def test_sampling_can_be_turned_off_from_the_command_line(tmpdir):
    """Criterion 3.  Zero means never, and the unit holds every row again."""
    tree = extract(tmpdir, records(51), 'book.xlsx', '--sample-over', '0')
    unit = read(tree, 'sheet', '001.md')
    assert len(unit_rows(unit)) == 51
    assert '## Columns' not in unit and 'rows under the header' not in unit
    assert 'profile' not in json.loads(read(tree, 'sheet', '001.json'))
    assert manifest_of(tree)['sheets'][0]['rendered_rows'] == 51


def test_the_environment_and_the_command_line_agree_on_zero(tmpdir):
    """Criterion 3.  The three routes to the same threshold produce the same
    tree, `rendered_rows` and the timestamp aside."""
    path = workbook(tmpdir, 'book.xlsx', records(51))
    one = str(tmpdir.mkdir('cli'))
    other = str(tmpdir.mkdir('env'))
    assert run('-o', one, '--sample-over', '0', path)[0] == 0
    assert run('-o', other, path,
               env={'XLSX_EXTRACT_SAMPLE_OVER': '0'})[0] == 0
    manifest = trees_agree(os.path.join(one, 'book'),
                           os.path.join(other, 'book'))
    assert manifest['sheets'][0]['rendered_rows'] == 51


def test_a_configuration_file_can_set_the_threshold(tmpdir):
    """Criterion 3.  The key is `sample_over`, and the tree it produces is
    the tree the command line produces, `generator.generated` aside.

    The file is read from the directory the run starts in, so the workbook
    sits there too and the tree lands beside it.
    """
    where = tmpdir.mkdir('project')
    path = workbook(where, 'book.xlsx', records(51))
    with open(os.path.join(str(where), '.xlsx-extract.toml'), 'w') as handle:
        handle.write('sample_over = 0\n')
    code, _, err = entry.invoke(TOOL, [path],
                                {'XLSX_EXTRACT_CONFIG_STOP': 'depth:0'},
                                cwd=str(where))
    assert code == 0, err
    assert len(unit_rows(read(os.path.join(str(where), 'book'), 'sheet',
                              '001.md'))) == 51

    elsewhere = str(tmpdir.mkdir('cli'))
    assert run('-o', elsewhere, '--sample-over', '0', path)[0] == 0
    manifest = trees_agree(os.path.join(str(where), 'book'),
                           os.path.join(elsewhere, 'book'))
    assert manifest['sheets'][0]['rendered_rows'] == 51


def test_the_command_line_outranks_the_environment(tmpdir):
    """Criterion 3.  Command line, environment, file, default."""
    tree = extract(tmpdir, records(51), 'book.xlsx', '--sample-over', '0')
    assert len(unit_rows(read(tree, 'sheet', '001.md'))) == 51
    path = workbook(tmpdir.mkdir('beats'), 'book.xlsx', records(51))
    assert run('--sample-over', '500', path,
               env={'XLSX_EXTRACT_SAMPLE_OVER': '10'})[0] == 0
    unit = read(os.path.join(os.path.dirname(path), 'book'), 'sheet',
                '001.md')
    assert len(unit_rows(unit)) == 51


def test_the_environment_outranks_a_file(tmpdir):
    """Criterion 3, the other half of the precedence."""
    where = tmpdir.mkdir('project')
    path = workbook(where, 'book.xlsx', records(51))
    with open(os.path.join(str(where), '.xlsx-extract.toml'), 'w') as handle:
        handle.write('sample_over = 500\n')
    code, _, err = entry.invoke(TOOL, [path],
                                {'XLSX_EXTRACT_CONFIG_STOP': 'depth:0',
                                 'XLSX_EXTRACT_SAMPLE_OVER': '10'},
                                cwd=str(where))
    assert code == 0, err
    assert len(unit_rows(read(os.path.join(str(where), 'book'), 'sheet',
                              '001.md'))) == 5


def profile_of(tree, number='001'):
    return {record['column']: record for record
            in json.loads(read(tree, 'sheet', number + '.json'))['profile']}


def test_the_profile_counts_what_a_column_holds(tmpdir):
    """Criterion 4.  Sixty rows: thirty red, fifteen blue, fifteen green,
    and a note on every other row."""
    colours = ['red', 'red', 'blue', 'green']
    tree = extract(tmpdir, records(60, colours=colours))
    colour = profile_of(tree)['colour']
    assert colour['filled'] == 60
    assert colour['distinct'] == 3
    assert colour['most_frequent'] == [{'value': 'red', 'count': 30},
                                       {'value': 'blue', 'count': 15},
                                       {'value': 'green', 'count': 15}]
    assert profile_of(tree)['note']['filled'] == 30
    assert '| red (30); blue (15); green (15) |' in read(tree, 'sheet',
                                                         '001.md')


def test_a_tie_in_the_profile_breaks_on_the_value(tmpdir):
    """Criterion 4.  Blue and green are fifteen each, and blue comes first
    on every run because the value decides it, not a dictionary."""
    colours = ['red', 'red', 'blue', 'green']
    first = read(extract(tmpdir.mkdir('one'), records(60, colours=colours)),
                 'sheet', '001.md')
    again = read(extract(tmpdir.mkdir('two'), records(60, colours=colours)),
                 'sheet', '001.md')
    assert first == again
    assert first.index('blue (15)') < first.index('green (15)')


def test_an_all_numeric_column_reports_its_range(tmpdir):
    """Criterion 4.  The commonest of sixty distinct amounts says nothing;
    the smallest and the largest say what the column is."""
    tree = extract(tmpdir, records(60))
    amount = profile_of(tree)['amount']
    assert amount['kind'] == 'number'
    assert (amount['minimum'], amount['maximum']) == ('1', '60')
    assert '| minimum 1, maximum 60 |' in read(tree, 'sheet', '001.md')


def test_an_all_date_column_reports_its_range(tmpdir):
    """The same for dates, which a tally describes no better."""
    import datetime

    def build(book):
        sheet = book.active
        sheet.title = 'Log'
        for column, name in zip('ABC', ('recipient', 'when', 'note')):
            sheet['%s1' % column] = name
        for index in range(1, 52):
            sheet['A%d' % (index + 1)] = 'r%03d' % index
            sheet['B%d' % (index + 1)] = (datetime.datetime(2026, 1, 1)
                                          + datetime.timedelta(days=index))
            sheet['C%d' % (index + 1)] = 'seen'
    tree = extract(tmpdir, build)
    when = profile_of(tree)['when']
    assert when['kind'] == 'date'
    assert when['minimum'] == '2026-01-02T00:00:00'
    assert when['maximum'] == '2026-02-21T00:00:00'


def test_a_long_value_is_cut_in_the_profile(tmpdir):
    """A subject line is longer than any column of a summary wants."""
    long_value = 'x' * 80

    def build(book):
        sheet = book.active
        sheet.title = 'Log'
        for column, name in zip('ABC', ('recipient', 'subject', 'amount')):
            sheet['%s1' % column] = name
        for index in range(1, 52):
            sheet['A%d' % (index + 1)] = 'r%03d' % index
            sheet['B%d' % (index + 1)] = long_value
            sheet['C%d' % (index + 1)] = index
    tree = extract(tmpdir, build)
    shown = profile_of(tree)['subject']['most_frequent'][0]['value']
    assert shown == 'x' * 40
    # The five sample rows are cells and are rendered whole; the cut is the
    # profile's, where one value shares a line with three others.
    columns = read(tree, 'sheet', '001.md').split('## Columns')[1]
    assert 'x' * 40 + ' (51)' in columns
    assert 'x' * 41 not in columns


def test_a_formula_below_the_sample_is_counted_and_kept(tmpdir):
    """Criterion 5.  The markdown was the one human-readable place a formula
    appeared, so a unit that stops short says how many it did not show."""
    def build(book):
        records(51)(book)
        book.active['D30'] = '=UPPER(A30)'
    tree = extract(tmpdir, build)
    unit = read(tree, 'sheet', '001.md')
    assert '1 formula(s) below the rows shown are not here' in unit
    assert 'sheet/001.json' in unit
    cells = json.loads(read(tree, 'sheet', '001.json'))['cells']
    assert cells[29][3]['formula'] == '=UPPER(A30)'


def test_a_sampled_sheet_records_no_gap(tmpdir):
    """Criterion 6.  A gap names what the tree does not hold, and the tree
    holds every one of these rows three times."""
    tree = extract(tmpdir, records(51))
    assert manifest_of(tree)['gaps'] == []
    assert manifest_of(tree)['workbook']['gaps'] == 0


def test_strict_exits_zero_on_a_sampled_workbook(tmpdir):
    """Criterion 6.  Sampling leaves --strict alone."""
    path = workbook(tmpdir, 'book.xlsx', records(51))
    code, _, err = run('--strict', path)
    assert code == 0, err


def test_two_runs_over_a_sampled_workbook_produce_one_tree(tmpdir):
    """Criterion 7.  Counts and ordering are functions of the cells: nothing
    in the profile reads a clock or walks an unordered container."""
    colours = ['red', 'red', 'blue', 'green']
    path = workbook(tmpdir, 'book.xlsx', records(60, colours=colours))
    one = str(tmpdir.mkdir('first'))
    other = str(tmpdir.mkdir('second'))
    assert run('-o', one, path)[0] == 0
    assert run('-o', other, path)[0] == 0
    manifest = trees_agree(os.path.join(one, 'book'),
                           os.path.join(other, 'book'))
    assert manifest['sheets'][0]['rendered_rows'] == 5


def test_a_sheet_with_no_header_is_rendered_whole(tmpdir):
    """The threshold counts rows under a header.  A sheet with no header has
    none to count and no column names to profile, so it is left alone."""
    def build(book):
        sheet = book.active
        sheet.title = 'Bare'
        for index in range(1, 61):
            sheet['A%d' % index] = 'r%03d' % index
    tree = extract(tmpdir, build)
    assert manifest_of(tree)['sheets'][0]['header_row'] is None
    assert manifest_of(tree)['sheets'][0]['rendered_rows'] == 60
    assert 'r060' in read(tree, 'sheet', '001.md')


def test_the_body_renders_a_large_sheet_whole(tmpdir):
    """`Tree-Format.md` promises that the file named by `body:` holds the
    whole document, and the corpus's document reader takes its references
    from the body alone.  Only the unit is cut."""
    tree = extract(tmpdir, records(51))
    body = read(tree, 'workbook.md')
    assert 'rows under the header' not in body
    assert '## Columns' not in body
    assert body.count('| r0') == 51


def test_a_threshold_that_is_not_a_number_is_a_usage_error(tmpdir):
    path = workbook(tmpdir, 'book.xlsx', grid)
    code, _, err = run('--sample-over', 'lots', path)
    assert code == 2
    assert '--sample-over' in err


def test_a_negative_threshold_is_a_usage_error(tmpdir):
    path = workbook(tmpdir, 'book.xlsx', grid)
    code, _, err = run('--sample-over', '-1', path)
    assert code == 2
    assert '--sample-over' in err


def test_a_column_that_cannot_be_counted_is_a_gap_and_not_a_silence():
    """The failure path, read off the source.

    Every value in a profile has already been rendered to text by the time
    the counting sees it, so no fixture this suite can write makes the count
    raise.  What can be held is that the tool does not swallow one: a column
    that will not count is a row in the gaps array, scoped to the column,
    and the profile says so rather than dropping the column -- a column
    missing from the profile reads as a column the sheet does not have.
    """
    source = read(os.path.join(ROOT, 'src', 'extract_for_ai'),
                  'xlsx_extract.py')
    profile = source.split('def column_profile(')[1].split('\ndef ')[0]
    assert 'gaps.record(' in profile
    assert 'scope="column"' in profile
    assert '"counted": False' in profile
    assert 'not counted' in source
