"""docx-extract, against the bar.

Driven through its wrapper, as `test_extractors.py` drives the other five
and for the same reason: the wrapper, the exit codes and the tree on disk
are the whole interface, so they are the whole of what a case can hold the
tool to.

The bar:

  Interface.  --help and --version exit 0, no argument and an unknown option
  are usage errors, a missing file fails and says so, an --output that is not
  a directory is a usage error, and a document the parser cannot open exits 4.
  The extension is checked first: a file whose name does not end .doc, .docx
  or .dotx is refused as a usage error and never reaches the parser, so 4 is
  reserved for a Word-named file that is not a Word file.

  Tree.  A marker naming the tool, whose `body:` line names document.md; a
  manifest carrying the source filename, a digest matching the input, and an
  index of the parts; and document.md holding the whole document in order.

  Content.  A heading renders as a heading, a list as a list, and a table as
  a CSV asset counted in the manifest with its cells intact -- the CSV being
  the point, since nobody sums a column by reading a markdown grid.

  Reseeding.  A second run replaces the tree rather than merging into it, a
  directory the tool did not write is refused without --force and replaced
  with it, and --dry-run writes nothing.

  Honesty.  A contents entry dropped is counted, and an image the document
  only points at is named in the tree rather than passed over in silence.

  Idempotency.  Two consecutive runs agree on document.md byte for byte.

The fixtures are Word packages assembled from literal bytes: a builder owing
nothing to python-docx, so a failure here is the tool's and not the library's.
Three parts are the floor -- content types, the package relationships, and
word/document.xml -- and styles.xml is the fourth, because without it the
tool renders a heading but does not split the document on one.
"""

import hashlib
import json
import os
import subprocess
import zipfile

import pytest

import entry

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, 'bin')
TOOL = 'docx-extract'


def wrapper(name):
    return os.path.join(SCRIPTS, name)


def run(tool, *arguments):
    return entry.invoke(tool, arguments)


def read(tree, *parts):
    with open(os.path.join(tree, *parts), encoding='utf-8') as handle:
        return handle.read()


def manifest_of(tree):
    return json.loads(read(tree, 'manifest.json'))


pytestmark = pytest.mark.skipif(
    not entry.available(TOOL),
    reason='docx-extract is not in this tree')


# --- a Word document assembled from literal bytes --------------------------
#
# The part list below is the minimum python-docx 1.1.2 opens, measured rather
# than guessed, plus one part per feature a case needs: styles.xml so a
# heading is a heading, numbering.xml so a bullet is a bullet, and a media
# part with its relationship so a picture has bytes behind it.

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
R = ('xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/'
     'relationships"')
RELATIONSHIP = 'http://schemas.openxmlformats.org/officeDocument/2006/'

CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/'
    'content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-'
    'package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Default Extension="png" ContentType="image/png"/>'
    '<Override PartName="/word/document.xml" ContentType="application/'
    'vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    '<Override PartName="/word/styles.xml" ContentType="application/'
    'vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
    '<Override PartName="/word/numbering.xml" ContentType="application/'
    'vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'
    '</Types>')

PACKAGE_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
    'relationships"><Relationship Id="rId1" Type="' + RELATIONSHIP +
    'relationships/officeDocument" Target="word/document.xml"/>'
    '</Relationships>')

# styleId to display name.  The tool splits sections on the display name, so
# a document with no styles part renders headings but stays one section.
STYLES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:styles ' + W + '>'
    '<w:style w:type="paragraph" w:styleId="Normal">'
    '<w:name w:val="Normal"/></w:style>'
    '<w:style w:type="paragraph" w:styleId="Heading1">'
    '<w:name w:val="heading 1"/></w:style>'
    '<w:style w:type="paragraph" w:styleId="Heading2">'
    '<w:name w:val="heading 2"/></w:style>'
    '<w:style w:type="paragraph" w:styleId="ListParagraph">'
    '<w:name w:val="List Paragraph"/></w:style>'
    '<w:style w:type="paragraph" w:styleId="TOC1">'
    '<w:name w:val="toc 1"/></w:style>'
    '</w:styles>')

NUMBERING = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:numbering ' + W + '>'
    '<w:abstractNum w:abstractNumId="0">'
    '<w:lvl w:ilvl="0"><w:numFmt w:val="bullet"/></w:lvl>'
    '</w:abstractNum>'
    '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>'
    '</w:numbering>')

DOCUMENT_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
    'relationships">'
    '<Relationship Id="rIdStyles" Type="' + RELATIONSHIP +
    'relationships/styles" Target="styles.xml"/>'
    '<Relationship Id="rIdNumbering" Type="' + RELATIONSHIP +
    'relationships/numbering" Target="numbering.xml"/>'
    '{image}</Relationships>')

IMAGE_REL = ('<Relationship Id="rIdImage" Type="' + RELATIONSHIP +
             'relationships/image" Target="media/image1.png"/>')

# A one pixel PNG, so the bytes on disk are a real image and not a stub.
PNG = (b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00'
       b'\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\xda'
       b'c\xfc\xcf\xc0P\x0f\x00\x04\x85\x01\x80\x84\xa9\x8c!\x00\x00\x00'
       b'\x00IEND\xaeB`\x82')


def _paragraph(text, style=None, num_id=None):
    properties = ''
    if style:
        properties += '<w:pStyle w:val="%s"/>' % style
    if num_id:
        properties += ('<w:numPr><w:ilvl w:val="0"/>'
                       '<w:numId w:val="%s"/></w:numPr>' % num_id)
    if properties:
        properties = '<w:pPr>%s</w:pPr>' % properties
    return ('<w:p>%s<w:r><w:t xml:space="preserve">%s</w:t></w:r></w:p>'
            % (properties, text))


def _table(rows):
    out = ['<w:tbl>']
    for row in rows:
        out.append('<w:tr>')
        for cell in row:
            out.append('<w:tc>' + _paragraph(cell) + '</w:tc>')
        out.append('</w:tr>')
    out.append('</w:tbl>')
    return ''.join(out)


def _contents(text):
    """A generated contents entry: the TOC field code and its rendered line."""
    return ('<w:p><w:pPr><w:pStyle w:val="TOC1"/></w:pPr>'
            '<w:r><w:instrText xml:space="preserve"> TOC \\o "1-3" '
            '</w:instrText></w:r>'
            '<w:r><w:t xml:space="preserve">%s</w:t></w:r></w:p>' % text)


def _picture(description, rid):
    return ('<w:p><w:r><w:drawing><wp:inline xmlns:wp="http://'
            'schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
            '<wp:docPr id="1" name="Picture 1" descr="%s"/>'
            '<a:graphic xmlns:a="http://schemas.openxmlformats.org/'
            'drawingml/2006/main"><a:graphicData uri="http://'
            'schemas.openxmlformats.org/drawingml/2006/picture">'
            '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/'
            'drawingml/2006/picture"><pic:blipFill><a:blip r:embed="%s"/>'
            '</pic:blipFill></pic:pic></a:graphicData></a:graphic>'
            '</wp:inline></w:drawing></w:r></w:p>' % (description, rid))


BUILDERS = {
    'heading': lambda value: _paragraph(value, 'Heading1'),
    'subheading': lambda value: _paragraph(value, 'Heading2'),
    'text': lambda value: _paragraph(value),
    'bullet': lambda value: _paragraph(value, 'ListParagraph', num_id='1'),
    'table': _table,
    'contents': _contents,
    'picture': lambda value: _picture(value, 'rIdImage'),
    'linked-picture': lambda value: _picture(value, 'rIdAbsent'),
}


def a_docx(tmpdir, blocks, name='sample.docx', with_media=None):
    """A Word package written out part by part.

    `blocks` is a sequence of (kind, value) pairs naming what the body holds,
    in order.  `with_media` defaults to whether any block is a picture; a
    `linked-picture` leaves it off, which is how a document that points at an
    image it does not carry is spelled.
    """
    body = ''.join(BUILDERS[kind](value) for kind, value in blocks)
    kinds = [kind for kind, _ in blocks]
    if with_media is None:
        with_media = 'picture' in kinds
    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document %s %s><w:body>%s</w:body></w:document>'
                % (W, R, body))

    path = os.path.join(str(tmpdir), name)
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('[Content_Types].xml', CONTENT_TYPES)
        archive.writestr('_rels/.rels', PACKAGE_RELS)
        archive.writestr('word/_rels/document.xml.rels',
                         DOCUMENT_RELS.format(image=IMAGE_REL if with_media
                                              else ''))
        archive.writestr('word/styles.xml', STYLES)
        archive.writestr('word/numbering.xml', NUMBERING)
        archive.writestr('word/document.xml', document)
        if with_media:
            archive.writestr('word/media/image1.png', PNG)
    return path


PROSE = [('heading', 'Chapter One'),
         ('text', 'Opening prose in the first section.'),
         ('heading', 'Chapter Two'),
         ('text', 'Second section prose.')]


def extracted(tmpdir, path, *arguments):
    code, _, err = run(TOOL, *(list(arguments) + [path]))
    assert code == 0, err
    stem = os.path.splitext(os.path.basename(path))[0].lower()
    return os.path.join(str(tmpdir), stem)


# --- interface -------------------------------------------------------------

def test_help_exits_zero():
    code, out, _ = run(TOOL, '--help')
    assert code == 0
    assert 'Usage:' in out


def test_version_exits_zero():
    code, out, _ = run(TOOL, '--version')
    assert code == 0
    assert out.strip().startswith(TOOL + ' ')


def test_no_input_is_a_usage_error():
    assert run(TOOL)[0] == 2


def test_an_unknown_option_is_a_usage_error():
    assert run(TOOL, '--nonsense')[0] == 2


def test_a_missing_file_fails(tmpdir):
    code, _, err = run(TOOL, os.path.join(str(tmpdir), 'absent.docx'))
    assert code == 1
    assert 'no such file' in err


def test_an_output_that_is_not_a_directory_is_a_usage_error(tmpdir):
    path = a_docx(tmpdir, PROSE)
    assert run(TOOL, '-o', os.path.join(str(tmpdir), 'nope'), path)[0] == 2


@pytest.mark.parametrize('name', ['broken.docx', 'broken.dotx'])
def test_a_word_named_file_that_will_not_parse_exits_four(tmpdir, name):
    path = os.path.join(str(tmpdir), name)
    with open(path, 'w') as handle:
        handle.write('not a Word document at all')
    assert run(TOOL, path)[0] == 4


def test_an_extension_that_is_not_a_word_one_never_reaches_the_parser(tmpdir):
    """The extension decides first, so a .pdf full of nonsense is a usage
    error and not a parse failure; 4 stays the answer for a file that claims
    to be Word and is not."""
    path = os.path.join(str(tmpdir), 'broken.pdf')
    with open(path, 'w') as handle:
        handle.write('not a Word document at all')
    code, _, err = run(TOOL, path)
    assert code == 2
    assert 'not a Word file' in err


def test_a_dotx_is_read_as_a_word_document(tmpdir):
    """A template is the same package under another extension."""
    tree = extracted(tmpdir, a_docx(tmpdir, PROSE, name='sample.dotx'))
    assert 'Opening prose in the first section.' in read(tree, 'document.md')


# --- the tree --------------------------------------------------------------

def test_a_document_becomes_one_tree(tmpdir):
    tree = extracted(tmpdir, a_docx(tmpdir, PROSE))
    for name in ('.docx-extract', 'document.md', 'manifest.json', 'section'):
        assert os.path.exists(os.path.join(tree, name)), name


def test_the_marker_names_the_tool_and_the_body(tmpdir):
    """The marker is what tells a reader which file to open first, and what
    tells the tool that the directory is its own to replace."""
    tree = extracted(tmpdir, a_docx(tmpdir, PROSE))
    marker = read(tree, '.docx-extract')
    assert 'docx-extract' in marker
    assert 'body: document.md' in marker


def test_the_manifest_carries_the_format_version(tmpdir):
    path = a_docx(tmpdir, PROSE)
    assert manifest_of(extracted(tmpdir, path))['format_version'] == 1


def test_the_manifest_carries_the_source_and_its_digest(tmpdir):
    """`source.filename`, not a path: the path is relative to wherever the
    tool ran and does not resolve against the tree."""
    path = a_docx(tmpdir, PROSE)
    with open(path, 'rb') as handle:
        digest = hashlib.sha256(handle.read()).hexdigest()
    source = manifest_of(extracted(tmpdir, path))['source']
    assert source['filename'] == 'sample.docx'
    assert source['sha256'] == digest
    assert 'path' not in source, sorted(source)


def test_the_manifest_indexes_the_parts_it_wrote(tmpdir):
    tree = extracted(tmpdir, a_docx(tmpdir, PROSE))
    manifest = manifest_of(tree)
    assert manifest['document']['section_count'] == len(manifest['sections'])
    assert [s['title'] for s in manifest['sections']] == ['Chapter One',
                                                          'Chapter Two']
    for section in manifest['sections']:
        for key in ('markdown', 'json'):
            assert os.path.exists(os.path.join(tree, section[key])), section[key]


def test_the_body_holds_the_whole_document_in_order(tmpdir):
    tree = extracted(tmpdir, a_docx(tmpdir, PROSE))
    body = read(tree, 'document.md')
    for _, text in PROSE:
        assert text in body
    assert body.index('Opening prose in the first section.') \
        < body.index('Second section prose.')


def test_the_tree_lands_beside_the_document_or_under_output(tmpdir):
    path = a_docx(tmpdir, PROSE)
    parent = tmpdir.mkdir('elsewhere')
    code, _, err = run(TOOL, '-o', str(parent), path)
    assert code == 0, err
    assert os.path.exists(os.path.join(str(parent), 'sample', 'document.md'))


# --- content ---------------------------------------------------------------

def test_a_heading_renders_as_a_heading(tmpdir):
    tree = extracted(tmpdir, a_docx(tmpdir, [
        ('heading', 'Chapter One'),
        ('subheading', 'A Finer Point'),
        ('text', 'Body text.')]))
    body = read(tree, 'document.md')
    assert '# Chapter One' in body
    assert '## A Finer Point' in body


def test_a_heading_starts_a_section(tmpdir):
    tree = extracted(tmpdir, a_docx(tmpdir, PROSE))
    assert 'Second section prose.' not in read(tree, 'section', '001.md')
    assert 'Second section prose.' in read(tree, 'section', '002.md')


def test_a_table_becomes_a_csv_asset_with_its_cells_intact(tmpdir):
    """A markdown grid is for reading; nobody sums a column by reading it."""
    rows = [['Region', 'Amount'], ['North', '10'], ['South', '20']]
    tree = extracted(tmpdir, a_docx(tmpdir, [
        ('heading', 'Figures'), ('table', rows)]))
    manifest = manifest_of(tree)
    data = [asset for asset in manifest['assets'] if asset['kind'] == 'data']
    assert len(data) == 1
    assert sum(s['tables'] for s in manifest['sections']) == 1
    csv = read(tree, 'asset', data[0]['asset'])
    assert csv == 'Region,Amount\nNorth,10\nSouth,20\n'


def test_a_table_is_rendered_inline_as_well_as_written_out(tmpdir):
    rows = [['Region', 'Amount'], ['North', '10']]
    tree = extracted(tmpdir, a_docx(tmpdir, [
        ('heading', 'Figures'), ('table', rows)]))
    body = read(tree, 'document.md')
    assert '| Region | Amount |' in body
    assert '| North | 10 |' in body


def test_a_list_renders_as_a_list(tmpdir):
    tree = extracted(tmpdir, a_docx(tmpdir, [
        ('heading', 'Steps'),
        ('bullet', 'first bullet'),
        ('bullet', 'second bullet')]))
    body = read(tree, 'document.md')
    assert '- first bullet' in body
    assert '- second bullet' in body


def test_an_embedded_image_is_written_out_and_indexed(tmpdir):
    tree = extracted(tmpdir, a_docx(tmpdir, [
        ('heading', 'Pictures'), ('picture', 'a diagram')]))
    images = [asset for asset in manifest_of(tree)['assets']
              if asset['kind'] == 'image']
    assert len(images) == 1
    with open(os.path.join(tree, 'asset', images[0]['asset']), 'rb') as handle:
        assert handle.read() == PNG
    assert '![a diagram](asset/%s)' % images[0]['asset'] \
        in read(tree, 'document.md')


def test_an_embedded_image_is_declared_as_uninterpreted(tmpdir):
    """The image is written out, and what it says is not.  Word's own
    generated alt text is deliberately not read as a description, so a
    picture in a document is uninterpreted whatever the author left."""
    tree = extracted(tmpdir, a_docx(tmpdir, [
        ('heading', 'Pictures'), ('picture', 'a diagram')]))
    manifest = manifest_of(tree)
    images = [asset['asset'] for asset in manifest['assets']
              if asset['kind'] == 'image']
    rows = [row for row in manifest['gaps']
            if row['access'] == 'interpretation']
    assert len(rows) == 1
    assert rows[0]['object'] == images[0]
    assert rows[0]['kind'] == 'declared'
    assert rows[0]['error'] is None


def test_a_table_rendered_to_csv_is_not_a_gap(tmpdir):
    tree = extracted(tmpdir, a_docx(tmpdir, [
        ('heading', 'Figures'), ('table', [['Region', 'Amount'],
                                           ['North', '10']])]))
    assert [row for row in manifest_of(tree)['gaps']
            if row['access'] == 'interpretation'] == []


# --- reseeding -------------------------------------------------------------

def test_a_second_run_replaces_the_tree_rather_than_merging(tmpdir):
    """The tree is wholly derived, so anything left in it from a previous
    run is a lie about the document as it now stands."""
    path = a_docx(tmpdir, PROSE)
    tree = extracted(tmpdir, path)
    stray = os.path.join(tree, 'section', '099.md')
    with open(stray, 'w') as handle:
        handle.write('from a document that no longer says this')
    assert run(TOOL, path)[0] == 0
    assert not os.path.exists(stray)


def test_a_tree_the_tool_did_not_write_is_refused(tmpdir):
    path = a_docx(tmpdir, PROSE)
    foreign = os.path.join(str(tmpdir), 'sample')
    os.mkdir(foreign)
    with open(os.path.join(foreign, 'mine.txt'), 'w') as handle:
        handle.write('not the tool')
    code, _, err = run(TOOL, path)
    assert code == 1 and '--force' in err
    assert os.path.exists(os.path.join(foreign, 'mine.txt'))


def test_force_replaces_a_tree_the_tool_did_not_write(tmpdir):
    path = a_docx(tmpdir, PROSE)
    foreign = os.path.join(str(tmpdir), 'sample')
    os.mkdir(foreign)
    with open(os.path.join(foreign, 'mine.txt'), 'w') as handle:
        handle.write('not the tool')
    assert run(TOOL, '--force', path)[0] == 0
    assert not os.path.exists(os.path.join(foreign, 'mine.txt'))
    assert os.path.exists(os.path.join(foreign, 'document.md'))


def test_a_dry_run_writes_nothing(tmpdir):
    path = a_docx(tmpdir, PROSE)
    assert run(TOOL, '--dry-run', path)[0] == 0
    assert os.listdir(str(tmpdir)) == ['sample.docx']


# --- honesty ---------------------------------------------------------------

def test_a_dropped_contents_entry_is_counted(tmpdir):
    """The generated contents is dropped because the headings already index
    the tree, and a reader who cannot see it was dropped cannot tell whether
    the document had one."""
    tree = extracted(tmpdir, a_docx(tmpdir, [
        ('contents', 'A Contents Entry'),
        ('contents', 'Another Contents Entry')] + PROSE))
    assert manifest_of(tree)['document']['contents_entries_dropped'] == 2
    assert 'A Contents Entry' not in read(tree, 'document.md')


def test_the_contents_is_kept_when_asked(tmpdir):
    """Counted either way; --keep-toc decides only whether the entries also
    survive into the tree, as front matter ahead of the first heading."""
    tree = extracted(tmpdir, a_docx(tmpdir, [
        ('contents', 'A Contents Entry')] + PROSE), '--keep-toc')
    assert manifest_of(tree)['document']['contents_entries_dropped'] == 1
    assert 'A Contents Entry' in read(tree, 'document.md')
    assert 'A Contents Entry' in read(tree, 'section', '000.md')


def test_an_image_the_document_only_points_at_is_named(tmpdir):
    """Word will store a picture as a link to a file that never travelled
    with the document.  Nothing can be recovered, so the tree says so."""
    tree = extracted(tmpdir, a_docx(tmpdir, [
        ('heading', 'Pictures'), ('linked-picture', 'a diagram')]))
    manifest = manifest_of(tree)
    assert manifest['assets'] == []
    # The manifest says it in the shared shape, and the section file says it
    # in a sentence.  Both, because the row is what a reader of any tree in
    # the family knows to look for and the sentence is what reads well
    # beside the section it belongs to.
    assert any('linked image' in row['detail'] for row in manifest['gaps'])
    assert any(row['unit'] == {'kind': 'section', 'number': 1}
               for row in manifest['gaps']), manifest['gaps']
    assert any('linked image' in note
               for note in json.loads(read(tree, 'section', '001.json'))['notes'])


# --- idempotency -----------------------------------------------------------

def test_two_runs_agree_on_the_body_byte_for_byte(tmpdir):
    path = a_docx(tmpdir, PROSE + [
        ('table', [['Region', 'Amount'], ['North', '10']]),
        ('bullet', 'a bullet')])
    tree = extracted(tmpdir, path)
    first = read(tree, 'document.md')
    assert run(TOOL, path)[0] == 0
    assert read(tree, 'document.md') == first
