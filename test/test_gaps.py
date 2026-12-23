"""The gap machinery in `extract_for_ai.common`, against its bar.

This is the one module here that imports rather than driving a subprocess,
and the exception is deliberate.  `common.py` is the shared half,
not a tool; it imports cleanly on 3.6, which is what this suite runs on;
and it carries the highest fan-in in the repository, so a failure that
names the function beats one that names whichever tool noticed.

The bar:

  Absence.  A probe that fails returns ABSENT, which is falsy, is not None,
  and is not a default.  A library returning None means it read the
  document and found nothing; ABSENT means nobody could read it.

  Breadth.  Any exception becomes a row.  The surface is undocumented and
  moves between releases -- `python-pptx` alone raises fifteen TypeError
  and twenty-three NotImplementedError -- so a catch that enumerates is a
  catch that will be wrong.

  The row.  Unit, object, access, error type, detail, scope, kind.  The
  access is the string the caller spelled, so the record cannot drift out
  of step with what was attempted.

  Kinds.  A deliberate omission and an unintended one are both counted,
  and are still told apart.
"""

import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

# The shared module, not a tool, so importing it is allowed -- and imported
# rather than importorskip'd, because it sits at a known path inside this
# checkout.  Its absence is a broken tree, and a broken tree that quietly
# drops this module's cases is worse than one that refuses to collect.
from extract_for_ai import common


def test_the_format_version_is_one_positive_integer():
    """The tree format's version, which every manifest carries.  An integer
    because it is compared, not parsed; positive because absence already
    means `written before the format was versioned` and must stay
    distinguishable from any value."""
    assert isinstance(common.FORMAT_VERSION, int)
    assert not isinstance(common.FORMAT_VERSION, bool)
    assert common.FORMAT_VERSION >= 1


class Refuses(object):
    """A library object of the kind these tools actually meet."""

    name = 'Group 7'

    @property
    def click_action(self):
        raise TypeError('a group shape cannot have a click action')

    @property
    def chart_type(self):
        raise IndexError('tuple index out of range')

    @property
    def series(self):
        raise NotImplementedError('series class for c:funnelChart')

    @property
    def text(self):
        return 'read me'

    @property
    def nothing(self):
        return None


SLIDE = common.unit('slide', 4)


# --- absence ---------------------------------------------------------------

def test_absent_is_falsy():
    assert not common.ABSENT


def test_absent_is_not_none():
    assert common.ABSENT is not None


def test_absent_says_what_it_is():
    assert repr(common.ABSENT) == 'ABSENT'


def test_a_read_that_works_returns_the_value():
    gaps = common.Gaps()
    assert gaps.probe(SLIDE, Refuses(), 'text') == 'read me'
    assert len(gaps) == 0


def test_none_from_the_library_is_not_a_gap():
    gaps = common.Gaps()
    assert gaps.probe(SLIDE, Refuses(), 'nothing') is None
    assert len(gaps) == 0


# --- breadth ---------------------------------------------------------------

@pytest.mark.parametrize('path,kind', [
    ('click_action', 'TypeError'),
    ('chart_type', 'IndexError'),
    ('series', 'NotImplementedError'),
    ('absent_attribute', 'AttributeError'),
])
def test_any_exception_becomes_a_row(path, kind):
    gaps = common.Gaps()
    assert gaps.probe(SLIDE, Refuses(), path) is common.ABSENT
    assert len(gaps) == 1
    assert gaps.rows[0]['error'] == kind


def test_a_dotted_path_is_walked_to_the_end():
    gaps = common.Gaps()
    assert gaps.probe(SLIDE, Refuses(), 'click_action.hyperlink.address') \
        is common.ABSENT
    assert gaps.rows[0]['access'] == 'click_action.hyperlink.address'


def test_a_call_that_fails_is_a_row_too():
    gaps = common.Gaps()
    def boom():
        raise NotImplementedError('chart_type() not implemented for FunnelPlot')
    assert gaps.probe_call(SLIDE, 'chart.series', boom, name='Chart 3') \
        is common.ABSENT
    assert gaps.rows[0]['access'] == 'chart.series'
    assert gaps.rows[0]['object'] == 'Chart 3'


def test_a_call_that_works_returns_its_value():
    gaps = common.Gaps()
    assert gaps.probe_call(SLIDE, 'chart.series', lambda: [1, 2]) == [1, 2]
    assert len(gaps) == 0


# --- the row ---------------------------------------------------------------

def test_the_row_carries_the_whole_story():
    gaps = common.Gaps()
    gaps.probe(SLIDE, Refuses(), 'click_action')
    row = gaps.rows[0]
    assert row['unit'] == {'kind': 'slide', 'number': 4}
    assert row['object'] == 'Group 7'
    assert row['access'] == 'click_action'
    assert row['error'] == 'TypeError'
    assert 'cannot have a click action' in row['detail']
    assert row['scope'] == 'shape'
    assert row['kind'] == 'unintended'


def test_the_object_falls_back_to_its_type():
    gaps = common.Gaps()
    gaps.probe(SLIDE, object(), 'anything')
    assert gaps.rows[0]['object'] == 'object'


def test_scope_says_how_much_was_lost():
    gaps = common.Gaps()
    gaps.probe(SLIDE, Refuses(), 'click_action', scope='unit')
    assert gaps.rows[0]['scope'] == 'unit'


def test_a_unit_may_be_named_rather_than_numbered():
    where = common.unit('sheet', name='Q1 actuals')
    assert where == {'kind': 'sheet', 'name': 'Q1 actuals'}


# --- kinds -----------------------------------------------------------------

def test_a_declared_omission_is_counted_and_marked():
    gaps = common.Gaps()
    gaps.declare(SLIDE, 'Media 4', 'media', 'embedded media not extracted')
    row = gaps.rows[0]
    assert row['kind'] == 'declared'
    assert row['error'] is None
    assert row['detail'] == 'embedded media not extracted'
    assert len(gaps) == 1


def test_content_carried_but_unread_is_one_access():
    """A picture written to the tree and never read.  The access is spelled
    once, on the machinery, so five tools cannot spell it five ways."""
    gaps = common.Gaps()
    gaps.uninterpreted(SLIDE, '007-img-01.png',
                       'an image; its content is not in the body')
    row = gaps.rows[0]
    assert row['access'] == 'interpretation'
    assert row['kind'] == 'declared'
    assert row['error'] is None
    assert row['object'] == '007-img-01.png'


def test_content_the_tree_never_carried_is_another():
    """A movie, or an image the file only points at.  A later pass can do
    something about the first kind and nothing about this one, which is why
    a consumer must not have to read English to tell them apart."""
    gaps = common.Gaps()
    gaps.unextracted(SLIDE, 'Media 6', 'embedded media is not extracted')
    row = gaps.rows[0]
    assert row['access'] == 'extraction'
    assert row['kind'] == 'declared'


def test_both_kinds_share_one_array():
    gaps = common.Gaps()
    gaps.declare(SLIDE, 'Media 4', 'media', 'embedded media not extracted')
    gaps.probe(SLIDE, Refuses(), 'click_action')
    assert [row['kind'] for row in gaps] == ['declared', 'unintended']


# --- the exit code ---------------------------------------------------------

def test_five_is_the_strict_exit_code():
    assert common.EXIT_GAPS == 5
    assert common.EXIT_GAPS not in (common.EXIT_OK, common.EXIT_FAIL,
                                    common.EXIT_USAGE, common.EXIT_CONVERT,
                                    common.EXIT_PARSE)


# The shared loop decides on the per-source record, and the record is what a
# tool chose to return.  One tool returned it without the count, accepted
# --strict, and never exited 5.  These drive the loop with a worker of their
# own, since the defect is in the loop's trust and not in any one tool.

def a_run(worker, *argv):
    return common.run('probe-extract', '0', 'PROBE_EXTRACT_TEST_', 'usage',
                      '<file>', worker, argv=list(argv))


def test_a_record_without_a_gap_count_is_refused(capsys):
    def worker(source, options, console):
        return {'source': source, 'destination': 'x'}
    assert a_run(worker, 'a.file') == common.EXIT_FAIL
    err = capsys.readouterr().err
    assert 'gap count' in err
    assert 'probe-extract' in err


def test_the_refusal_does_not_wait_for_strict(capsys):
    def worker(source, options, console):
        return {'source': source, 'destination': 'x'}
    assert a_run(worker, '--strict', 'a.file') == common.EXIT_FAIL


def test_a_record_counting_no_gaps_passes():
    def worker(source, options, console):
        return {'source': source, 'destination': 'x', 'gaps': 0}
    assert a_run(worker, '--strict', 'a.file') == common.EXIT_OK


def test_a_dry_run_record_owes_no_count():
    def worker(source, options, console):
        return {'source': source, 'destination': 'x', 'dry_run': True}
    assert a_run(worker, '--dry-run', 'a.file') == common.EXIT_OK


def test_a_counted_gap_exits_five_only_under_strict():
    def worker(source, options, console):
        return {'source': source, 'destination': 'x', 'gaps': 2}
    assert a_run(worker, 'a.file') == common.EXIT_OK
    assert a_run(worker, '--strict', 'a.file') == common.EXIT_GAPS


# --- attribution -----------------------------------------------------------

def test_a_library_that_is_not_installed_reads_as_unknown():
    assert common.library_versions('no-such-package-anywhere') == \
        {'no-such-package-anywhere': None}


def test_the_generator_block_names_its_libraries():
    made = common.generator('pptx-extract', '1.0.0', body='deck.md',
                            libraries=('pytest',))
    assert 'libraries' in made
    assert 'pytest' in made['libraries']


def test_the_generator_block_omits_libraries_when_none_are_named():
    assert 'libraries' not in common.generator('pdf-extract', '1.0.0')
