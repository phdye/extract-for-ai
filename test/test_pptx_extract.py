"""pptx-extract, against the bar.

Driven through its wrapper, as `test_extractors.py` drives the other five
and for the same reason: the wrapper, the exit codes and the tree on disk
are the whole interface, so they are the whole of what a case can hold the
tool to.

The bar:

  Interface.  --help and --version exit 0, no argument and an unknown option
  are usage errors, a missing file fails and says so, an --output that is not
  a directory is a usage error, and a file that python-pptx cannot open
  exits 4.

  Tree.  The marker names the tool and its `body:` line names the file to
  read first.  The manifest carries the source filename and a digest of the
  bytes that were read, counts the slides, and records the slide geometry --
  a deck is 10 by 7.5 inches or 13.333 by 7.5, and which one it is decides
  how much text a slide was ever meant to hold.  `deck.md` is the whole
  deck; `slide/NNN.md` and `slide/NNN.json` are the same slides retrieval
  sized, and the markdown carries what the slide said.

  Reseeding.  A second run replaces the tree rather than merging into it, a
  directory the tool did not write is refused without --force, and --dry-run
  writes nothing.

  Honesty.  A picture that lives outside the file has no bytes to extract.
  The tree names it anyway, because a reader who is not told is left to read
  the absence as a slide that held nothing.

  Idempotency.  Two consecutive runs produce a byte-identical deck.md.  The
  tree is committed beside the deck it came from, and a tool that churned it
  would make every regeneration look like a change.

  Gaps.  A library refusing one access costs that access, never the deck.  A
  group shape is asked nothing it cannot answer, so it costs nothing and
  records nothing, even when the file puts a click action on the group.  A
  chart whose tag python-pptx cannot map costs its type, and one whose
  series it will not read costs its series; each leaves one row saying so,
  while the slide it sits on, and the slides after it, still extract.
  Every manifest carries the array, empty when the run was clean, beside the
  library version the accesses were refused by.  `--strict` turns any row
  into exit 5; without it the exit code is what it always was.

The decks are assembled here from literal bytes rather than built with
python-pptx, for the same reason the PDF fixtures are: a fixture built with
the library under test owes its shape to the thing it is meant to check, so
a deck the library cannot describe is a deck no case can pose.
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
TOOL = 'pptx-extract'


def wrapper(name):
    return os.path.join(SCRIPTS, name)


def run(*arguments, **keywords):
    """`environment` adds variables to the tool's own, so a case can drive
    the PPTX_EXTRACT_* half of the option plumbing."""
    environment = keywords.pop('environment', None) or {}
    assert not keywords, keywords
    return entry.invoke(TOOL, arguments, environment)


def read(tree, *parts):
    with open(os.path.join(tree, *parts), encoding='utf-8') as handle:
        return handle.read()


def read_bytes(tree, *parts):
    with open(os.path.join(tree, *parts), 'rb') as handle:
        return handle.read()


def manifest_of(tree):
    return json.loads(read(tree, 'manifest.json'))


def digest_of(path):
    with open(path, 'rb') as handle:
        return hashlib.sha256(handle.read()).hexdigest()


pytestmark = pytest.mark.skipif(
    not entry.available(TOOL),
    reason='pptx-extract is not in this tree')


# --- the deck, assembled by hand -------------------------------------------

PML = 'http://schemas.openxmlformats.org/presentationml/2006/main'
DML = 'http://schemas.openxmlformats.org/drawingml/2006/main'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PKG = 'http://schemas.openxmlformats.org/package/2006/relationships'
CTS = 'http://schemas.openxmlformats.org/package/2006/content-types'
CHART = 'http://schemas.openxmlformats.org/drawingml/2006/chart'
CHART_TYPE = ('application/vnd.openxmlformats-officedocument.drawingml'
              '.chart+xml')
OFFICE = 'application/vnd.openxmlformats-officedocument.presentationml'

NAMESPACES = ('xmlns:a="%s" xmlns:r="%s" xmlns:p="%s"' % (DML, REL, PML))
DECLARATION = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'

# A one pixel PNG, so an embedded picture is a real image and not a stub.
PNG = (b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00'
       b'\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\xda'
       b'c\xfc\xcf\xc0P\x0f\x00\x04\x85\x01\x80\x84\xa9\x8c!\x00\x00\x00'
       b'\x00IEND\xaeB`\x82')

# 10 x 7.5 inches, the shape a deck had before widescreen.
DEFAULT_WIDTH = 9144000
DEFAULT_HEIGHT = 6858000


def esc(text):
    return (text.replace('&', '&amp;').replace('<', '&lt;')
            .replace('>', '&gt;').replace('"', '&quot;'))


def relationships(items):
    """`items` is (id, type-suffix, target, external) tuples."""
    out = [DECLARATION, '<Relationships xmlns="%s">' % PKG]
    for identifier, kind, target, external in items:
        mode = ' TargetMode="External"' if external else ''
        out.append('<Relationship Id="%s" Type="%s/%s" Target="%s"%s/>'
                   % (identifier, REL, kind, esc(target), mode))
    out.append('</Relationships>')
    return ''.join(out)


def an_empty_tree():
    return ('<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/>'
            '<p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree>')


def a_text_shape(identifier, name, lines, placeholder=None):
    """A `p:sp`: identity, geometry, and one paragraph per line.

    `placeholder='title'` is what makes python-pptx call the shape the
    slide's title, and so what puts the text in the slide heading rather
    than in the body.  A vertical tab inside a line becomes an `a:br`
    between two runs, which is how PowerPoint writes a soft line break.
    """
    holder = ('<p:ph type="%s"/>' % placeholder) if placeholder else ''
    run = '<a:r><a:rPr lang="en-US" dirty="0"/><a:t>%s</a:t></a:r>'
    paragraphs = ''.join(
        '<a:p>%s</a:p>' % '<a:br/>'.join(run % esc(piece)
                                         for piece in line.split('\v'))
        for line in lines) or '<a:p/>'
    return (
        '<p:sp><p:nvSpPr>'
        '<p:cNvPr id="%d" name="%s"/><p:cNvSpPr><a:spLocks noGrp="1"/>'
        '</p:cNvSpPr><p:nvPr>%s</p:nvPr></p:nvSpPr>'
        '<p:spPr><a:xfrm><a:off x="838200" y="365125"/>'
        '<a:ext cx="7772400" cy="1143000"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
        '<p:txBody><a:bodyPr/><a:lstStyle/>%s</p:txBody></p:sp>'
        % (identifier, esc(name), holder, paragraphs))


def a_linked_picture(identifier, name, description, rel):
    """A picture whose bytes live somewhere else.

    `a:blip` carries `r:link` and no `r:embed`, so the file names an image
    it does not contain -- the case the tool has to report rather than pass
    over.
    """
    return (
        '<p:pic><p:nvPicPr>'
        '<p:cNvPr id="%d" name="%s" descr="%s"/><p:cNvPicPr/><p:nvPr/>'
        '</p:nvPicPr>'
        '<p:blipFill><a:blip r:link="%s"/><a:stretch><a:fillRect/>'
        '</a:stretch></p:blipFill>'
        '<p:spPr><a:xfrm><a:off x="838200" y="1828800"/>'
        '<a:ext cx="3657600" cy="2743200"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'
        % (identifier, esc(name), esc(description), rel))


def an_embedded_picture(identifier, name, description, rel):
    """A picture the file carries: `a:blip` has `r:embed`, so the bytes are
    in the package and the tool writes them out as an asset."""
    descr = (' descr="%s"' % esc(description)) if description else ''
    return (
        '<p:pic><p:nvPicPr>'
        '<p:cNvPr id="%d" name="%s"%s/><p:cNvPicPr/><p:nvPr/>'
        '</p:nvPicPr>'
        '<p:blipFill><a:blip r:embed="%s"/><a:stretch><a:fillRect/>'
        '</a:stretch></p:blipFill>'
        '<p:spPr><a:xfrm><a:off x="838200" y="1828800"/>'
        '<a:ext cx="3657600" cy="2743200"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'
        % (identifier, esc(name), descr, rel))


def a_media_shape(identifier, name, rel):
    """A movie.  `a:videoFile` inside `p:nvPr` is the whole of what makes
    python-pptx call a `p:pic` media rather than a picture, and media is
    what the tool carries no bytes for."""
    return (
        '<p:pic><p:nvPicPr>'
        '<p:cNvPr id="%d" name="%s"/><p:cNvPicPr/>'
        '<p:nvPr><a:videoFile r:link="%s"/></p:nvPr>'
        '</p:nvPicPr>'
        '<p:blipFill><a:blip r:link="%s"/><a:stretch><a:fillRect/>'
        '</a:stretch></p:blipFill>'
        '<p:spPr><a:xfrm><a:off x="838200" y="1828800"/>'
        '<a:ext cx="3657600" cy="2743200"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'
        % (identifier, esc(name), rel, rel))


def a_group(identifier, name, members, click=False):
    """A `p:grpSp` holding shapes of its own.

    The shape python-pptx will not answer a question about: a group cannot
    carry a click action -- PowerPoint puts the action on the members -- and
    the library raises TypeError for any group asked.  `click` writes an
    `a:hlinkClick` on the group's own `p:cNvPr` anyway, as a deck saved by
    some other program may, so the question is one the file seems to invite.
    """
    action = ('<a:hlinkClick r:id="" '
              'action="ppaction://hlinkshowjump?jump=nextslide"/>'
              if click else '')
    return (
        '<p:grpSp><p:nvGrpSpPr>'
        '<p:cNvPr id="%d" name="%s">%s</p:cNvPr><p:cNvGrpSpPr/><p:nvPr/>'
        '</p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="838200" y="1828800"/>'
        '<a:ext cx="3657600" cy="2743200"/>'
        '<a:chOff x="838200" y="1828800"/>'
        '<a:chExt cx="3657600" cy="2743200"/></a:xfrm></p:grpSpPr>'
        '%s</p:grpSp>' % (identifier, esc(name), action, ''.join(members)))


def a_chart_frame(identifier, name, rel):
    """A `p:graphicFrame` pointing at a chart part."""
    return (
        '<p:graphicFrame><p:nvGraphicFramePr>'
        '<p:cNvPr id="%d" name="%s"/><p:cNvGraphicFramePr/><p:nvPr/>'
        '</p:nvGraphicFramePr>'
        '<p:xfrm><a:off x="838200" y="1828800"/>'
        '<a:ext cx="3657600" cy="2743200"/></p:xfrm>'
        '<a:graphic><a:graphicData uri="%s">'
        '<c:chart xmlns:c="%s" xmlns:r="%s" r:id="%s"/>'
        '</a:graphicData></a:graphic></p:graphicFrame>'
        % (identifier, esc(name), CHART, CHART, REL, rel))


def a_frame_without_geometry(identifier, name):
    """A `p:graphicFrame` missing the `p:xfrm` the schema requires.

    python-pptx declares that child `OneAndOnlyOne`, so asking this shape
    where it sits raises before any probe in the shape walk can see it.  It
    stands in for whatever a malformed package does that nobody enumerated:
    the loss is the slide's shapes, not the deck.
    """
    return (
        '<p:graphicFrame><p:nvGraphicFramePr>'
        '<p:cNvPr id="%d" name="%s"/><p:cNvGraphicFramePr/><p:nvPr/>'
        '</p:nvGraphicFramePr>'
        '<a:graphic><a:graphicData uri="%s"/></a:graphic></p:graphicFrame>'
        % (identifier, esc(name), CHART))


def an_untypeable_chart():
    """A chart part whose plot tag python-pptx does not map.

    `c:funnelChart` stands in for the chart types Office grew after that map
    was written.  The library's `iter_xCharts` skips the tag it does not
    know, so `chart.plots` comes back empty and `chart_type` -- the one read
    that used to sit outside every `try` -- raises IndexError.
    """
    return (DECLARATION +
            '<c:chartSpace xmlns:c="%s" xmlns:a="%s" xmlns:r="%s">'
            '<c:chart><c:plotArea><c:layout/>'
            '<c:funnelChart><c:varyColors val="0"/></c:funnelChart>'
            '</c:plotArea></c:chart></c:chartSpace>' % (CHART, DML, REL))


def a_chart_with_unreadable_series():
    """A chart part whose series python-pptx finds but will not read.

    `c:area3DChart` is a plot python-pptx maps, so the chart's type and
    categories read; its series map has no entry for that tag, so reading
    `chart.series` raises NotImplementedError.  That is the data access the
    shape walk once let reach its fatal wrapper, and a 3-D area chart is an
    ordinary Office chart, not an exotic one.
    """
    return (DECLARATION +
            '<c:chartSpace xmlns:c="%s" xmlns:a="%s" xmlns:r="%s">'
            '<c:chart><c:plotArea><c:layout/>'
            '<c:area3DChart><c:grouping val="standard"/>'
            '<c:varyColors val="0"/>'
            '<c:ser><c:idx val="0"/><c:order val="0"/>'
            '<c:cat><c:strLit><c:ptCount val="2"/>'
            '<c:pt idx="0"><c:v>north</c:v></c:pt>'
            '<c:pt idx="1"><c:v>south</c:v></c:pt></c:strLit></c:cat>'
            '<c:val><c:numLit><c:ptCount val="2"/>'
            '<c:pt idx="0"><c:v>1</c:v></c:pt>'
            '<c:pt idx="1"><c:v>2</c:v></c:pt></c:numLit></c:val></c:ser>'
            '<c:axId val="1"/><c:axId val="2"/>'
            '</c:area3DChart>'
            '</c:plotArea></c:chart></c:chartSpace>' % (CHART, DML, REL))


def a_slide(specification, number=1):
    """One `ppt/slides/slideN.xml` and the relationships it needs.

    `specification` is a dict: `title` a string or None, `body` the lines of
    a second shape, `linked_picture` a description string when the slide is
    to carry a picture the file does not hold, `picture` true or a
    description string when it is to carry one the file does hold, `media`
    true for a movie, `group` the lines of the
    shapes inside a `p:grpSp`, `group_click` true when that group is to
    carry a click action of its own, `chart` true when the slide is to hold a
    graphic frame pointing at `ppt/charts/chartN.xml` (`'series'` makes that
    chart one whose series cannot be read rather than one whose type cannot
    be named), and `broken_frame` true when it is to hold a graphic frame the
    library cannot place.
    """
    shapes, rels = [], [('rId1', 'slideLayout',
                         '../slideLayouts/slideLayout1.xml', False)]
    identifier = 2
    if specification.get('title'):
        shapes.append(a_text_shape(identifier, 'Title 1',
                                   [specification['title']], 'title'))
        identifier += 1
    if specification.get('body'):
        shapes.append(a_text_shape(identifier, 'Content Placeholder 2',
                                   specification['body']))
        identifier += 1
    described = specification.get('linked_picture')
    if described:
        rels.append(('rId2', 'image', 'https://example.invalid/chart.png',
                     True))
        shapes.append(a_linked_picture(identifier, 'Picture 3', described,
                                       'rId2'))
        identifier += 1
    embedded = specification.get('picture')
    if embedded:
        rels.append(('rId5', 'image', '../media/image1.png', False))
        shapes.append(an_embedded_picture(
            identifier, 'Picture 4',
            None if embedded is True else embedded, 'rId5'))
        identifier += 1
    if specification.get('media'):
        rels.append(('rId6', 'video', 'https://example.invalid/clip.mp4',
                     True))
        shapes.append(a_media_shape(identifier, 'Media 6', 'rId6'))
        identifier += 1
    grouped = specification.get('group')
    if grouped:
        members = []
        for offset, line in enumerate(grouped):
            members.append(a_text_shape(identifier + 1 + offset,
                                        'Grouped Shape %d' % (offset + 1),
                                        [line]))
        shapes.append(a_group(identifier, 'Group 9', members,
                              click=specification.get('group_click', False)))
        identifier += 1 + len(grouped)
    if specification.get('broken_frame'):
        shapes.append(a_frame_without_geometry(identifier, 'Diagram 5'))
        identifier += 1
    if specification.get('chart'):
        rels.append(('rId3', 'chart', '../charts/chart%d.xml' % number,
                     False))
        shapes.append(a_chart_frame(identifier, 'Chart 4', 'rId3'))
        identifier += 1
    tree = an_empty_tree().replace(
        '</p:spTree>', ''.join(shapes) + '</p:spTree>')
    return (DECLARATION + '<p:sld %s><p:cSld>%s</p:cSld></p:sld>'
            % (NAMESPACES, tree), rels)


LAYOUT_NAME = 'Title and Content'

CLR_MAP = ('<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" '
           'accent1="accent1" accent2="accent2" accent3="accent3" '
           'accent4="accent4" accent5="accent5" accent6="accent6" '
           'hlink="hlink" folHlink="folHlink"/>')


ONE_SLIDE = ({'title': 'The Only Slide',
              'body': ['a first bullet', 'a second bullet']},)


def a_deck(tmpdir, name='deck.pptx', slides=ONE_SLIDE,
           width=DEFAULT_WIDTH, height=DEFAULT_HEIGHT):
    """A .pptx assembled part by part: the smallest package python-pptx will
    open, plus one slide part per entry in `slides`."""
    count = len(slides)
    parts = {}

    charted = [n for n, one in enumerate(slides, start=1) if one.get('chart')]
    pictured = [n for n, one in enumerate(slides, start=1)
                if one.get('picture')]
    overrides = ''.join(
        '<Override PartName="/ppt/slides/slide%d.xml" '
        'ContentType="%s.slide+xml"/>' % (n, OFFICE)
        for n in range(1, count + 1))
    overrides += ''.join(
        '<Override PartName="/ppt/charts/chart%d.xml" ContentType="%s"/>'
        % (n, CHART_TYPE) for n in charted)
    parts['[Content_Types].xml'] = (
        DECLARATION + '<Types xmlns="%s">'
        '<Default Extension="rels" ContentType="application/'
        'vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/ppt/presentation.xml" '
        'ContentType="%s.presentation.main+xml"/>'
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" '
        'ContentType="%s.slideMaster+xml"/>'
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" '
        'ContentType="%s.slideLayout+xml"/>%s</Types>'
        % (CTS, OFFICE, OFFICE, OFFICE, overrides))

    parts['_rels/.rels'] = relationships(
        [('rId1', 'officeDocument', 'ppt/presentation.xml', False)])

    slide_ids = ''.join('<p:sldId id="%d" r:id="rId%d"/>' % (255 + n, 1 + n)
                        for n in range(1, count + 1))
    parts['ppt/presentation.xml'] = (
        DECLARATION + '<p:presentation %s>'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/>'
        '</p:sldMasterIdLst><p:sldIdLst>%s</p:sldIdLst>'
        '<p:sldSz cx="%d" cy="%d"/><p:notesSz cx="6858000" cy="9144000"/>'
        '</p:presentation>' % (NAMESPACES, slide_ids, width, height))

    parts['ppt/_rels/presentation.xml.rels'] = relationships(
        [('rId1', 'slideMaster', 'slideMasters/slideMaster1.xml', False)]
        + [('rId%d' % (1 + n), 'slide', 'slides/slide%d.xml' % n, False)
           for n in range(1, count + 1)])

    parts['ppt/slideMasters/slideMaster1.xml'] = (
        DECLARATION + '<p:sldMaster %s><p:cSld>%s</p:cSld>%s'
        '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/>'
        '</p:sldLayoutIdLst></p:sldMaster>'
        % (NAMESPACES, an_empty_tree(), CLR_MAP))
    parts['ppt/slideMasters/_rels/slideMaster1.xml.rels'] = relationships(
        [('rId1', 'slideLayout', '../slideLayouts/slideLayout1.xml', False)])

    parts['ppt/slideLayouts/slideLayout1.xml'] = (
        DECLARATION + '<p:sldLayout %s type="obj" preserve="1">'
        '<p:cSld name="%s">%s</p:cSld></p:sldLayout>'
        % (NAMESPACES, LAYOUT_NAME, an_empty_tree()))
    parts['ppt/slideLayouts/_rels/slideLayout1.xml.rels'] = relationships(
        [('rId1', 'slideMaster', '../slideMasters/slideMaster1.xml', False)])

    for number, specification in enumerate(slides, start=1):
        xml, rels = a_slide(specification, number)
        parts['ppt/slides/slide%d.xml' % number] = xml
        parts['ppt/slides/_rels/slide%d.xml.rels' % number] = (
            relationships(rels))

    for number in charted:
        parts['ppt/charts/chart%d.xml' % number] = (
            a_chart_with_unreadable_series()
            if slides[number - 1]['chart'] == 'series'
            else an_untypeable_chart())

    if pictured:
        # One media part serves every slide that wants a picture: the
        # cases are about what the manifest says, not about telling two
        # images apart.
        parts['ppt/media/image1.png'] = PNG
        parts['[Content_Types].xml'] = parts['[Content_Types].xml'].replace(
            '<Default Extension="xml"',
            '<Default Extension="png" ContentType="image/png"/>'
            '<Default Extension="xml"')

    path = os.path.join(str(tmpdir), name)
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as archive:
        for member, payload in sorted(parts.items()):
            archive.writestr(member, payload if isinstance(payload, bytes)
                             else payload.encode('utf-8'))
    return path


def extracted(tmpdir, path, *arguments):
    code, _, err = run(*(list(arguments) + [path]))
    assert code == 0, err
    stem = os.path.splitext(os.path.basename(path))[0].lower()
    return os.path.join(str(tmpdir), stem)


def several(count):
    return [{'title': 'Slide %d' % n,
             'body': ['point %d.1' % n, 'point %d.2' % n]}
            for n in range(1, count + 1)]


# --- the interface ---------------------------------------------------------

def test_help_exits_zero():
    code, out, _ = run('--help')
    assert code == 0
    assert 'Usage:' in out


def test_version_exits_zero():
    code, out, _ = run('--version')
    assert code == 0
    assert out.strip().startswith(TOOL + ' ')


def test_no_input_is_a_usage_error():
    assert run()[0] == 2


def test_an_unknown_option_is_a_usage_error():
    assert run('--nonsense')[0] == 2


def test_a_missing_file_fails(tmpdir):
    code, _, err = run(os.path.join(str(tmpdir), 'absent.pptx'))
    assert code == 1
    assert 'no such file' in err


def test_an_output_that_is_not_a_directory_is_a_usage_error(tmpdir):
    assert run('-o', os.path.join(str(tmpdir), 'nope'), 'anything')[0] == 2


def test_a_file_that_is_not_a_deck_exits_four(tmpdir):
    path = os.path.join(str(tmpdir), 'broken.pptx')
    with open(path, 'w') as handle:
        handle.write('not a pptx at all')
    assert run(path)[0] == 4


def test_a_file_of_a_kind_the_tool_does_not_read_is_a_usage_error(tmpdir):
    """The extension decides before the bytes do, so a .txt is a usage error
    and not the exit 4 an unreadable .pptx earns."""
    path = os.path.join(str(tmpdir), 'notes.txt')
    with open(path, 'w') as handle:
        handle.write('prose')
    code, _, err = run(path)
    assert code == 2
    assert 'not a PowerPoint file' in err


# --- the tree --------------------------------------------------------------

def test_a_deck_becomes_one_tree(tmpdir):
    tree = extracted(tmpdir, a_deck(tmpdir))
    for name in ('.pptx-extract', 'deck.md', 'manifest.json', 'slide',
                 'asset'):
        assert os.path.exists(os.path.join(tree, name)), name


def test_the_marker_names_the_tool_and_the_file_to_read_first(tmpdir):
    """A tree found on its own says which tool owns it and where to start."""
    marker = read(extracted(tmpdir, a_deck(tmpdir)), '.pptx-extract')
    assert TOOL in marker
    assert 'body: deck.md' in marker.splitlines()


def test_the_manifest_records_the_source(tmpdir):
    """The filename, because the path is relative to wherever the tool ran;
    the digest, because that is what says the tree came from this deck."""
    path = a_deck(tmpdir, name='quarterly.pptx')
    source = manifest_of(extracted(tmpdir, path))['source']
    assert source['filename'] == 'quarterly.pptx'
    assert source['sha256'] == digest_of(path)
    # And no path at all: one carried the absolute name of whatever machine
    # the run happened on into a tree meant to travel.
    assert 'path' not in source, sorted(source)


def test_the_manifest_carries_the_format_version(tmpdir):
    path = a_deck(tmpdir, name='quarterly.pptx')
    assert manifest_of(extracted(tmpdir, path))['format_version'] == 1


def test_the_manifest_counts_the_slides(tmpdir):
    manifest = manifest_of(extracted(tmpdir, a_deck(tmpdir,
                                                    slides=several(3))))
    assert manifest['deck']['slide_count'] == 3
    assert [s['number'] for s in manifest['slides']] == [1, 2, 3]


def test_the_manifest_records_the_slide_geometry(tmpdir):
    deck = manifest_of(extracted(tmpdir, a_deck(tmpdir)))['deck']
    assert deck['slide_width_in'] == 10.0
    assert deck['slide_height_in'] == 7.5


def test_widescreen_geometry_is_recorded_as_such(tmpdir):
    """13.333 by 7.5 is the modern default, and how wide a slide was tells a
    reader how much text it was ever meant to hold."""
    deck = manifest_of(extracted(tmpdir, a_deck(tmpdir, width=12192000)))[
        'deck']
    assert deck['slide_width_in'] == 13.333
    assert deck['slide_height_in'] == 7.5


def test_every_slide_becomes_a_pair_of_files(tmpdir):
    tree = extracted(tmpdir, a_deck(tmpdir, slides=several(3)))
    assert sorted(os.listdir(os.path.join(tree, 'slide'))) == [
        '001.json', '001.md', '002.json', '002.md', '003.json', '003.md']


def test_the_slide_markdown_carries_the_slide_text(tmpdir):
    """The heading is the title placeholder; the bullets are everything
    else.  A slide file that named the slide but dropped what it said would
    be an index entry, not a retrieval unit."""
    tree = extracted(tmpdir, a_deck(tmpdir, slides=several(2)))
    body = read(tree, 'slide', '002.md')
    assert body.startswith('# Slide 2: Slide 2')
    assert '- point 2.1' in body
    assert '- point 2.2' in body


def test_the_deck_body_holds_the_whole_deck(tmpdir):
    tree = extracted(tmpdir, a_deck(tmpdir, slides=several(3)))
    body = read(tree, 'deck.md')
    for number in (1, 2, 3):
        assert '## Slide %d: Slide %d' % (number, number) in body
        assert '- point %d.1' % number in body


def test_a_soft_break_in_a_slide_title_is_a_space_in_its_heading(tmpdir):
    """PowerPoint's in-shape line break reaches python-pptx as a vertical
    tab.  Left in the heading it is a space to a renderer and a line break
    to `str.splitlines()`, which reads the tail of the title as prose under
    it.  The heading is one line, so the break becomes a space."""
    title = 'Ledger Boundary Systems\vKnowledge Transfer Series\vSession 1'
    tree = extracted(tmpdir, a_deck(tmpdir, slides=(
        {'title': title, 'body': ['a first bullet']},)))
    whole = ('Slide 1: Ledger Boundary Systems Knowledge Transfer Series '
             'Session 1')
    assert ('## %s\n' % whole) in read(tree, 'deck.md')
    assert read(tree, 'slide', '001.md').startswith('# %s\n' % whole)
    assert '\v' not in read(tree, 'deck.md')
    assert '\v' not in read(tree, 'slide', '001.json')


def test_the_manifest_points_at_the_per_slide_files(tmpdir):
    tree = extracted(tmpdir, a_deck(tmpdir, slides=several(2)))
    for entry in manifest_of(tree)['slides']:
        assert os.path.exists(os.path.join(tree, entry['markdown']))
        assert os.path.exists(os.path.join(tree, entry['json']))


def test_the_output_directory_is_honoured(tmpdir):
    elsewhere = os.path.join(str(tmpdir), 'out')
    os.mkdir(elsewhere)
    path = a_deck(tmpdir)
    code, _, err = run('-o', elsewhere, path)
    assert code == 0, err
    assert os.path.exists(os.path.join(elsewhere, 'deck', 'deck.md'))
    assert not os.path.exists(os.path.join(str(tmpdir), 'deck'))


# --- reseeding -------------------------------------------------------------

def test_a_second_run_replaces_the_tree(tmpdir):
    """Reseeded, not merged into: a file from a previous shape of the deck
    that survived would be a claim about the deck that is no longer true."""
    path = a_deck(tmpdir, slides=several(3))
    tree = extracted(tmpdir, path)
    stray = os.path.join(tree, 'slide', '004.md')
    with open(stray, 'w') as handle:
        handle.write('a slide that is no longer there\n')
    assert run(path)[0] == 0
    assert not os.path.exists(stray)


def test_a_tree_the_tool_did_not_write_is_refused(tmpdir):
    path = a_deck(tmpdir)
    os.mkdir(os.path.join(str(tmpdir), 'deck'))
    code, _, err = run(path)
    assert code == 1 and '--force' in err


def test_a_tree_carrying_the_legacy_marker_is_ours(tmpdir):
    """The tool was called deck-extract until 2026-09-10.  A tree it wrote
    carries .deck-extract, and demanding --force for it would punish a user
    who changed nothing.  Accepted for one release."""
    path = a_deck(tmpdir)
    stale = os.path.join(str(tmpdir), 'deck')
    os.mkdir(stale)
    with open(os.path.join(stale, '.deck-extract'), 'w') as handle:
        handle.write('Written by deck-extract 1.0.0.\nbody: deck.md\n')
    assert run(path)[0] == 0


def test_replacing_a_legacy_tree_leaves_only_the_new_marker(tmpdir):
    path = a_deck(tmpdir)
    stale = os.path.join(str(tmpdir), 'deck')
    os.mkdir(stale)
    with open(os.path.join(stale, '.deck-extract'), 'w') as handle:
        handle.write('Written by deck-extract 1.0.0.\nbody: deck.md\n')
    assert run(path)[0] == 0
    assert os.path.exists(os.path.join(stale, '.pptx-extract'))
    assert not os.path.exists(os.path.join(stale, '.deck-extract'))


def test_force_replaces_a_tree_the_tool_did_not_write(tmpdir):
    path = a_deck(tmpdir)
    foreign = os.path.join(str(tmpdir), 'deck')
    os.mkdir(foreign)
    with open(os.path.join(foreign, 'notes.txt'), 'w') as handle:
        handle.write('somebody else was here\n')
    assert run('--force', path)[0] == 0
    assert not os.path.exists(os.path.join(foreign, 'notes.txt'))
    assert os.path.exists(os.path.join(foreign, 'deck.md'))


def test_a_dry_run_writes_nothing(tmpdir):
    path = a_deck(tmpdir)
    code, _, err = run('--dry-run', path)
    assert code == 0, err
    assert not os.path.exists(os.path.join(str(tmpdir), 'deck'))


# --- honesty ---------------------------------------------------------------

LINKED = 'A chart nobody exported'


def a_deck_with_a_linked_picture(tmpdir):
    return a_deck(tmpdir, slides=[
        {'title': 'Results', 'body': ['the number went up'],
         'linked_picture': LINKED}])


def test_a_linked_picture_is_named_in_the_body(tmpdir):
    """The deck names an image it does not contain.  Rendering the slide
    without it would present a gap as a slide that simply held less."""
    tree = extracted(tmpdir, a_deck_with_a_linked_picture(tmpdir))
    body = read(tree, 'deck.md')
    assert LINKED in body
    assert 'linked image, no bytes in the file' in body


def test_a_linked_picture_is_recorded_in_the_slide_json(tmpdir):
    tree = extracted(tmpdir, a_deck_with_a_linked_picture(tmpdir))
    with open(os.path.join(tree, 'slide', '001.json'),
              encoding='utf-8') as handle:
        shapes = json.load(handle)['shapes']
    pictures = [shape for shape in shapes if 'picture' in shape]
    assert len(pictures) == 1
    assert pictures[0]['picture'] == {
        'note': 'linked image, no bytes in the file'}
    assert pictures[0]['alt_text'] == LINKED


def test_a_linked_picture_is_reported_while_it_runs(tmpdir):
    """Named in the tree and said out loud, because the run is where a
    person is still in a position to go and find the missing file."""
    code, _, err = run(a_deck_with_a_linked_picture(tmpdir))
    assert code == 0
    assert 'is linked, not embedded' in err


# --- idempotency -----------------------------------------------------------

def test_two_runs_produce_the_same_deck_body(tmpdir):
    """The tree is committed beside the deck it came from.  A body that
    differed run to run would make every regeneration look like a change and
    teach a reviewer to stop reading the diff."""
    path = a_deck(tmpdir, slides=several(3))
    tree = extracted(tmpdir, path)
    first = read_bytes(tree, 'deck.md')
    assert run(path)[0] == 0
    assert read_bytes(tree, 'deck.md') == first


def test_two_runs_produce_the_same_slide_files(tmpdir):
    path = a_deck(tmpdir, slides=several(2))
    tree = extracted(tmpdir, path)
    first = {name: read_bytes(tree, 'slide', name)
             for name in os.listdir(os.path.join(tree, 'slide'))}
    assert run(path)[0] == 0
    assert {name: read_bytes(tree, 'slide', name)
            for name in os.listdir(os.path.join(tree, 'slide'))} == first


# --- gaps: a group shape ---------------------------------------------------

GROUPED = ({'title': 'Architecture',
            'body': ['the diagram below'],
            'group': ['the left hand box', 'the right hand box']},
           {'title': 'After', 'body': ['the slide behind the group']})


def test_a_grouped_shape_does_not_cost_the_deck(tmpdir):
    """The reproduction.  python-pptx raises TypeError for `click_action` on
    any group, because a group cannot carry one; the tool used to ask every
    shape, and one grouped diagram discarded the whole deck."""
    path = a_deck(tmpdir, slides=GROUPED)
    code, _, err = run(path)
    assert code == 0, err
    tree = os.path.join(str(tmpdir), 'deck')
    assert os.path.exists(os.path.join(tree, 'slide', '001.md'))
    assert os.path.exists(os.path.join(tree, 'slide', '002.md'))


def test_a_grouped_shape_records_no_gap(tmpdir):
    """Nothing is lost, so nothing is recorded: the fix is not to ask a
    group a question it cannot answer, and an access never attempted is not
    a gap."""
    tree = extracted(tmpdir, a_deck(tmpdir, slides=GROUPED))
    assert manifest_of(tree)['gaps'] == []


def test_the_members_of_a_group_reach_the_body(tmpdir):
    """The deck survives with the group's contents, not merely with the
    slides either side of it."""
    body = read(extracted(tmpdir, a_deck(tmpdir, slides=GROUPED)), 'deck.md')
    assert '**Group: Group 9**' in body
    assert '- the left hand box' in body
    assert '- the right hand box' in body


# --- gaps: a chart the library cannot type ---------------------------------

CHART_TEXT = 'the text beside the chart'


def a_deck_with_an_untypeable_chart(tmpdir):
    return a_deck(tmpdir, slides=[
        {'title': 'Funnel', 'body': [CHART_TEXT], 'chart': True}])


def test_an_untypeable_chart_does_not_cost_the_deck(tmpdir):
    """The reproduction.  `chart.chart_type` sat outside every `try` in the
    chart branch, and a chart tag python-pptx cannot map makes it raise; the
    deck used to go with it."""
    path = a_deck_with_an_untypeable_chart(tmpdir)
    code, _, err = run(path)
    assert code == 0, err
    assert CHART_TEXT in read(os.path.join(str(tmpdir), 'deck'),
                              'slide', '001.md')


def test_an_untypeable_chart_is_exactly_one_gap(tmpdir):
    """One refused access, one row, naming what was asked and how much of
    the deck went with it."""
    gaps = manifest_of(extracted(
        tmpdir, a_deck_with_an_untypeable_chart(tmpdir)))['gaps']
    assert len(gaps) == 1
    assert gaps[0]['access'] == 'chart_type'
    assert gaps[0]['scope'] == 'shape'
    assert gaps[0]['unit'] == {'kind': 'slide', 'number': 1}
    assert gaps[0]['object'] == 'Chart 4'
    assert gaps[0]['kind'] == 'unintended'
    assert gaps[0]['error'] == 'IndexError'


def test_the_rest_of_the_chart_shape_still_extracts(tmpdir):
    """A refused property costs that property.  The shape keeps its place in
    the slide, and the type reads as null rather than as a guess."""
    tree = extracted(tmpdir, a_deck_with_an_untypeable_chart(tmpdir))
    with open(os.path.join(tree, 'slide', '001.json'),
              encoding='utf-8') as handle:
        shapes = json.load(handle)['shapes']
    charts = [shape for shape in shapes if 'chart' in shape]
    assert len(charts) == 1
    assert charts[0]['chart']['type'] is None
    assert charts[0]['chart']['categories'] == []
    assert charts[0]['chart']['series'] == []


def test_the_run_report_counts_the_gaps(tmpdir):
    """Said while a person is still in a position to act on it, as well as
    written where a reader will find it months later."""
    code, _, err = run(a_deck_with_an_untypeable_chart(tmpdir))
    assert code == 0
    assert '1 gap' in err


# --- gaps: the deck the report described ------------------------------------

# A grouped diagram whose group carries a click action of its own, then a
# chart whose series python-pptx will not read, then a slide behind both.
# Each of the first two once cost the whole deck.
BOTH = ({'title': 'Architecture', 'body': ['the diagram below'],
         'group': ['the left hand box', 'the right hand box'],
         'group_click': True},
        {'title': 'Volume', 'body': [CHART_TEXT], 'chart': 'series'},
        {'title': 'After', 'body': ['the slide behind both']})


def test_a_group_with_a_click_action_and_unreadable_series_keep_the_deck(
        tmpdir):
    """The reproduction for both faults at once: every slide comes out, the
    last included."""
    path = a_deck(tmpdir, slides=BOTH)
    code, _, err = run(path)
    assert code == 0, err
    tree = os.path.join(str(tmpdir), 'deck')
    assert sorted(os.listdir(os.path.join(tree, 'slide'))) == [
        '001.json', '001.md', '002.json', '002.md', '003.json', '003.md']
    assert 'the slide behind both' in read(tree, 'slide', '003.md')
    assert CHART_TEXT in read(tree, 'slide', '002.md')
    assert '- the right hand box' in read(tree, 'deck.md')


def test_unreadable_series_are_exactly_one_gap(tmpdir):
    """The chart's series raise NotImplementedError, the exception the
    original catch tuples left out.  One row, for the series alone; the
    group's click action is never asked, so it adds none."""
    gaps = manifest_of(extracted(tmpdir, a_deck(tmpdir, slides=BOTH)))['gaps']
    assert len(gaps) == 1
    assert gaps[0]['access'] == 'series'
    assert gaps[0]['error'] == 'NotImplementedError'
    assert gaps[0]['object'] == 'Chart 4'
    assert gaps[0]['unit'] == {'kind': 'slide', 'number': 2}
    assert gaps[0]['scope'] == 'shape'


def test_a_chart_keeps_what_it_could_read_beside_unreadable_series(tmpdir):
    """A refused read costs that read: the type and the categories, read
    before the series were refused, are still in the record."""
    tree = extracted(tmpdir, a_deck(tmpdir, slides=BOTH))
    with open(os.path.join(tree, 'slide', '002.json'),
              encoding='utf-8') as handle:
        shapes = json.load(handle)['shapes']
    charts = [shape['chart'] for shape in shapes if 'chart' in shape]
    assert len(charts) == 1
    assert charts[0]['type'] is not None
    assert charts[0]['categories'] == ['north', 'south']
    assert charts[0]['series'] == []


def test_a_group_click_action_is_not_reported_as_a_link(tmpdir):
    """The group's own action is not read, so the group record carries no
    `click_url`; what it holds is its members."""
    tree = extracted(tmpdir, a_deck(tmpdir, slides=BOTH))
    with open(os.path.join(tree, 'slide', '001.json'),
              encoding='utf-8') as handle:
        shapes = json.load(handle)['shapes']
    groups = [shape for shape in shapes if 'children' in shape]
    assert len(groups) == 1
    assert 'click_url' not in groups[0]
    assert len(groups[0]['children']) == 2


# --- gaps: the manifest and --strict ---------------------------------------

def test_the_manifest_always_carries_a_gaps_array(tmpdir):
    """Always present, empty on a clean run.  A manifest with no key at all
    predates the array and means unknown, which is not the same as none."""
    assert manifest_of(extracted(tmpdir, a_deck(tmpdir)))['gaps'] == []


def test_the_generator_names_the_library_it_read_with(tmpdir):
    """A gap belongs to the release that refused the access, not to the
    format, so the tree records which release that was."""
    generator = manifest_of(extracted(tmpdir, a_deck(tmpdir)))['generator']
    assert 'python-pptx' in generator['libraries']
    assert generator['libraries']['python-pptx']


# --- content the tree carries but does not read -----------------------------

def a_deck_with_a_picture(tmpdir, description=None):
    return a_deck(tmpdir, slides=[{'title': 'Pictured',
                                   'picture': description or True}])


def rows_for(tree, access):
    return [row for row in manifest_of(tree)['gaps']
            if row['access'] == access]


def test_an_extracted_picture_is_declared_as_uninterpreted(tmpdir):
    """The bytes reach the tree and their content does not.  A consumer
    reading the body finds a filename where the diagram was, and this row
    is the only thing that tells it so."""
    tree = extracted(tmpdir, a_deck_with_a_picture(tmpdir))
    images = [asset['asset'] for asset in manifest_of(tree)['assets']
              if asset['kind'] == 'image']
    assert len(images) == 1
    rows = rows_for(tree, 'interpretation')
    assert len(rows) == 1
    assert rows[0]['object'] == images[0]
    assert rows[0]['kind'] == 'declared'
    assert rows[0]['error'] is None
    assert rows[0]['unit'] == {'kind': 'slide', 'number': 1}
    assert rows[0]['scope'] == 'shape'


def test_the_authors_description_does_not_settle_the_picture(tmpdir):
    """Alt text is a label the author wrote, and the body already carries
    it.  Nothing read the image, so the row stands."""
    tree = extracted(tmpdir, a_deck_with_a_picture(tmpdir, 'a funnel'))
    assert len(rows_for(tree, 'interpretation')) == 1


def test_strict_exits_five_on_a_deck_holding_a_picture(tmpdir):
    """The consequence, stated where somebody will find it: a deck with one
    photograph in it is a deck the tool did not wholly read."""
    assert run('--strict', a_deck_with_a_picture(tmpdir))[0] == 5


def test_an_embedded_media_shape_is_declared_as_unextracted(tmpdir):
    """A movie's bytes never reach the tree at all, which is a different
    loss from a picture's and gets its own access."""
    tree = extracted(tmpdir, a_deck(tmpdir,
                                    slides=[{'title': 'Clip', 'media': True}]))
    rows = rows_for(tree, 'extraction')
    assert len(rows) == 1
    assert rows[0]['kind'] == 'declared'
    assert rows[0]['unit'] == {'kind': 'slide', 'number': 1}
    assert 'media' in rows[0]['detail']
    assert rows_for(tree, 'interpretation') == []


def test_a_linked_picture_is_declared_as_unextracted(tmpdir):
    """Named in the file, absent from it.  It used to be a sentence in a
    private array and a note in the slide JSON, neither of which a consumer
    counting what it did not get would look at."""
    tree = extracted(tmpdir, a_deck_with_a_linked_picture(tmpdir))
    rows = rows_for(tree, 'extraction')
    assert len(rows) == 1
    assert rows[0]['kind'] == 'declared'


def test_a_chart_csv_is_not_a_gap(tmpdir):
    """A table rendered to CSV is the content, transposed.  The rows are in
    the tree and a reader can have them."""
    tree = extracted(tmpdir, a_deck(tmpdir, slides=[{'title': 'Numbers',
                                                     'chart': True}]))
    assert rows_for(tree, 'interpretation') == []


def test_a_clean_deck_exits_zero_under_strict(tmpdir):
    code, _, err = run('--strict', a_deck(tmpdir, slides=several(2)))
    assert code == 0, err


def test_strict_turns_a_gap_into_exit_five(tmpdir):
    assert run('--strict', a_deck_with_an_untypeable_chart(tmpdir))[0] == 5


def test_without_strict_the_same_deck_exits_zero(tmpdir):
    """The published contract does not move: zero still means the tool
    rendered the deck, and a caller has to ask for the stronger reading."""
    assert run(a_deck_with_an_untypeable_chart(tmpdir))[0] == 0


def test_the_environment_can_ask_for_strict(tmpdir):
    path = a_deck_with_an_untypeable_chart(tmpdir)
    assert run(path, environment={'PPTX_EXTRACT_STRICT': '1'})[0] == 5


def test_the_command_line_outranks_the_environment(tmpdir):
    path = a_deck_with_an_untypeable_chart(tmpdir)
    assert run('--no-strict', path,
               environment={'PPTX_EXTRACT_STRICT': 'yes'})[0] == 0


# --- gaps: a failure scoped to the slide -----------------------------------

UNREADABLE = ({'title': 'Diagram', 'body': ['what the diagram shows'],
               'broken_frame': True},
              {'title': 'After', 'body': ['the slide behind it']})


def test_a_shape_the_walk_cannot_read_costs_that_slide_only(tmpdir):
    """The middle scope.  Something no probe saw refuses, and the cost is
    the slide's shapes: the deck, the other slides and this slide's own
    heading are all still written."""
    tree = extracted(tmpdir, a_deck(tmpdir, slides=UNREADABLE))
    assert read(tree, 'slide', '001.md').startswith('# Slide 1: Diagram')
    assert 'the slide behind it' in read(tree, 'slide', '002.md')


def test_a_slide_the_walk_could_not_finish_is_one_gap_scoped_to_it(tmpdir):
    gaps = manifest_of(extracted(tmpdir,
                                 a_deck(tmpdir, slides=UNREADABLE)))['gaps']
    assert len(gaps) == 1
    assert gaps[0]['scope'] == 'unit'
    assert gaps[0]['unit'] == {'kind': 'slide', 'number': 1}
    assert gaps[0]['access'] == 'shapes'


def test_a_slide_short_of_its_shapes_is_marked_partial(tmpdir):
    """A reader comparing the index against the slide files needs to be told
    which of them is short of what the deck holds."""
    manifest = manifest_of(extracted(tmpdir, a_deck(tmpdir,
                                                    slides=UNREADABLE)))
    assert manifest['slides'][0].get('partial') is True
    assert manifest['slides'][1].get('partial') is None
