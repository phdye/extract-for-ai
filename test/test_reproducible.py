"""Two runs, two roots, the same bytes.

`Requirements.md` said SOURCE_DATE_EPOCH was honored from the day it was
written and no line of the package read it; `generator.generated` came off
the clock, so an extracted tree could not be committed beside the document
it came from without a diff on every regeneration, and it could not be
addressed by its content at all.  The corpus recorded the consequence
against this project.

The property is family-wide, so the cases are: every tool, its own
fixture, one source extracted into two separate roots with the time pinned,
and the two trees compared byte for byte.  Comparing whole trees rather
than one file is the point -- the old idempotency cases each had to set the
manifest aside, and a case that excludes the one artifact that cannot be
reproduced is not measuring reproducibility.
"""

import filecmp
import os
import re
import sys
import zipfile

import pytest

import entry

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import test_extractors as shared                              # noqa: E402
import test_conformance as model                              # noqa: E402


TOOLS = model.TOOLS

pytestmark = pytest.mark.skipif(
    not all(entry.available(name) for name, _, _ in TOOLS),
    reason='the extractors are not in this tree')

EVERY = [(name, build) for name, build, why in TOOLS if why is None]


def without_core_properties(path):
    """The same package, with its core-properties part and the two
    references to it removed.  A real shape: plenty of generators emit a
    package without one, and that is the input the libraries invent for."""
    stripped = os.path.splitext(path)[0] + '-bare' + os.path.splitext(path)[1]
    with zipfile.ZipFile(path) as old, \
            zipfile.ZipFile(stripped, 'w', zipfile.ZIP_DEFLATED) as new:
        for item in old.infolist():
            if item.filename == 'docProps/core.xml':
                continue
            data = old.read(item.filename)
            if item.filename in ('_rels/.rels', '[Content_Types].xml'):
                text = data.decode('utf-8')
                text = re.sub(
                    r'<(?:\w+:)?Relationship\b[^>]*docProps/core\.xml[^>]*/>',
                    '', text)
                text = re.sub(r'<Override\b[^>]*docProps/core\.xml[^>]*/>',
                              '', text)
                data = text.encode('utf-8')
            new.writestr(item, data)
    return stripped


CORE_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<cp:coreProperties'
    ' xmlns:cp="http://schemas.openxmlformats.org/package/2006/'
    'metadata/core-properties"'
    ' xmlns:dc="http://purl.org/dc/elements/1.1/"'
    ' xmlns:dcterms="http://purl.org/dc/terms/"'
    ' xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
    '<dc:title>%s</dc:title>'
    '<dcterms:modified xsi:type="dcterms:W3CDTF">%s</dcterms:modified>'
    '</cp:coreProperties>')

CORE_TYPE = ('<Override PartName="/docProps/core.xml" ContentType='
             '"application/vnd.openxmlformats-package.core-properties'
             '+xml"/>')

CORE_REL = ('<Relationship Id="rIdCoreForThisCase" Type='
            '"http://schemas.openxmlformats.org/package/2006/relationships'
            '/metadata/core-properties" Target="docProps/core.xml"/>')


def with_core_properties(path, title, modified):
    """The same package, carrying a core-properties part that says exactly
    this.  Written out rather than set through the library, because the
    library is the thing under test."""
    path = without_core_properties(path)
    made = os.path.splitext(path)[0] + '-titled' + os.path.splitext(path)[1]
    with zipfile.ZipFile(path) as old, \
            zipfile.ZipFile(made, 'w', zipfile.ZIP_DEFLATED) as new:
        for item in old.infolist():
            data = old.read(item.filename)
            if item.filename == '[Content_Types].xml':
                data = data.decode('utf-8').replace(
                    '</Types>', CORE_TYPE + '</Types>').encode('utf-8')
            elif item.filename == '_rels/.rels':
                data = data.decode('utf-8').replace(
                    '</Relationships>',
                    CORE_REL + '</Relationships>').encode('utf-8')
            new.writestr(item, data)
        new.writestr('docProps/core.xml',
                     (CORE_XML % (title, modified)).encode('utf-8'))
    return made


def a_pptx_without_core_properties(tmpdir):
    return without_core_properties(model.a_pptx(tmpdir)[0])


def a_docx_without_core_properties(tmpdir):
    return without_core_properties(model.a_docx(tmpdir)[0])


def an_xlsx_without_core_properties(tmpdir):
    return without_core_properties(model.an_xlsx(tmpdir)[0])


def differences(first, second):
    """Every path under the two roots whose bytes differ, or that is in one
    root and not the other.  `filecmp.dircmp` is not used: its shallow
    compare comes back equal for files with the same size and mtime, which
    is exactly the pair a reseed produces."""
    found = []
    for root, other in ((first, second), (second, first)):
        for base, _, names in os.walk(root):
            for name in names:
                here = os.path.join(base, name)
                there = os.path.join(other, os.path.relpath(here, root))
                if not os.path.exists(there):
                    found.append(os.path.relpath(here, root))
                elif root is first and not filecmp.cmp(here, there,
                                                       shallow=False):
                    found.append(os.path.relpath(here, root))
    return sorted(set(found))


def once(build, tmpdir):
    """One source, built once.

    Building it per run would compare two documents rather than two runs:
    python-docx and python-pptx stamp a creation time into the file they
    write, so a fixture built twice differs, and the tree carries both the
    copied source and its core properties.
    """
    source, _, environment = build(tmpdir)
    return source, environment


def into(tool, source, environment, tmpdir, root, added=None, *arguments):
    where = os.path.join(str(tmpdir), root)
    os.makedirs(where, exist_ok=True)
    env = dict(environment)
    env.update(added or {})
    code, _, err = shared.run(tool, '--output', where, *arguments,
                              source, env=env)
    assert code == 0, err
    return where


def the_tree(root):
    trees = [n for n in os.listdir(root)
             if os.path.isdir(os.path.join(root, n))]
    assert len(trees) == 1, trees
    return os.path.join(root, trees[0])


@pytest.mark.parametrize('tool,build', EVERY)
def test_a_pinned_option_makes_two_roots_identical(tool, build, tmpdir):
    source, environment = once(build, tmpdir)
    first = into(tool, source, environment, tmpdir, 'one', None,
                 '--timestamp', '0')
    second = into(tool, source, environment, tmpdir, 'two', None,
                  '--timestamp', '0')
    assert differences(first, second) == []


@pytest.mark.parametrize('tool,build', EVERY)
def test_the_standard_variable_does_the_same(tool, build, tmpdir):
    source, environment = once(build, tmpdir)
    pinned = {'SOURCE_DATE_EPOCH': '0'}
    first = into(tool, source, environment, tmpdir, 'one', pinned)
    second = into(tool, source, environment, tmpdir, 'two', pinned)
    assert differences(first, second) == []


ONE = EVERY[:1]


@pytest.mark.parametrize('tool,build', ONE)
def test_the_option_outranks_the_variable(tool, build, tmpdir):
    """Criterion 4's last sentence.  The family's rule is that every
    environment setting has an option above it, and SOURCE_DATE_EPOCH is
    somebody else's variable besides."""
    source, environment = once(build, tmpdir)
    where = into(tool, source, environment, tmpdir, 'one',
                 {'SOURCE_DATE_EPOCH': '0'},
                 '--timestamp', '2001-02-03T04:05:06')
    assert model.manifest_of(the_tree(where))['generator']['generated'] \
        == '2001-02-03T04:05:06'


@pytest.mark.parametrize('tool,build', ONE)
def test_epoch_seconds_are_read_as_utc(tool, build, tmpdir):
    """A number is the same instant on every host, so a tree pinned to one
    is the same tree wherever it was written.  A local reading would make
    the field depend on the extracting machine's zone, which is the kind of
    thing nobody notices until two checkouts disagree."""
    source, environment = once(build, tmpdir)
    where = into(tool, source, environment, tmpdir, 'one', None,
                 '--timestamp', '0')
    assert model.manifest_of(the_tree(where))['generator']['generated'] \
        == '1970-01-01T00:00:00+00:00'


@pytest.mark.parametrize('tool,build', ONE)
def test_an_unreadable_time_is_a_usage_error(tool, build, tmpdir):
    source, environment = once(build, tmpdir)
    where = os.path.join(str(tmpdir), 'out')
    os.makedirs(where, exist_ok=True)
    code, _, err = shared.run(tool, '--output', where,
                              '--timestamp', 'half past three',
                              source, env=environment)
    assert code == 2, err
    assert 'half past three' in err


# --- the defect two pinned runs found ---------------------------------------

# python-pptx, python-docx and openpyxl each synthesize a core-properties
# part on first access when the package carries none, stamped with the
# clock.  The manifest then reported, as the document's own, a modification
# time the document never carried -- wrong before it was unstable, and
# unstable is only how it was noticed.  Reproduced on 2026-09-17: two runs a
# second apart, one deck, two different `modified` values.
CORE = 'docProps/core.xml'

OOXML = (
    ('pptx-extract', a_pptx_without_core_properties, 'deck'),
    ('docx-extract', a_docx_without_core_properties, 'document'),
    ('xlsx-extract', an_xlsx_without_core_properties, 'workbook'),
)


@pytest.mark.parametrize('tool,build,noun', OOXML)
def test_a_package_with_no_core_properties_records_none(tool, build, noun,
                                                        tmpdir):
    source = build(tmpdir)
    where = os.path.join(str(tmpdir), 'out')
    os.makedirs(where, exist_ok=True)
    code, _, err = shared.run(tool, '--output', where, '--timestamp', '0',
                              source)
    assert code == 0, err
    manifest = model.manifest_of(the_tree(where))
    assert manifest[noun]['core_properties'] == {}


@pytest.mark.parametrize('tool,build,noun', OOXML)
def test_the_properties_a_package_does_carry_are_still_recorded(
        tool, build, noun, tmpdir):
    """The control.  A guard that suppressed the block outright would pass
    the case above and lose every document's real metadata, which is the
    worse defect of the two.

    The package is given a core-properties part here rather than taken from
    a fixture that has one: the suite's own pptx and docx fixtures carry
    none, which is why they were the two that failed when two pinned runs
    were first compared."""
    source = with_core_properties(build(tmpdir), 'A Titled Document',
                                  '2019-03-04T05:06:07Z')
    where = os.path.join(str(tmpdir), 'out')
    os.makedirs(where, exist_ok=True)
    code, _, err = shared.run(tool, '--output', where, '--timestamp', '0',
                              source)
    assert code == 0, err
    recorded = model.manifest_of(the_tree(where))[noun]['core_properties']
    assert recorded.get('title') == 'A Titled Document', recorded
    assert str(recorded.get('modified', '')).startswith('2019-03-04'), recorded


# --- the copy a tree carries is the document that was hashed ---------------

# pptx-extract re-zipped the deck it carried, so `source.pptx` was never the
# input's bytes: its digest disagreed with `source.sha256`, and because the
# re-zip went through the running interpreter's zlib, two launchers on one
# host wrote two different copies of one deck.  A tree whose own recorded
# digest does not match the copy beside it cannot be told from a corrupted
# one.  Every tool that carries a copy of a native input is held to it here;
# a converted legacy input is a different file by design and is not.
CARRIERS = (
    ('pptx-extract', 'source.pptx', ()),
    ('docx-extract', 'source.docx', ()),
    ('xlsx-extract', 'source.xlsx', ()),
    ('pdf-extract', 'source.pdf', ('--source',)),
    ('msg-extract', 'source.msg', ('--source',)),
    ('accdb-extract', 'source.accdb', ('--source',)),
)

BUILDERS = {name: build for name, build, _ in TOOLS}


def digest(path):
    import hashlib
    with open(path, 'rb') as handle:
        return hashlib.sha256(handle.read()).hexdigest()


@pytest.mark.parametrize('tool,carried,arguments', CARRIERS)
def test_the_carried_copy_is_the_hashed_document(tool, carried, arguments,
                                                 tmpdir):
    source, environment = once(BUILDERS[tool], tmpdir)
    where = into(tool, source, environment, tmpdir, 'out', None,
                 '--timestamp', '0', *arguments)
    tree = the_tree(where)
    recorded = model.manifest_of(tree)['source']['sha256']
    assert recorded == digest(source)
    assert digest(os.path.join(tree, carried)) == recorded
