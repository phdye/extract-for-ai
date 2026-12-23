"""pdf-extract, msg-extract and accdb-extract, against the bar.

Driven through their wrappers, as `test_xlsx_extract.py` drives that one
and for the same reason: the wrapper, the exit codes and the tree on disk
are the whole interface, so they are the whole of what a case can hold a
tool to.  Where a fixture cannot be written -- a `.msg` is an OLE compound
file, a `.accdb` needs an engine that may not be installed -- the library
underneath the tool is stood in for, and the tool above it stays real.

The bar, common to all three:

  Interface.  --help and --version exit 0, a usage error exits 2, a missing
  file fails, and an unparseable input exits 4.

  Tree.  A marker naming the tool, a manifest carrying the source filename
  and a digest, and a body file a reader opens first.  The source is not
  copied unless asked, because the tree usually sits beside it.

  Reseeding.  A second run replaces the tree rather than merging into it,
  and a directory the tool did not write is refused without --force.

  Honesty.  Where the format hides something -- a page that extracts as
  empty, a body that exists only as HTML, a query whose SQL is unreachable
  -- the tree says so rather than presenting the gap as absence.

Per tool:

  pdf.  Page count and geometry, ISO dates out of PDF date strings, author
  omitted by default, and a page with no extractable text named as such.
  An image the library will not give up is a gap row on the page it belongs
  to, never an empty asset directory; the manifest always carries the array
  and the pypdf it imported; --strict makes any gap exit 5.

  msg.  The plain body preferred over the HTML one and the choice recorded;
  quoted depth measured, never removed; an attachment named `AUX` or with no
  name written by index rather than dropped.

  accdb.  Tables read, saved queries described by their result columns, and
  a query that cannot execute recorded with the linked object it wanted --
  which is the one fact these files hold that nothing else does.
"""

import json
import os
import shutil
import subprocess

import pytest

import entry

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, 'bin')


def wrapper(name):
    return os.path.join(SCRIPTS, name)


def run(tool, *arguments, **keywords):
    """The tool, with anything this case adds to our own environment."""
    environment = keywords.pop('env', None) or {}
    assert not keywords, sorted(keywords)
    return entry.invoke(tool, arguments, environment)


def read(tree, *parts):
    with open(os.path.join(tree, *parts), encoding='utf-8') as handle:
        return handle.read()


def manifest_of(tree):
    return json.loads(read(tree, 'manifest.json'))


TOOLS = ('pdf-extract', 'msg-extract', 'accdb-extract')

pytestmark = pytest.mark.skipif(
    not all(entry.available(t) for t in TOOLS),
    reason='the extractors are not in this tree')


def _no_odbc_runtime():
    """Whether this machine can run accdb-extract past its own front door.

    `pyodbc` is a compiled dependency wanting a system ODBC runtime, and
    where that is absent the tool's virtualenv has no importable pyodbc.
    The tool then says so and stops before reaching any check of its own,
    so a case asserting what it does with a database is measuring the
    platform rather than the code.  Asked through the interface, like
    everything else here, and asked once.
    """
    if not entry.available('accdb-extract'):
        return True
    err = run('accdb-extract', os.path.join(str(ROOT), 'absent.accdb'))[2]
    return 'pyodbc is not installed' in err


NO_ODBC = _no_odbc_runtime()
NO_ODBC_REASON = ('no ODBC runtime on this machine: pyodbc does not import '
                  'in the accdb-extract virtualenv, so the tool reports that '
                  'before it reaches the behaviour under test')
needs_odbc = pytest.mark.skipif(NO_ODBC, reason=NO_ODBC_REASON)


# --- the interface every one of them shares --------------------------------

@pytest.mark.parametrize('tool', TOOLS)
def test_help_exits_zero(tool):
    code, out, _ = run(tool, '--help')
    assert code == 0
    assert 'Usage:' in out


@pytest.mark.parametrize('tool', TOOLS)
def test_version_exits_zero(tool):
    code, out, _ = run(tool, '--version')
    assert code == 0
    assert out.strip().startswith(tool + ' ')


@pytest.mark.parametrize('tool', TOOLS)
def test_no_input_is_a_usage_error(tool):
    assert run(tool)[0] == 2


@pytest.mark.parametrize('tool', TOOLS)
def test_an_unknown_option_is_a_usage_error(tool):
    assert run(tool, '--nonsense')[0] == 2


@pytest.mark.parametrize('tool', TOOLS)
def test_a_missing_file_fails(tool, tmpdir):
    if tool == 'accdb-extract' and NO_ODBC:
        pytest.skip(NO_ODBC_REASON)
    code, _, err = run(tool, os.path.join(str(tmpdir), 'absent.x'))
    assert code == 1
    assert 'no such file' in err


@pytest.mark.parametrize('tool', TOOLS)
def test_an_output_that_is_not_a_directory_is_a_usage_error(tool, tmpdir):
    assert run(tool, '-o', os.path.join(str(tmpdir), 'nope'),
               'anything')[0] == 2


# --- pdf -------------------------------------------------------------------

def a_pdf(tmpdir, name='doc.pdf', pages=2, width=612, height=792, info=None,
          xobjects=None):
    """A PDF assembled from literal bytes.

    Not built with pypdf: this suite runs on 3.6 and pypdf wants 3.8, so a
    fixture that imported it would skip rather than run.  Writing the file
    out by hand also means the fixture owes nothing to the library under
    test, which is the better arrangement anyway.

    `xobjects` is a list of (dictionary, stream bytes) hung off page one's
    /Resources, which is how a page carrying images -- or an XObject pypdf
    chokes on -- is spelled here.
    """
    xobjects = xobjects or []
    objects = []                      # (dictionary bytes, stream or None)
    kids = " ".join("%d 0 R" % (3 + n) for n in range(pages))
    objects.append((b"<< /Type /Catalog /Pages 2 0 R >>", None))
    objects.append((("<< /Type /Pages /Kids [%s] /Count %d >>"
                     % (kids, pages)).encode(), None))
    first = 3 + pages
    named = " ".join("/Im%d %d 0 R" % (i, first + i)
                     for i in range(len(xobjects)))
    for n in range(pages):
        resources = (" /Resources << /XObject << %s >> >>" % named
                     if xobjects and n == 0 else "")
        objects.append((("<< /Type /Page /Parent 2 0 R /MediaBox "
                         "[0 0 %g %g]%s >>"
                         % (width, height, resources)).encode(), None))
    for dictionary, stream in xobjects:
        objects.append((dictionary.encode(), stream))
    if info:
        fields = "".join("/%s (%s)" % (k, v) for k, v in sorted(info.items()))
        objects.append((("<< %s >>" % fields).encode(), None))

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, (body, stream) in enumerate(objects, start=1):
        offsets.append(len(out))
        out += ("%d 0 obj\n" % number).encode() + body
        if stream is not None:
            out += b"\nstream\n" + stream + b"\nendstream"
        out += b"\nendobj\n"
    start = len(out)
    out += ("xref\n0 %d\n" % (len(objects) + 1)).encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += ("%010d 00000 n \n" % offset).encode()
    trailer = "<< /Size %d /Root 1 0 R" % (len(objects) + 1)
    if info:
        trailer += " /Info %d 0 R" % len(objects)
    out += ("trailer\n%s >>\nstartxref\n%d\n%%%%EOF\n"
            % (trailer, start)).encode()

    path = os.path.join(str(tmpdir), name)
    with open(path, "wb") as handle:
        handle.write(bytes(out))
    return path


def test_a_pdf_becomes_one_tree(tmpdir):
    path = a_pdf(tmpdir)
    assert run('pdf-extract', path)[0] == 0
    tree = os.path.join(str(tmpdir), 'doc')
    for name in ('.pdf-extract', 'document.md', 'manifest.json', 'page'):
        assert os.path.exists(os.path.join(tree, name)), name


def test_the_pdf_manifest_names_the_source_by_filename(tmpdir):
    """The filename and not the path, through the shared source record the
    other two tools in this module use as well: a path is relative to
    wherever the run happened and resolves against nothing in the tree."""
    path = a_pdf(tmpdir)
    assert run('pdf-extract', path)[0] == 0
    source = manifest_of(os.path.join(str(tmpdir), 'doc'))['source']
    assert source['filename'] == 'doc.pdf'
    assert 'path' not in source, sorted(source)


def test_the_pdf_manifest_carries_the_format_version(tmpdir):
    """Read off the tree rather than the source: what a stranger parses is
    the file, and a key the code writes into a dict it then discards would
    satisfy every static check and none of this one."""
    path = a_pdf(tmpdir)
    assert run('pdf-extract', path)[0] == 0
    tree = os.path.join(str(tmpdir), 'doc')
    assert manifest_of(tree)['format_version'] == 1
    # First in the file, not merely present.
    text = read(tree, 'manifest.json')
    assert text.index('"format_version"') < text.index('"generator"')


def test_every_page_becomes_a_file(tmpdir):
    path = a_pdf(tmpdir, pages=3)
    assert run('pdf-extract', path)[0] == 0
    tree = os.path.join(str(tmpdir), 'doc')
    assert sorted(os.listdir(os.path.join(tree, 'page'))) == [
        '001.md', '002.md', '003.md']


def test_a_page_with_no_text_is_named_as_such(tmpdir):
    """A scan and a page of diagrams both extract as empty, and reporting
    that as absence hides how much of the document the tree does not hold."""
    path = a_pdf(tmpdir, pages=1)
    assert run('pdf-extract', path)[0] == 0
    tree = os.path.join(str(tmpdir), 'doc')
    assert manifest_of(tree)['document']['pages_without_text'] == 1
    assert 'No extractable text' in read(tree, 'page', '001.md')


def test_widescreen_geometry_is_recognised(tmpdir):
    """960 by 540 is a slide deck exported to PDF; read as prose it appears
    to change subject every few sentences."""
    path = a_pdf(tmpdir, width=960, height=540)
    assert run('pdf-extract', path)[0] == 0
    assert manifest_of(os.path.join(str(tmpdir), 'doc'))[
        'document']['shapes'] == ['widescreen']


def test_ordinary_page_geometry_is_not_called_widescreen(tmpdir):
    path = a_pdf(tmpdir, width=612, height=792)
    assert manifest_of(_extracted(tmpdir, 'pdf-extract', path))[
        'document']['shapes'] == ['portrait']


def test_the_source_is_not_copied_unless_asked(tmpdir):
    """The tree sits beside the file it came from; a copy is 3.7 MB of
    duplicate for the one document that prompted this tool."""
    path = a_pdf(tmpdir)
    tree = _extracted(tmpdir, 'pdf-extract', path)
    assert not os.path.exists(os.path.join(tree, 'source.pdf'))


def test_the_source_is_copied_when_asked(tmpdir):
    path = a_pdf(tmpdir)
    tree = _extracted(tmpdir, 'pdf-extract', path, '--source')
    assert os.path.exists(os.path.join(tree, 'source.pdf'))


def test_a_pdf_date_becomes_iso(tmpdir):
    """`D:20260901091923-04'00'` is the PDF spelling and not ISO."""
    path = a_pdf(tmpdir, pages=1,
                 info={'CreationDate': "D:20260901091923-04'00'"})
    info = manifest_of(_extracted(tmpdir, 'pdf-extract', path))[
        'document']['information']
    assert info['CreationDate'] == '2026-09-01T09:19:23'


def test_a_date_that_is_not_a_pdf_date_survives_unchanged(tmpdir):
    path = a_pdf(tmpdir, pages=1, info={'CreationDate': 'sometime in 2026'})
    info = manifest_of(_extracted(tmpdir, 'pdf-extract', path))[
        'document']['information']
    assert info['CreationDate'] == 'sometime in 2026'


def test_the_pdf_author_is_omitted_by_default(tmpdir):
    path = a_pdf(tmpdir, pages=1,
                 info={'Author': 'A Person', 'Title': 'A Title'})
    info = manifest_of(_extracted(tmpdir, 'pdf-extract', path))[
        'document']['information']
    assert 'Author' not in info
    assert info['Title'] == 'A Title'


def test_no_redact_keeps_the_pdf_author(tmpdir):
    path = a_pdf(tmpdir, pages=1, info={'Author': 'A Person'})
    info = manifest_of(_extracted(tmpdir, 'pdf-extract', path,
                                  '--no-redact'))['document']['information']
    assert info['Author'] == 'A Person'


def test_a_file_that_is_not_a_pdf_exits_four(tmpdir):
    path = os.path.join(str(tmpdir), 'broken.pdf')
    with open(path, 'w') as handle:
        handle.write('not a pdf at all')
    assert run('pdf-extract', path)[0] == 4


def test_a_pdf_dry_run_writes_nothing(tmpdir):
    path = a_pdf(tmpdir)
    assert run('pdf-extract', '--dry-run', path)[0] == 0
    assert not os.path.exists(os.path.join(str(tmpdir), 'doc'))


def test_a_pdf_tree_the_tool_did_not_write_is_refused(tmpdir):
    path = a_pdf(tmpdir)
    os.mkdir(os.path.join(str(tmpdir), 'doc'))
    code, _, err = run('pdf-extract', path)
    assert code == 1 and '--force' in err


def test_force_replaces_a_pdf_tree(tmpdir):
    path = a_pdf(tmpdir)
    os.mkdir(os.path.join(str(tmpdir), 'doc'))
    assert run('pdf-extract', '--force', path)[0] == 0


def test_a_second_pdf_run_reproduces_the_document(tmpdir):
    path = a_pdf(tmpdir, pages=2)
    tree = _extracted(tmpdir, 'pdf-extract', path)
    first = read(tree, 'document.md')
    assert run('pdf-extract', path)[0] == 0
    assert read(tree, 'document.md') == first


# --- pdf: what the tree could not read -------------------------------------
#
# Two catches in `page_images` used to return quietly -- one when a page's
# image enumeration failed, one when a single image would not come -- so a
# user missing an expected image had nothing to read at any verbosity, not
# even under --debug.  Both are gap rows now.

IMAGE = ("<< /Type /XObject /Subtype /Image /Width 2 /Height 2 "
         "/ColorSpace /DeviceGray /BitsPerComponent 8 /Length 4 >>")

# An XObject stream with no /Subtype.  pypdf subscripts that key while
# enumerating a page's images and raises KeyError before any image is
# reached, which is the enumeration failure, reproduced without depending
# on which optional decoders happen to be installed.
UNENUMERABLE = "<< /Type /XObject /Width 2 /Height 2 /Length 4 >>"

PIXELS = b'\x00\x00\x00\x00'


def gaps_of(tree):
    return manifest_of(tree)['gaps']


def test_a_page_whose_images_cannot_be_enumerated_becomes_a_gap(tmpdir):
    """The reproduction.  Before the fix this wrote an empty asset/ and said
    nothing about why, at every verbosity."""
    path = a_pdf(tmpdir, pages=1, xobjects=[(UNENUMERABLE, PIXELS)])
    code, _, _ = run('pdf-extract', path)
    assert code == 0
    rows = gaps_of(os.path.join(str(tmpdir), 'doc'))
    assert len(rows) >= 1
    row = rows[0]
    assert row['unit'] == {'kind': 'page', 'number': 1}
    assert row['scope'] == 'shape'
    assert row['kind'] == 'unintended'
    assert 'images' in row['access']
    assert row['error'] and row['detail']


def test_a_page_that_loses_its_images_keeps_its_text(tmpdir):
    """A gap costs the access, never the document."""
    path = a_pdf(tmpdir, pages=1, xobjects=[(UNENUMERABLE, PIXELS)])
    tree = _extracted(tmpdir, 'pdf-extract', path)
    assert '# Page 1' in read(tree, 'page', '001.md')
    assert manifest_of(tree)['document']['page_count'] == 1


def test_a_gap_is_reported_on_stderr(tmpdir):
    """The complaint that started this was silence, so the run has to say
    something as well as record it."""
    path = a_pdf(tmpdir, pages=1, xobjects=[(UNENUMERABLE, PIXELS)])
    code, _, err = run('pdf-extract', path)
    assert code == 0
    assert 'gap' in err


def test_strict_turns_a_pdf_gap_into_exit_five(tmpdir):
    path = a_pdf(tmpdir, pages=1, xobjects=[(UNENUMERABLE, PIXELS)])
    assert run('pdf-extract', '--strict', path)[0] == 5


def test_without_strict_the_same_document_exits_zero(tmpdir):
    """Gaps do not change the published meaning of zero."""
    path = a_pdf(tmpdir, pages=1, xobjects=[(UNENUMERABLE, PIXELS)])
    assert run('pdf-extract', path)[0] == 0


def test_the_strict_environment_variable_works_too(tmpdir):
    path = a_pdf(tmpdir, pages=1, xobjects=[(UNENUMERABLE, PIXELS)])
    environment = dict(os.environ, **entry.isolation('pdf-extract'))
    environment['PDF_EXTRACT_STRICT'] = '1'
    process = subprocess.Popen(
        ['bash', wrapper('pdf-extract'), path],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL, env=environment)
    process.communicate()
    assert process.returncode == 5


def test_an_image_is_either_written_or_recorded_as_a_gap(tmpdir):
    """The whole of the defect in one line: an embedded image may not
    vanish.  Whether this pypdf can decode it decides which side of the
    ledger it lands on, never whether it is counted."""
    path = a_pdf(tmpdir, pages=1, xobjects=[(IMAGE, PIXELS), (IMAGE, PIXELS)])
    tree = _extracted(tmpdir, 'pdf-extract', path)
    manifest = manifest_of(tree)
    accounted = len(manifest['assets']) + len(
        [r for r in manifest['gaps'] if 'images' in r['access']])
    assert accounted == 2, manifest['gaps']


def test_a_clean_pdf_records_no_gaps(tmpdir):
    path = a_pdf(tmpdir, pages=2)
    tree = _extracted(tmpdir, 'pdf-extract', path)
    assert gaps_of(tree) == []
    assert run('pdf-extract', '--strict', path)[0] == 0


def test_an_extracted_image_is_declared_as_uninterpreted(tmpdir):
    """Every image the tool writes out is one the tool did not read.  The
    row names the asset, because the asset path is what a later pass has to
    open."""
    path = a_pdf(tmpdir, pages=1, xobjects=[(IMAGE, PIXELS)])
    manifest = manifest_of(_extracted(tmpdir, 'pdf-extract', path))
    images = [a['asset'] for a in manifest['assets'] if a['kind'] == 'image']
    rows = [r for r in manifest['gaps'] if r['access'] == 'interpretation']
    assert len(images) == 1
    assert [r['object'] for r in rows] == images
    assert rows[0]['unit'] == {'kind': 'page', 'number': 1}
    assert rows[0]['kind'] == 'declared'


def test_images_turned_off_is_declared_rather_than_silent(tmpdir):
    """`--no-images` is a decision the caller made, and the tree is read
    long after by somebody who did not make it.  Without a row, a page of
    diagrams and a page of prose produce identical trees."""
    path = a_pdf(tmpdir, pages=1, xobjects=[(IMAGE, PIXELS)])
    manifest = manifest_of(
        _extracted(tmpdir, 'pdf-extract', path, '--no-images'))
    rows = [r for r in manifest['gaps'] if r['access'] == 'extraction']
    assert len(rows) == 1
    assert rows[0]['kind'] == 'declared'
    assert '--images' in rows[0]['detail']
    assert [r for r in manifest['gaps']
            if r['access'] == 'interpretation'] == []


def test_the_pdf_manifest_always_carries_a_gaps_array(tmpdir):
    """Mandatory rather than omitted when empty: a manifest with no `gaps`
    key predates this and means unknown, never zero."""
    tree = _extracted(tmpdir, 'pdf-extract', a_pdf(tmpdir))
    assert isinstance(manifest_of(tree)['gaps'], list)


def test_the_pdf_generator_names_the_pypdf_it_imported(tmpdir):
    """An exception surface belongs to a pinned release, so a gap recorded
    against one version is evidence about that version only."""
    tree = _extracted(tmpdir, 'pdf-extract', a_pdf(tmpdir))
    libraries = manifest_of(tree)['generator']['libraries']
    assert 'pypdf' in libraries
    assert libraries['pypdf']


def test_no_catch_in_pdf_extract_discards_without_a_record():
    """The per-image catch cannot be reached by a functional test: on
    pypdf 5.1.0 an image's `.name` and `.data` are plain fields and cannot
    raise.  A behaviour no test can reach still needs a witness that it has
    not quietly come back, so this one is structural: every `except` in the
    tool must record a gap, say something, or re-raise.
    """
    import re
    with open(os.path.join(ROOT, 'src', 'extract_for_ai',
                           'pdf_extract.py'),
              encoding='utf-8') as handle:
        lines = handle.read().splitlines()
    silent = []
    for number, line in enumerate(lines):
        if not line.strip().startswith('except'):
            continue
        indent = len(line) - len(line.lstrip())
        body = []
        for follower in lines[number + 1:]:
            if follower.strip() and \
                    len(follower) - len(follower.lstrip()) <= indent:
                break
            body.append(follower)
        if not re.search(r'gaps\.|console\.|raise |#', '\n'.join(body)):
            silent.append(number + 1)
    assert silent == [], 'catches that discard silently: %s' % silent


def _extracted(tmpdir, tool, path, *arguments):
    code, _, err = run(tool, *(list(arguments) + [path]))
    assert code == 0, err
    stem = os.path.splitext(os.path.basename(path))[0].lower()
    return os.path.join(str(tmpdir), stem)


# --- msg -------------------------------------------------------------------

def test_msg_reports_a_file_it_cannot_parse(tmpdir):
    path = os.path.join(str(tmpdir), 'broken.msg')
    with open(path, 'w') as handle:
        handle.write('not an OLE compound file')
    assert run('msg-extract', path)[0] == 4


# The library, replaced so the tool's own code can be driven through the
# interface rather than imported.  A .msg is an OLE compound file and the
# standard library cannot write one, which is why the two cases below used
# to reach into the tool instead; a stand-in for `extract_msg` costs less
# than a compound-file writer and leaves the tool itself real -- the
# wrapper, the parser, the tree on disk and the exit code are all the
# shipped ones.  The `.msg` a case writes is JSON, because the only thing
# that reads it is this stub.
EXTRACT_MSG_STUB = """\
import json


class Attachment(object):
    def __init__(self, spec):
        self.longFilename = spec.get('longFilename')
        self.shortFilename = spec.get('shortFilename')
        self.data = (spec.get('data') or '').encode('utf-8')


class Message(object):
    def __init__(self, spec):
        self.subject = spec.get('subject', '')
        self.date = spec.get('date', '')
        self.sender = spec.get('sender', '')
        self.to = spec.get('to', '')
        self.cc = spec.get('cc', '')
        self.bcc = spec.get('bcc', '')
        self.body = spec.get('body', '')
        self.htmlBody = spec.get('htmlBody')
        self.header = spec.get('header')
        self.messageId = spec.get('messageId', '')
        self.attachments = [Attachment(a) for a in spec.get('attachments', [])]

    def close(self):
        pass


def openMsg(path):
    with open(path, encoding='utf-8') as handle:
        return Message(json.load(handle))
"""


def native(path):
    """A path the tool's interpreter can resolve.

    This suite runs on a POSIX-emulating shell and the tools run on a
    native interpreter.  The tools translate the paths they are handed;
    PYTHONPATH belongs to the environment and nothing translates it, so it
    is translated here.
    """
    if shutil.which('cygpath'):
        translated = subprocess.check_output(
            ['cygpath', '-w', path]).decode('utf-8', 'replace').strip()
        return translated or path
    return path


SUBJECT = 'note'


def a_stubbed_msg(tmpdir, spec):
    """(the message, the tree it will become, the environment that puts the
    stub in front of the real library).  All three, because none of them is
    useful without the others.

    The subject is fixed rather than passed: msg-extract names the tree
    after the subject and not after the file, so a case that chose its own
    would have to slugify it a second time to know where to look.
    """
    library = os.path.join(str(tmpdir), 'stub')
    os.makedirs(library, exist_ok=True)
    with open(os.path.join(library, 'extract_msg.py'), 'w',
              encoding='utf-8') as handle:
        handle.write(EXTRACT_MSG_STUB)

    body = dict(spec)
    body['subject'] = SUBJECT
    path = os.path.join(str(tmpdir), 'anything.msg')
    with open(path, 'w', encoding='utf-8') as handle:
        json.dump(body, handle)

    return (path, os.path.join(str(tmpdir), SUBJECT),
            {'PYTHONPATH': native(library)})


@pytest.mark.parametrize('declared,expected', [
    ('report.xlsx', 'report.xlsx'),
    # Reserved device names, with an extension and without: `COM1.dat` still
    # opens the device.
    ('AUX', '01-attachment.bin'),
    ('COM1.dat', '01-attachment.bin'),
    ('', '01-attachment.bin'),
    (None, '01-attachment.bin'),
    ('a:b/c.txt', 'a_b_c.txt'),
    ('report.final.xlsx', 'report.final.xlsx'),
    ('trailing dots...', 'trailing dots'),
])
def test_attachment_names_windows_will_not_take(declared, expected, tmpdir):
    """An attachment named `AUX`, or with no name, is written by index
    rather than dropped.

    Asserted on the file that lands in the tree, which is the thing that
    matters: a name the tool computes and then cannot write is not a name.
    """
    path, tree, environment = a_stubbed_msg(tmpdir, {
        'body': 'text',
        'attachments': [{'longFilename': declared, 'data': 'payload'}],
    })

    code, _, err = run('msg-extract', path, env=environment)
    assert code == 0, err

    assert sorted(os.listdir(os.path.join(tree, 'attachment'))) == [expected]

    written = manifest_of(tree)['attachments']
    assert [item['attachment'] for item in written] == [expected]
    assert written[0]['declared_name'] == (declared or '')


def test_an_attachment_is_declared_as_uninterpreted(tmpdir):
    """An attachment is written whole and read by nobody.  It lands in its
    own array rather than in `assets`, which is a fact about where the
    bytes went and not a different situation."""
    path, tree, environment = a_stubbed_msg(tmpdir, {
        'body': 'text',
        'attachments': [{'longFilename': 'note.txt', 'data': 'payload'}],
    })
    code, _, err = run('msg-extract', path, env=environment)
    assert code == 0, err
    rows = [r for r in manifest_of(tree)['gaps']
            if r['access'] == 'interpretation']
    assert len(rows) == 1
    assert rows[0]['object'] == 'note.txt'
    assert rows[0]['kind'] == 'declared'
    assert rows[0]['scope'] == 'attachment'


def test_a_message_without_attachments_records_none(tmpdir):
    path, tree, environment = a_stubbed_msg(tmpdir, {'body': 'text'})
    assert run('msg-extract', path, env=environment)[0] == 0
    assert [r for r in manifest_of(tree)['gaps']
            if r['access'] == 'interpretation'] == []


def test_the_msg_manifest_carries_the_format_version(tmpdir):
    path, tree, environment = a_stubbed_msg(tmpdir, {'body': 'text'})
    assert run('msg-extract', path, env=environment)[0] == 0
    assert manifest_of(tree)['format_version'] == 1


def test_quoted_depth_counts_rather_than_removes(tmpdir):
    """A hundred replies in a thread hold the first message a hundred times;
    deciding which copy a reader may see is not the tool's call.  So the
    quoted lines stay in the body and the manifest counts them."""
    body = 'new text\n> old line\n> older line\n-----Original Message-----\n'
    path, tree, environment = a_stubbed_msg(tmpdir, {'body': body})

    code, _, err = run('msg-extract', path, env=environment)
    assert code == 0, err

    thread = manifest_of(tree)['message']['thread']
    assert thread['quoted_lines'] == 2
    assert thread['quote_banners'] == 1

    # Counted, not removed: both quoted lines are still in the body file.
    text = read(tree, 'message.md')
    assert '> old line' in text
    assert '> older line' in text


# --- accdb -----------------------------------------------------------------

@needs_odbc
def test_accdb_reports_a_file_it_cannot_open(tmpdir):
    path = os.path.join(str(tmpdir), 'broken.accdb')
    with open(path, 'w') as handle:
        handle.write('not a database')
    code, _, err = run('accdb-extract', path)
    assert code in (3, 4), err


# The ODBC driver, replaced.  A .accdb needs Microsoft's Access engine to
# exist at all, so the one fact these files hold that nothing else does --
# which linked object a query wanted and could not reach -- was asserted by
# importing the tool and calling the parser directly.  Standing in for
# pyodbc reaches the same code through the interface, and does it on a
# machine with no Access driver, which is where this case matters most.
PYODBC_STUB = """\
import json
import os

SPEC = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   'objects.json'), encoding='utf-8'))


class Row(object):
    def __init__(self, **fields):
        self.__dict__.update(fields)


class Cursor(object):
    def __init__(self):
        self.description = None
        self.pending = []

    def tables(self, tableType=None):
        return [Row(table_name=name) for name in sorted(SPEC)
                if SPEC[name]['kind'] == tableType]

    def columns(self, table=None):
        return [Row(column_name=name, type_name='VARCHAR', column_size=50,
                    nullable=1) for name in SPEC[table]['columns']]

    def primaryKeys(self, table=None):
        return [Row(column_name=name)
                for name in SPEC[table].get('primary_key', [])]

    def execute(self, statement):
        name = statement.split('[', 1)[1].rsplit(']', 1)[0]
        entry = SPEC[name]
        if entry.get('error'):
            raise RuntimeError(entry['error'])
        self.description = [(name,) for name in entry['columns']]
        self.pending = [list(row) for row in entry.get('rows', [])]
        return self

    def fetchone(self):
        return self.pending.pop(0) if self.pending else None

    def close(self):
        pass


class Connection(object):
    def cursor(self):
        return Cursor()

    def close(self):
        pass


def drivers():
    return ['Microsoft Access Driver (*.mdb, *.accdb)']


def connect(*arguments, **keywords):
    return Connection()
"""


def a_stubbed_accdb(tmpdir, objects):
    """(the database, the tree it will become, the environment).

    The database file is empty: the tool checks that it is there and hands
    the path to the driver, and the driver here is the stub.
    """
    library = os.path.join(str(tmpdir), 'stub')
    os.makedirs(library, exist_ok=True)
    with open(os.path.join(library, 'pyodbc.py'), 'w',
              encoding='utf-8') as handle:
        handle.write(PYODBC_STUB)
    with open(os.path.join(library, 'objects.json'), 'w',
              encoding='utf-8') as handle:
        json.dump(objects, handle)

    path = os.path.join(str(tmpdir), 'books.accdb')
    with open(path, 'w') as handle:
        handle.write('')

    return (path, os.path.join(str(tmpdir), 'books'),
            {'PYTHONPATH': native(library)})


# The driver's own words for a query whose linked table is not reachable.
# Localized text rather than an interface, so the last of these is the
# expected miss and has to leave the query blocked by something unnamed.
BLOCKED = {
    'Orders': {
        'kind': 'VIEW', 'columns': ['id'],
        'error': '[Microsoft][ODBC Microsoft Access Driver] The Microsoft '
                 'Access database engine cannot find the input table or '
                 "query 'Orders_remote'.",
    },
    'Customers': {
        'kind': 'VIEW', 'columns': ['id'],
        'error': "cannot find the input table or query 'Customers_remote'. "
                 'Make sure',
    },
    'Ledger': {
        'kind': 'VIEW', 'columns': ['id'], 'error': 'something else entirely',
    },
    'Books': {
        'kind': 'TABLE', 'columns': ['title', 'author'],
        'primary_key': ['title'],
        'rows': [['Middlemarch', 'Eliot'], ['Persuasion', 'Austen']],
    },
}


def test_the_blocked_dependency_is_recovered_from_the_message(tmpdir):
    """The linked object a query wanted, taken out of the driver's message
    and recorded against that query."""
    path, tree, environment = a_stubbed_accdb(tmpdir, BLOCKED)
    code, _, err = run('accdb-extract', path, env=environment)
    assert code == 0, err

    manifest = manifest_of(tree)
    blocked = {item['name']: item['missing_dependency']
               for item in manifest['queries']}
    assert blocked['Orders'] == 'Orders_remote'
    assert blocked['Customers'] == 'Customers_remote'


def test_a_message_naming_nothing_leaves_the_query_blocked_by_nothing(tmpdir):
    """The miss is expected: the text is localized and the tool cannot be
    made to recognize every wording.  What it must not do is quietly report
    the query as readable, or invent a name."""
    path, tree, environment = a_stubbed_accdb(tmpdir, BLOCKED)
    assert run('accdb-extract', path, env=environment)[0] == 0

    manifest = manifest_of(tree)
    ledger = [q for q in manifest['queries'] if q['name'] == 'Ledger'][0]
    assert ledger['readable'] is False
    assert ledger['missing_dependency'] is None
    assert manifest['database']['unnamed_dependencies'] == 1
    assert manifest['database']['missing_dependencies'] == [
        'Customers_remote', 'Orders_remote']


def test_the_accdb_manifest_carries_the_format_version(tmpdir):
    path, tree, environment = a_stubbed_accdb(tmpdir, BLOCKED)
    assert run('accdb-extract', path, env=environment)[0] == 0
    assert manifest_of(tree)['format_version'] == 1


def test_a_blocked_query_says_so_in_the_body(tmpdir):
    """Silence reads as absence, and absence is a lie when the query was
    simply unreachable, so the body names what stopped it."""
    path, tree, environment = a_stubbed_accdb(tmpdir, BLOCKED)
    assert run('accdb-extract', path, env=environment)[0] == 0

    body = read(tree, 'database.md')
    assert 'Orders_remote' in body
    assert 'something else entirely' in body


def test_a_readable_table_survives_the_blocked_queries(tmpdir):
    """A database that holds one unreachable query still yields the rest of
    itself; the failure costs the query, not the database."""
    path, tree, environment = a_stubbed_accdb(tmpdir, BLOCKED)
    assert run('accdb-extract', path, env=environment)[0] == 0

    manifest = manifest_of(tree)
    books = [t for t in manifest['tables'] if t['name'] == 'Books'][0]
    assert books['readable'] is True
    assert books['rows'] == 2
    assert manifest['database']['unreadable'] == 3
    assert 'path' not in manifest['source'], sorted(manifest['source'])


def test_strict_turns_a_blocked_query_into_exit_five(tmpdir):
    """The option was accepted and could never fire.  The manifest counted
    the gaps; the record the shared loop decides on did not carry the
    count, and the contract test cannot tell an option that works from one
    that is merely parsed.  This can."""
    path, _, environment = a_stubbed_accdb(tmpdir, BLOCKED)
    code, _, err = run('accdb-extract', '--strict', path, env=environment)
    assert code == 5, err


def test_without_strict_the_same_database_exits_zero(tmpdir):
    path, _, environment = a_stubbed_accdb(tmpdir, BLOCKED)
    code, _, err = run('accdb-extract', path, env=environment)
    assert code == 0, err


def test_the_accdb_record_counts_the_same_gaps_the_manifest_does(tmpdir):
    """Three queries blocked and three declared, whichever ledger is read."""
    path, tree, environment = a_stubbed_accdb(tmpdir, BLOCKED)
    code, out, err = run('accdb-extract', '--json', path, env=environment)
    assert code == 0, err
    record = json.loads(out)['results'][0]
    assert record['gaps'] == len(manifest_of(tree)['gaps']) == 6
