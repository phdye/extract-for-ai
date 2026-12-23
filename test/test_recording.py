"""The screencast tool's decisions, reached directly.

`extract_for_ai.recording` takes values and returns values: no pixels, no
programs, no tree.  It is not a tool, so it is imported here the way
`test_gaps.py` imports the shared half, and each rule is held to its
contract by calling it.  The tool itself is certified through its wrapper
in `test_screencast_extract.py`.

Property cases use Hypothesis.  The rules that read OCR text -- stitching,
grouping, the status-bar readers -- take text from a picture of somebody
else's screen, so they are also driven with arbitrary text and must not
raise.
"""

import os
import re
import sys

import pytest
from hypothesis import given, settings, strategies as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

from extract_for_ai import recording as r                     # noqa: E402

HASHES = st.lists(st.integers(min_value=0, max_value=(1 << 1024) - 1),
                  max_size=60)


# --- distinct states --------------------------------------------------------

@given(st.integers(min_value=0, max_value=(1 << 1024) - 1),
       st.integers(min_value=0, max_value=(1 << 1024) - 1))
def test_hamming_is_a_distance(a, b):
    assert r.hamming(a, a) == 0
    assert r.hamming(a, b) == r.hamming(b, a)
    assert 0 <= r.hamming(a, b) <= 1024


@given(HASHES, st.integers(min_value=0, max_value=1024))
def test_runs_partition_the_frames_in_order(hashes, threshold):
    found = r.runs(hashes, threshold)
    covered = [i for first, last in found for i in range(first, last + 1)]
    assert covered == list(range(len(hashes)))
    for first, last in found:
        for index in range(first, last + 1):
            assert r.hamming(hashes[index], hashes[first]) <= threshold


def test_runs_compare_with_the_first_frame_not_the_previous():
    """A slow scroll: each frame 30 bits from the one before, 60 from the
    one two back.  Chained, it would be one run."""
    frames = [0, (1 << 30) - 1, (1 << 60) - 1, (1 << 90) - 1]
    assert r.runs(frames, 40) == [(0, 1), (2, 3)]


def test_runs_of_nothing_and_a_negative_threshold():
    assert r.runs([]) == []
    with pytest.raises(ValueError):
        r.runs([1, 2], -1)


@pytest.mark.parametrize('text,expected', [
    ('Slide 4 of 13   Notes', (4, 13)),
    ('SLIDE 2 0f 3', (2, 3)),
    ('Slide4of13 Notes', (4, 13)),
    ('Slide 14 of 13', None),
    ('Slide 0 of 3', None),
    ('4758 words', None),
    ('', None),
    (None, None),
])
def test_slide_of(text, expected):
    assert r.slide_of(text) == expected


def state(number, application='powerpoint', announcement=None, start=0,
          end=1):
    return {'number': number, 'application': application,
            'announcement': announcement, 'start_s': start, 'end_s': end}


def test_merge_joins_neighbours_announcing_the_same_view():
    states = [state(1, announcement=(1, 3), end=3),
              state(2, announcement=(2, 3), start=3, end=6),
              state(3, announcement=(2, 3), start=6, end=9),
              state(4, announcement=(1, 3), start=9, end=12)]
    merged = r.merge_announced(states)
    assert [(s['number'], s['start_s'], s['end_s']) for s in merged] == \
        [(1, 0, 3), (2, 3, 9), (4, 9, 12)]
    assert merged[1]['merged'] == 2
    assert states[1]['end_s'] == 6, 'the input was modified'


def test_merge_never_joins_on_silence_or_across_applications():
    states = [state(1, 'word', None), state(2, 'word', None),
              state(3, 'powerpoint', (1, 2)), state(4, 'word', (1, 2))]
    assert len(r.merge_announced(states)) == 4


@pytest.mark.parametrize('title,status,expected', [
    ('BRD_5000.docx - Word', '', 'word'),
    ('Deck.pptx - PowerPoint', '', 'powerpoint'),
    ('Book1 - Excel', '', 'excel'),
    ('main.py - project - Visual Studio Code', '', 'editor'),
    ('Pull requests - Work - Microsoft Edge', '', 'browser'),
    ('Chat | Microsoft Teams', '', 'teams'),
    ('', 'Slide 3 of 9', 'powerpoint'),
    ('', 'Page 2 of 4  1,234 words', 'word'),
    ('', '52,117 characters', 'word'),
    ('settings.txt - Notepad', 'Ln 3, Col 1', 'other'),
    ('A Word of warning.txt - Notepad', '', 'other'),
    # What OCR made of real window strips, with the names changed.
    ('File Home insert Draw Design Transitions Animations SlideShow Record '
     'Review View Help @ Present in Teams | [ier', 'Click to add notes',
     'powerpoint'),
    ('File Home insert Design Layout References Mailings Review View Help',
     'Share this window', 'word'),
    ('Edit Selection View Go Run -*- < 1234 ProjectAssist @2 (Bs', 'udy',
     'editor'),
    ('myoffice X | @ Portal wo X | Whatis x | GH Usag x | + - oa',
     'No packages published', 'browser'),
    ('oSave Off > Penalty_Calculator_1 General Use + Saved to',
     'Sheet_A | Sheet_B\nination and press ENTER or choose Paste', 'excel'),
    ("--mUcC it~ -mUc el '~!", '< 2/2', 'teams'),
    ('', 'yy e a\n1/2 >', 'teams'),
    ('Save () Requirements_doc_42 iC) No Label + Saved to this PC',
     '9 10f5845words English', 'word'),
])
def test_classify(title, status, expected):
    assert r.classify(title, status) == expected


def test_counts_shown():
    assert r.words_shown('Page 1 of 9  4,758 words   7167 WORDS') == \
        {4758, 7167}
    assert r.words_shown('12 words') == set()
    assert r.characters_shown('31,002 characters') == {31002}


@given(st.text())
def test_status_readers_accept_anything(text):
    r.slide_of(text)
    r.words_shown(text)
    r.characters_shown(text)
    assert r.classify(text, text) in {
        'powerpoint', 'word', 'excel', 'editor', 'browser', 'teams', 'other'}
    r.title_name(text)
    r.title_key(text)


@pytest.mark.parametrize('title,name', [
    ('BRD_5000_LPHDLS.docx - Word', 'BRD_5000_LPHDLS.docx'),
    ('Quarterly_Review.pptx - PowerPoint', 'Quarterly_Review.pptx'),
    ('AutoSave  Off\nReport - Microsoft Word', 'Report'),
    ('settings.txt - Notepad', None),
    ('Save () Requirements_doc_42 iC) No Label + Saved to this PC',
     'Requirements_doc_42'),
    ('AutoSave Off  Notes  Saved', None),
    ('', None),
])
def test_title_name(title, name):
    assert r.title_name(title) == name


def test_title_keys_agree_across_common_misreadings():
    assert r.title_key('BRD_5000_LPHDLS - Word') == \
        r.title_key('BRD SOOO LPHDLS - Word')


# --- documents --------------------------------------------------------------

def word_state(number, text, title='Report.docx - Word', application='word'):
    return {'number': number, 'application': application, 'title': title,
            'slide': None, 'text': text}


def test_two_counts_are_two_documents_and_both_at_once_is_neither():
    states = ([word_state(n, 'Page 1  4,758 words') for n in (1, 2, 3)]
              + [word_state(4, '4758 words  7167 words')]
              + [word_state(n, '7,167 words', 'Other.docx - Word')
                 for n in (5, 6, 7)])
    documents, ambiguous, unplaced = r.group_documents(states)
    assert [(d['witness']['shown'], d['states']) for d in documents] == \
        [(4758, [1, 2, 3]), (7167, [5, 6, 7])]
    assert documents[1]['name'] == 'Other.docx'
    assert ambiguous == [4]
    assert unplaced == []


def test_a_misread_digit_is_folded_into_the_count_it_came_from():
    states = [word_state(n, '4758 words') for n in (1, 2, 3, 4)] + \
        [word_state(5, '4788 words')]
    documents, _, _ = r.group_documents(states)
    assert len(documents) == 1
    assert documents[0]['states'] == [1, 2, 3, 4, 5]


def test_a_lost_leading_digit_is_folded_too():
    states = ([word_state(n, '4758 words') for n in (1, 2, 3, 4)]
              + [word_state(n, '758 words') for n in (5, 6, 7)])
    documents, _, _ = r.group_documents(states)
    assert [d['witness']['shown'] for d in documents] == [4758]
    assert documents[0]['states'] == [1, 2, 3, 4, 5, 6, 7]


def test_a_shorter_count_that_is_not_a_suffix_is_another_document():
    states = ([word_state(n, '4758 words') for n in (1, 2, 3)]
              + [word_state(n, '759 words') for n in (4, 5, 6)])
    documents, _, _ = r.group_documents(states)
    assert sorted(d['witness']['shown'] for d in documents) == [759, 4758]


def test_below_the_minimum_a_count_is_noise():
    states = [word_state(1, '900 words'), word_state(2, '900 words')]
    documents, ambiguous, unplaced = r.group_documents(states)
    assert documents == []
    assert unplaced == [1, 2]


def test_states_without_a_count_are_bound_three_ways():
    """By a character count in the plausible band, by a title seen beside
    one count, and by lying between two states that agree."""
    states = [
        word_state(1, '1,000 words', 'Alpha.docx - Word'),
        word_state(2, '1,000 words', 'Alpha.docx - Word'),
        word_state(3, 'nothing legible', 'Beta.docx - Word'),
        word_state(4, '1,000 words', 'Alpha.docx - Word'),
        word_state(5, 'Protected View  6,200 characters', 'x'),
        word_state(6, 'no count', 'Alpha.docx - Word'),
        word_state(7, 'no count', 'Gamma.docx - Word'),
    ]
    documents, ambiguous, unplaced = r.group_documents(states)
    assert documents[0]['states'] == [1, 2, 3, 4, 5, 6]
    assert unplaced == [7]


def test_a_character_count_fitting_two_documents_binds_to_neither():
    states = ([word_state(n, '1000 words') for n in (1, 2, 3)]
              + [word_state(n, '1100 words') for n in (4, 5, 6)]
              + [word_state(7, '6000 characters')])
    documents, _, unplaced = r.group_documents(states)
    assert all(7 not in d['states'] for d in documents)
    assert unplaced == [7]


def test_a_deck_is_witnessed_by_its_announced_total():
    states = [{'number': n, 'application': 'powerpoint',
               'title': 'Deck.pptx - PowerPoint', 'slide': (n, 9),
               'text': ''} for n in (1, 2, 3)]
    documents, _, _ = r.group_documents(states)
    assert documents == [{'kind': 'deck', 'application': 'powerpoint',
                          'states': [1, 2, 3], 'name': 'Deck.pptx',
                          'witness': {'unit': 'slides', 'shown': 9}}]


def test_other_scrolled_applications_are_unwitnessed_stretches():
    states = [word_state(1, 'x', 'a.py - Visual Studio Code', 'editor'),
              word_state(2, 'x', 'chat', 'teams'),
              word_state(3, 'x', 'b.py - Visual Studio Code', 'editor')]
    documents, _, _ = r.group_documents(states)
    assert [(d['kind'], d['states'], d['witness']) for d in documents] == \
        [('stretch', [1, 3], None)]


@settings(max_examples=60, deadline=None)
@given(st.lists(st.tuples(st.sampled_from(
    ['word', 'powerpoint', 'excel', 'editor', 'teams', 'other']),
    st.text(max_size=80), st.text(max_size=40)), max_size=25))
def test_grouping_places_each_state_at_most_once(rows):
    states = [{'number': n, 'application': app, 'title': title,
               'text': text, 'slide': r.slide_of(text)}
              for n, (app, text, title) in enumerate(rows, 1)]
    documents, ambiguous, unplaced = r.group_documents(states)
    placed = [n for d in documents for n in d['states']]
    assert len(placed) == len(set(placed))
    assert not set(placed) & set(ambiguous)
    assert not set(placed) & set(unplaced)


# --- stitching --------------------------------------------------------------

WORDS = ('manifest scanning account balance carrier period invoice schedule '
         'customer volume fuel surcharge credit route region').split()


def a_document(lines, seed=7):
    import random
    rng = random.Random(seed)
    return ['%d. %s' % (n, ' '.join(rng.choice(WORDS) for _ in range(9)))
            for n in range(1, lines + 1)]


def windows(document, offsets, height=12):
    return [(i, 3 * i, '\n'.join(document[o:o + height]))
            for i, o in enumerate(offsets, 1)]


def body(text):
    return [l for l in text.splitlines() if l and not r.MARKER.match(l)]


def test_overlapping_windows_rebuild_the_document_exactly():
    document = a_document(40)
    text, stats = r.stitch(windows(document, [0, 5, 10, 15, 20, 25, 28]))
    assert body(text) == document
    assert stats['jumps'] == 0
    assert '<!-- state 1 at 00:03 -->' in text


def test_a_window_scrolled_back_to_adds_nothing():
    document = a_document(40)
    text, stats = r.stitch(windows(document, [0, 6, 12, 18, 6, 24, 28]))
    assert body(text) == document
    assert stats['revisits'] == 1


def test_a_jump_forward_is_kept_and_marked():
    document = a_document(60)
    text, stats = r.stitch(windows(document, [0, 6, 40, 46]))
    assert body(text) == document[:18] + document[40:58]
    assert stats['jumps'] == 1
    assert 'jump: no overlap' in text


def test_one_misread_letter_does_not_break_the_alignment():
    document = a_document(30)
    shown = windows(document, [0, 6, 12, 18])
    number, start, text = shown[1]
    shown[1] = (number, start, text.replace('manifest', 'rnanifest', 1))
    rebuilt, stats = r.stitch(shown)
    assert stats['jumps'] == 0


def test_furniture_is_not_text():
    assert not r.useful('|||| ---- ====')
    assert not r.useful('a')
    assert r.useful('Summary of charges')


def test_markers_are_not_words():
    text = '<!-- state 1 at 00:00 -->\none two\n<!-- jump: x -->\nthree'
    assert r.document_words(text) == 3


@settings(max_examples=80, deadline=None)
@given(st.lists(st.text(max_size=400), max_size=12))
def test_stitching_arbitrary_text_does_not_raise(texts):
    text, stats = r.stitch((n, n, t) for n, t in enumerate(texts))
    assert stats['used'] <= stats['windows'] == len(texts)
    lines = body(text)
    signatures = [r.signature(l) for l in lines]
    assert len(signatures) == len(set(signatures))


# --- the witness ------------------------------------------------------------

@pytest.mark.parametrize('shown,recovered,result,drift', [
    (1000, 1000, 'agreed', 0.0),
    (1000, 1100, 'agreed', 10.0),
    (1000, 900, 'agreed', -10.0),
    (1000, 1101, 'over', 10.1),
    (1000, 899, 'under', -10.1),
    (7167, 3065, 'under', -57.2),
])
def test_reconcile(shown, recovered, result, drift):
    check = r.reconcile('doc', 'words', shown, recovered, 10)
    assert (check['result'], check['drift_percent']) == (result, drift)
    assert check['tolerance_percent'] == 10


def test_an_unwitnessed_document_is_still_recorded():
    check = r.reconcile('doc', 'words', None, 50)
    assert check['result'] == 'unwitnessed'
    assert check['drift_percent'] is None
    assert check['recovered'] == 50


def test_a_witness_and_a_tolerance_must_make_sense():
    with pytest.raises(ValueError):
        r.reconcile('doc', 'words', 0, 5)
    with pytest.raises(ValueError):
        r.reconcile('doc', 'words', 10, 5, -1)


@given(st.integers(min_value=1, max_value=10 ** 6),
       st.integers(min_value=0, max_value=10 ** 6),
       st.floats(min_value=0, max_value=500, allow_nan=False))
def test_the_verdict_follows_the_drift(shown, recovered, tolerance):
    check = r.reconcile('d', 'words', shown, recovered, tolerance)
    drift = 100.0 * (recovered - shown) / shown
    if abs(drift) <= tolerance:
        assert check['result'] == 'agreed'
    else:
        assert check['result'] == ('over' if drift > 0 else 'under')


# --- redaction --------------------------------------------------------------

def test_redaction_replaces_every_match_and_counts_them():
    patterns = r.compile_patterns([r'tok-\d+', 'secret'])
    text, count = r.redact('a tok-12 and tok-9, secret secret', patterns)
    assert text == 'a [redacted] and [redacted], [redacted] [redacted]'
    assert count == 4


@pytest.mark.parametrize('bad', ['(', '', 'x*'])
def test_a_pattern_that_cannot_work_is_refused(bad):
    with pytest.raises(ValueError):
        r.compile_patterns([bad])


@given(st.text(), st.from_regex(r'[a-z]{2,6}\d', fullmatch=True))
def test_nothing_matching_survives(text, token):
    patterns = r.compile_patterns([re.escape(token)])
    cleaned, count = r.redact(text + token + text, patterns)
    assert token not in cleaned
    assert count >= 1


# --- frames -----------------------------------------------------------------

def test_retention_keeps_chapter_openings_and_long_holds():
    states = [state(1, 'word', start=0, end=3),
              state(2, 'word', start=3, end=20),
              state(3, 'word', start=20, end=22),
              state(4, 'editor', start=22, end=23)]
    assert r.retained(states, 15) == {
        1: ['chapter opening'],
        2: ['held 15 s or longer'],
        4: ['chapter opening']}


def test_retention_at_zero_keeps_everything_and_refuses_negative():
    states = [state(n, 'word', start=n, end=n + 1) for n in range(1, 5)]
    assert sorted(r.retained(states, 0)) == [1, 2, 3, 4]
    with pytest.raises(ValueError):
        r.retained(states, -1)


# --- speakers ---------------------------------------------------------------

TURNS = [(0.0, 10.0, 'SPEAKER_00'), (10.0, 20.0, 'SPEAKER_01'),
         (20.0, 30.0, 'SPEAKER_00')]


def segment(start, end, label=None):
    return {'start': start, 'end': end,
            'speaker': {'label': label, 'name': None, 'bound_by': None}}


def test_a_segment_takes_the_label_that_covers_it():
    labels = r.label_segments(
        [segment(1, 9), segment(11, 19), segment(8, 12), segment(40, 45)],
        TURNS)
    assert labels == ['SPEAKER_00', 'SPEAKER_01', None, None]


def test_overlapping_speech_is_unresolved():
    turns = [(0, 10, 'SPEAKER_00'), (0, 10, 'SPEAKER_01')]
    assert r.label_segments([segment(1, 9)], turns) == [None]


def test_two_agreeing_sightings_name_a_voice():
    names, conflicts = r.bind_names(
        TURNS, [(1.0, 'Ada'), (25.0, 'Ada'), (12.0, 'Grace')])
    assert names == {'SPEAKER_00': {'name': 'Ada', 'bound_by': 'highlight',
                                    'sightings': 2}}
    assert conflicts == {}


def test_a_conflict_names_nobody():
    names, conflicts = r.bind_names(
        TURNS, [(1.0, 'Ada'), (2.0, 'Ada'), (25.0, 'Grace')])
    assert names == {}
    assert conflicts == {'SPEAKER_00': ['Ada', 'Grace']}


def test_a_sighting_nobody_or_two_voices_cover_counts_for_nobody():
    turns = TURNS + [(5.0, 6.0, 'SPEAKER_02')]
    names, _ = r.bind_names(turns, [(5.5, 'Ada'), (5.6, 'Ada'),
                                    (99.0, 'Ada'), (98.0, 'Ada')])
    assert names == {}


def test_repeated_runs():
    texts = ['a', 'We must check.', 'we  must CHECK.', 'We must check.',
             'b', 'b', '', '', '', 'c']
    assert r.repeated_runs(texts) == [(1, 3)]
    assert r.repeated_runs(texts, 2) == [(1, 3), (4, 5)]
    assert r.repeated_runs([]) == []


@settings(max_examples=100, deadline=None)
@given(st.lists(st.sampled_from(['x', 'y', '']), max_size=30),
       st.integers(min_value=1, max_value=5))
def test_repeated_runs_are_maximal_and_disjoint(texts, minimum):
    found = r.repeated_runs(texts, minimum)
    for first, last in found:
        assert last - first + 1 >= minimum
        assert len(set(texts[first:last + 1])) == 1 and texts[first]
        assert first == 0 or texts[first - 1] != texts[first]
        assert last == len(texts) - 1 or texts[last + 1] != texts[last]
    assert all(a[1] < b[0] for a, b in zip(found, found[1:]))


@settings(max_examples=100, deadline=None)
@given(st.lists(st.tuples(st.floats(0, 3, allow_nan=False),
                          st.floats(0.1, 90, allow_nan=False),
                          st.sampled_from([None, 'A', 'B'])), max_size=30),
       st.integers(min_value=1, max_value=120))
def test_speech_units_partition_and_keep_one_voice(parts, limit):
    segments, clock = [], 0.0
    for gap, length, label in parts:
        clock += gap
        segments.append(segment(clock, clock + length, label))
        clock += length
    units = r.speech_units(segments, limit)
    assert [i for u in units for i in u] == list(range(len(segments)))
    for unit in units:
        labels = {segments[i]['speaker']['label'] for i in unit}
        assert len(labels) == 1
        if len(unit) > 1:
            assert segments[unit[-1]]['end'] - segments[unit[0]]['start'] \
                <= limit


# --- the graph --------------------------------------------------------------

PACKAGE = os.path.join(ROOT, 'src', 'extract_for_ai')

# What each of the screencast modules may import from the package.  An edge
# not listed here fails the case below; adding one is a reviewed change to
# this table and to `doc/design/Architecture.md`.
EDGES = {
    'recording': set(),
    'reading': {'common'},
    'media': {'common'},
    'drawing': set(),
    'screencast_extract': {'common', 'media', 'reading', 'recording',
                           '__init__'},
    'pdf_extract': {'common', 'drawing', 'reading', '__init__'},
}


def package_imports(module):
    import ast
    with open(os.path.join(PACKAGE, module + '.py'), encoding='utf-8') as h:
        tree = ast.parse(h.read())
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level == 1:
                if node.module:
                    found.add(node.module.split('.')[0])
                else:
                    found.update('__init__' if a.name == '__version__'
                                 else a.name for a in node.names)
            elif (node.module or '').startswith('extract_for_ai'):
                found.add(node.module.split('.')[1]
                          if '.' in node.module else '__init__')
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith('extract_for_ai'):
                    found.add(alias.name.split('.')[-1])
    return found


@pytest.mark.parametrize('module', sorted(EDGES))
def test_the_screencast_modules_import_only_their_edges(module):
    assert package_imports(module) <= EDGES[module], module


def test_a_state_whose_content_was_not_read_keeps_its_frame():
    """A screen OCR could not read is content the tree does not hold.
    Without its frame there is nothing for a later pass to describe, and
    the loss would be silent: no row names an unkept frame."""
    states = [{"number": 1, "application": "word", "start_s": 0,
               "end_s": 1, "read": True},
              {"number": 2, "application": "word", "start_s": 1,
               "end_s": 2, "read": False},
              {"number": 3, "application": "word", "start_s": 2,
               "end_s": 3, "read": None}]
    kept = r.retained(states, keep_held=100)
    assert kept == {1: ["chapter opening"], 2: ["not read"]}


def test_a_match_across_lines_keeps_the_line_count():
    """The OCR evidence is the same text split into boxed lines.  A
    replacement that swallowed the newlines would leave the lines and the
    text disagreeing about which line is which."""
    patterns = r.compile_patterns([r'key\s+\d+'])
    text, count = r.redact('first\nthe key\n42 here\nlast', patterns)
    assert count == 1
    assert text == 'first\nthe [redacted]\n here\nlast'


@given(st.text(alphabet='ab \n', max_size=30))
def test_redaction_never_changes_the_number_of_lines(text):
    patterns = r.compile_patterns(['a+\\s*b'])
    cleaned, _ = r.redact(text, patterns)
    assert cleaned.count('\n') == text.count('\n')
