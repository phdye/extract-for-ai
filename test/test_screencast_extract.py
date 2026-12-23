"""screencast-extract, against the bar.

Driven through its wrapper, like every other tool here.  The recordings are
synthesized and committed under `test/fixture/screencast/`, with what each
holds in `expected.json`; `make.py` beside them is how they were made.

This module needs what the tool needs: ffmpeg, ffprobe, Tesseract,
whisper-cli and the sherpa-onnx diarizer on PATH, and weights under the
directory SCREENCAST_EXTRACT_MODEL_PATH names.  None of that is optional.
A host without it fails here rather than skipping, because a module that
quietly stops collecting takes its cases out of the count while the run
still reports success.  SCREENCAST_EXTRACT_TEST_MODEL picks the speech
model the cases use, `tiny.en` unless set; the tool's own default is a
model two orders of magnitude slower.

The bar:

  Interface.  --help and --version exit 0; an extension the tool does not
  read is a usage error; a file ffprobe cannot read exits 4; each missing
  converter or weights file exits 3 and names what was looked for.

  Tree.  The marker names the tool and a body that exists; every segment,
  screen and document file is where the manifest says.  A second run
  reseeds; a directory the tool did not write is refused.

  The gate.  A rebuilt document is checked against the count its window
  showed, and the check is recorded whether it passes or fails.  Over the
  tolerance is an unintended gap, under it a declared one naming both
  numbers.  A window scrolled back to is not taken twice.

  States.  A slide shown twice with the pointer moved is one screen, on the
  strength of its status bar.

  Frames.  A kept frame that was read carries no interpretation row; one
  kept only for its place carries exactly one.

  Reading.  Every screen's lines are under `ocr/` with their confidences,
  and its manifest entry says which Tesseract, which models and which
  language read it.  A screen whose ink is mostly not inside words is not
  read: it keeps its frame, carries one interpretation row, and a label
  pass recovers the labels a page reader skips.  A screen below the
  confidence floor is a recognition row.  A language Tesseract has no
  model for is exit 3.  The operator's vocabulary reaches Tesseract as its
  user words, recorded per screen as a count and a digest, never the
  terms.

  Description.  Every kept frame has a context bundle under `context/`
  that its record names by digest, and every record not yet written is in
  `descriptions_owed`, least read first.

  Speakers.  Every segment of a two-voice recording carries a label, the two
  voices get different labels, and each unnamed label is a gap.

  Redaction.  With a pattern, no file in the tree holds the match and each
  occurrence is a row; without one, the match is in the tree, which is what
  proves the first half measured something.
"""

import hashlib
import json
import os
import shutil

import pytest

import entry

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, 'fixture', 'screencast')
TOOL = 'screencast-extract'
MODEL_PATH = 'SCREENCAST_EXTRACT_MODEL_PATH'

with open(os.path.join(FIXTURES, 'expected.json'), encoding='utf-8') as _h:
    EXPECTED = json.load(_h)

if not os.environ.get(MODEL_PATH):
    raise RuntimeError(
        '%s is not set.  These cases run the speech recognizer and the '
        'diarizer, which read weights from that directory: ggml-<model>.bin, '
        'diarization/segmentation.onnx and diarization/embedding.onnx.  Set '
        'it to that directory; see doc/design/tool/screencast.md.'
        % MODEL_PATH)

pytestmark = pytest.mark.skipif(not entry.available(TOOL),
                                reason='the extractor is not in this tree')


def environment():
    return {'SCREENCAST_EXTRACT_MODEL':
            os.environ.get('SCREENCAST_EXTRACT_TEST_MODEL', 'tiny.en')}


def a_recording(tmpdir, name):
    """A copy of one fixture, in a directory of its own, and the
    environment that runs the tool on it."""
    path = os.path.join(str(tmpdir), name + '.mp4')
    shutil.copyfile(os.path.join(FIXTURES, name + '.mp4'), path)
    return path, environment()


def extract(tmpdir, name, *arguments, **keywords):
    """(code, stdout, stderr, tree) for one fixture."""
    path, env = a_recording(tmpdir, name)
    env.update(keywords.pop('env', None) or {})
    assert not keywords, sorted(keywords)
    code, out, err = entry.invoke(TOOL, list(arguments) + [path], env)
    return code, out, err, os.path.join(str(tmpdir), name)


def manifest_of(tree):
    with open(os.path.join(tree, 'manifest.json'), encoding='utf-8') as h:
        return json.load(h)


def rows(manifest, access):
    return [r for r in manifest['gaps'] if r['access'] == access]


def every_file(tree):
    for base, _, names in os.walk(tree):
        for name in names:
            yield os.path.join(base, name)


# --- the interface ----------------------------------------------------------

def test_help_exits_zero():
    code, out, _ = entry.invoke(TOOL, ['--help'])
    assert code == 0
    assert 'Usage:' in out


def test_version_exits_zero():
    code, out, _ = entry.invoke(TOOL, ['--version'])
    assert code == 0
    assert out.strip().startswith(TOOL + ' ')


def test_an_extension_it_does_not_read_is_a_usage_error(tmpdir):
    path = os.path.join(str(tmpdir), 'notes.txt')
    with open(path, 'w') as handle:
        handle.write('not a recording')
    assert entry.invoke(TOOL, [path], environment())[0] == 2


def test_a_file_ffprobe_cannot_read_exits_4(tmpdir):
    path = os.path.join(str(tmpdir), 'broken.mp4')
    with open(path, 'wb') as handle:
        handle.write(b'\x00\x00\x00\x18ftypmp42 but nothing after it')
    code, _, err = entry.invoke(TOOL, [path], environment())
    assert code == 4, err


@pytest.mark.parametrize('option,named', [
    ('--ffmpeg', 'ffmpeg'),
    ('--tesseract', 'Tesseract'),
    ('--whisper', 'whisper-cli'),
    ('--diarizer', 'diarizer'),
])
def test_each_missing_converter_exits_3_and_names_itself(
        option, named, tmpdir):
    missing = os.path.join(str(tmpdir), 'nowhere', 'absent-program')
    code, _, err, tree = extract(tmpdir, 'voices', option, missing)
    assert code == 3, err
    assert named in err and 'absent-program' in err, err
    assert not os.path.exists(tree)


@pytest.mark.parametrize('model,named', [
    ('no-such-model', 'ggml-no-such-model.bin'),
])
def test_missing_weights_exit_3_and_name_the_path(model, named, tmpdir):
    code, _, err, _ = extract(tmpdir, 'voices', '--model', model)
    assert code == 3, err
    assert named in err and 'never downloads' in err, err


def test_missing_diarizer_weights_exit_3_and_name_the_path(tmpdir):
    """The recognizer's file is there, so the diarizer's is the one
    reported.  Presence is all that is checked before work starts."""
    weights = tmpdir.mkdir('weights')
    weights.join('ggml-tiny.en.bin').write('')
    code, _, err, _ = extract(tmpdir, 'voices', '--model-path', str(weights))
    assert code == 3, err
    assert 'diarizer' in err and 'segmentation.onnx' in err, err


@pytest.mark.parametrize('value', ['0', '1.5', 'loud'])
def test_a_threshold_outside_its_range_is_a_usage_error(value, tmpdir):
    code, _, err, _ = extract(tmpdir, 'voices', '--cluster-threshold', value)
    assert code == 2, err


def test_a_bad_pattern_is_a_usage_error(tmpdir):
    code, _, err, _ = extract(tmpdir, 'redact', '--redact-pattern', '(')
    assert code == 2, err


def test_a_dry_run_writes_nothing(tmpdir):
    code, _, err, tree = extract(tmpdir, 'agreed', '--dry-run')
    assert code == 0, err
    assert not os.path.exists(tree)


# --- the tree ---------------------------------------------------------------

@pytest.fixture(scope='module')
def agreed(tmpdir_factory):
    """One run over the clean fixture, shared by the cases that only read
    what it wrote."""
    tmpdir = tmpdir_factory.mktemp('agreed')
    code, out, err, tree = extract(tmpdir, 'agreed', '--strict', '--json')
    return code, out, err, tree


def test_a_clean_recording_exits_0_even_under_strict(agreed):
    """Criterion 5, first half: every kept frame was read, the document
    agreed with its count, and nothing else is missing."""
    code, _, err, tree = agreed
    assert code == 0, err
    assert manifest_of(tree)['gaps'] == []


def test_the_marker_names_the_tool_and_a_body_that_exists(agreed):
    tree = agreed[3]
    with open(os.path.join(tree, '.screencast-extract'),
              encoding='utf-8') as handle:
        marker = handle.read()
    assert TOOL in marker
    body = [l for l in marker.splitlines() if l.startswith('body: ')][0]
    assert body == 'body: recording.md'
    assert os.path.isfile(os.path.join(tree, 'recording.md'))


def test_every_unit_is_where_the_manifest_says(agreed):
    tree = agreed[3]
    manifest = manifest_of(tree)
    named = [u['markdown'] for kind in ('segments', 'screens', 'documents')
             for u in manifest[kind]]
    assert manifest['screens'] and manifest['documents']
    for path in named:
        assert os.path.isfile(os.path.join(tree, path)), path
    on_disk = sorted(os.path.relpath(p, tree).replace(os.sep, '/')
                     for p in every_file(tree)
                     if p.endswith('.md')
                     and os.path.dirname(p) != tree)
    assert on_disk == sorted(named)


def test_every_text_file_ends_its_lines_with_lf(agreed):
    """The family writes LF everywhere.  The first rebuild of a real
    recording wrote its two CSV indexes with CRLF, csv's own default,
    which a repository normalizing line endings then rewrote on commit."""
    tree = agreed[3]
    for path in every_file(tree):
        if path.endswith(('.md', '.json', '.csv')) or \
                os.path.basename(path).startswith('.'):
            with open(path, 'rb') as handle:
                assert b'\r' not in handle.read(), path


def test_the_json_report_uses_the_tools_plural(agreed):
    """Beside the configuration files the run read, of which the suite's
    isolation leaves none."""
    report = json.loads(agreed[1])
    assert list(report) == ['recordings', 'config']
    assert report['config'] == []
    assert report['recordings'][0]['documents'] == 1


def test_the_states_are_the_scroll_positions(agreed):
    manifest = manifest_of(agreed[3])
    assert len(manifest['screens']) == EXPECTED['agreed']['states']
    assert {s['application'] for s in manifest['screens']} == {'word'}


def test_a_second_run_reseeds_and_a_foreign_directory_is_refused(tmpdir):
    code, _, err, tree = extract(tmpdir, 'redact')
    assert code == 0, err
    stray = os.path.join(tree, 'stray.md')
    with open(stray, 'w') as handle:
        handle.write('left by hand')
    code, _, err, _ = extract(tmpdir, 'redact')
    assert code == 0, err
    assert not os.path.exists(stray)

    os.remove(os.path.join(tree, '.screencast-extract'))
    code, _, err, _ = extract(tmpdir, 'redact')
    assert code == 1 and 'force' in err, err
    code, _, err, _ = extract(tmpdir, 'redact', '--force')
    assert code == 0, err


# --- the gate ---------------------------------------------------------------

def reconciliation(tree):
    checks = manifest_of(tree)['recording']['reconciliations']
    assert len(checks) == 1, checks
    return checks[0]


def test_a_document_that_matches_its_count_is_recorded_as_agreed(agreed):
    """Criterion 4.  The record is there when the check passes, which is
    what lets a reader tell a passed check from one never made."""
    check = reconciliation(agreed[3])
    assert check['result'] == 'agreed', check
    assert check['unit'] == 'words'
    assert check['shown'] == EXPECTED['agreed']['words']
    assert check['tolerance_percent'] == 10
    assert abs(check['recovered'] - check['shown']) <= 0.1 * check['shown']


def test_a_count_the_window_overstates_is_a_declared_gap(tmpdir):
    code, _, err, tree = extract(tmpdir, 'under')
    assert code == 0, err
    check = reconciliation(tree)
    assert check['result'] == 'under', check
    found = rows(manifest_of(tree), 'reconciliation')
    assert len(found) == 1, found
    row = found[0]
    assert row['kind'] == 'declared'
    assert str(check['recovered']) in row['scope']
    assert str(EXPECTED['under']['shown']) in row['scope']


def test_a_rebuild_longer_than_its_count_is_an_unintended_gap(tmpdir):
    code, _, err, tree = extract(tmpdir, 'over', '--strict')
    assert code == 5, err
    manifest = manifest_of(tree)
    check = reconciliation(tree)
    assert check['result'] == 'over', check
    found = rows(manifest, 'reconciliation')
    assert [r['kind'] for r in found] == ['unintended'], found
    assert str(EXPECTED['over']['shown']) in found[0]['detail']


def test_a_window_scrolled_back_to_is_not_taken_twice(tmpdir):
    """The fixture shows one window again after moving past it.  Taken
    whole, the rebuild grows by that window and still reads as a
    document."""
    code, _, err, tree = extract(tmpdir, 'over')
    assert code == 0, err
    document = manifest_of(tree)['documents'][0]
    assert document['windows']['revisits'] == 1, document['windows']
    with open(os.path.join(tree, document['markdown']),
              encoding='utf-8') as handle:
        text = handle.read()
    first_lines = [l for l in text.splitlines() if l.startswith('13. ')]
    assert len(first_lines) == 1, first_lines


def test_the_gate_can_be_widened(tmpdir):
    code, _, err, tree = extract(tmpdir, 'over', '--tolerance', '60')
    assert code == 0, err
    assert reconciliation(tree)['result'] == 'agreed'
    assert rows(manifest_of(tree), 'reconciliation') == []


# --- states -----------------------------------------------------------------

def test_a_slide_shown_twice_is_one_screen_and_the_deck_is_checked(tmpdir):
    """The pointer and its tooltip move a hash past its threshold; the
    status bar says the slide did not change.  The deck's witness is the
    total its status bar announces."""
    code, _, err, tree = extract(tmpdir, 'deck')
    assert code == 0, err
    manifest = manifest_of(tree)
    screens = manifest['screens']
    assert len(screens) == EXPECTED['deck']['screens'], screens
    assert [s['key']['value'] for s in screens] == [[1, 4], [2, 4], [3, 4]]
    assert screens[1]['end_s'] - screens[1]['start_s'] == 6
    check = reconciliation(tree)
    assert (check['unit'], check['shown'], check['recovered'],
            check['result']) == ('slides', 4, 3, 'under')
    assert rows(manifest, 'reconciliation')[0]['scope'] == \
        '3 of 4 slides shown'


# --- frames -----------------------------------------------------------------

def test_a_frame_nothing_read_is_the_one_interpretation_row(tmpdir):
    """Criterion 5, second half.  The picture is held long enough to be
    kept, and no text comes off it."""
    keep = str(EXPECTED['retention']['keep_held'])
    code, _, err, tree = extract(tmpdir, 'retention', '--strict',
                                 '--keep-held', keep)
    assert code == 5, err
    manifest = manifest_of(tree)
    found = rows(manifest, 'interpretation')
    assert len(found) == EXPECTED['retention']['interpretation_rows'], found
    images = [a for a in manifest['assets'] if a['kind'] == 'image']
    assert len(images) == 2
    assert sorted(a['read'] for a in images) == [False, True]
    unread = [a for a in images if not a['read']][0]
    assert found[0]['object'] == unread['asset']
    record = manifest['descriptions'][unread['sha256']]
    assert record['state'] == 'never_attempted'
    assert record['text'] is None


def test_every_kept_frame_is_a_png_with_a_description_record(agreed):
    manifest = manifest_of(agreed[3])
    images = [a for a in manifest['assets'] if a['kind'] == 'image']
    assert images
    for image in images:
        path = os.path.join(agreed[3], 'asset', image['asset'])
        with open(path, 'rb') as handle:
            assert handle.read(8) == b'\x89PNG\r\n\x1a\n'
        assert image['sha256'] in manifest['descriptions']


# --- reading ----------------------------------------------------------------

@pytest.fixture(scope='module')
def diagram(tmpdir_factory):
    return extract(tmpdir_factory.mktemp('diagram'), 'diagram')


def test_a_diagram_is_not_read_and_keeps_its_frame(diagram):
    code, _, err, tree = diagram
    assert code == 0, err
    manifest = manifest_of(tree)
    screens = manifest['screens']
    assert len(screens) == 1, screens
    screen = screens[0]
    assert screen['read'] is False, screen['ocr']
    assert screen['ocr']['coverage'] < 0.5
    assert screen['frame'] and 'not read' in screen['frame']['kept_because']
    found = rows(manifest, 'interpretation')
    assert len(found) == EXPECTED['diagram']['interpretation_rows'], found
    assert found[0]['object'] == screen['frame']['asset']
    assert 'ink' in found[0]['detail']
    assert manifest['recording']['screens_not_read'] == 1


def test_a_diagrams_labels_are_recovered_by_the_label_pass(diagram):
    tree = diagram[3]
    screen = manifest_of(tree)['screens'][0]
    assert EXPECTED['diagram']['heading'] in screen['text']
    for label in EXPECTED['diagram']['labels']:
        assert label in screen['labels'], screen['labels']
        assert label not in screen['text']
    with open(os.path.join(tree, screen['markdown']),
              encoding='utf-8') as handle:
        page = handle.read()
    for label in EXPECTED['diagram']['labels']:
        assert '`%s`' % label in page


def test_every_screen_has_its_evidence_and_says_what_read_it(agreed):
    tree = agreed[3]
    manifest = manifest_of(tree)
    block = manifest['recording']['ocr']
    assert block['engine'].startswith('tesseract ')
    assert block['language'] == 'eng'
    assert list(block['models']) == ['eng']
    assert len(block['models']['eng']) == 64
    for screen in manifest['screens']:
        ocr = screen['ocr']
        assert ocr['engine'] == block['engine']
        assert ocr['models'] == block['models']
        assert ocr['scale'] == 2
        assert ocr['evidence'] == 'ocr/screen-%03d.json' % screen['number']
        with open(os.path.join(tree, ocr['evidence']),
                  encoding='utf-8') as handle:
            evidence = json.load(handle)
        assert len(evidence['lines']) == ocr['lines']
        for line in evidence['lines']:
            assert 0 <= line['confidence'] <= 100
            left, top, right, bottom = line['box']
            assert left < right and top < bottom
        if screen['text']:
            assert ocr['confidence'] is not None
            assert screen['read'] is True, ocr


def test_a_screen_below_the_floor_is_a_recognition_row(tmpdir, agreed):
    code, _, err, tree = extract(tmpdir, 'agreed', '--ocr-floor', '100')
    assert code == 0, err
    manifest = manifest_of(tree)
    found = rows(manifest, 'recognition')
    read = [s for s in manifest['screens'] if s['ocr']['confidence']]
    assert len(found) == len(read) > 0
    assert all(r['kind'] == 'declared' for r in found)
    assert manifest['recording']['ocr']['floor'] == 100
    assert rows(manifest_of(agreed[3]), 'recognition') == []


@pytest.mark.parametrize('value', ['101', 'high', '-1'])
def test_a_floor_that_is_not_a_confidence_is_a_usage_error(tmpdir, value):
    code, _, err, _ = extract(tmpdir, 'agreed', '--ocr-floor', value)
    assert code == 2, err


def test_a_language_with_no_model_exits_3_and_names_it(tmpdir):
    code, _, err, _ = extract(tmpdir, 'agreed', '--ocr-language', 'qqq')
    assert code == 3, err
    assert 'qqq' in err


def test_a_model_directory_without_the_language_exits_3(tmpdir):
    empty = tmpdir.mkdir('models')
    code, _, err, _ = extract(tmpdir, 'agreed', '--tessdata', str(empty))
    assert code == 3, err
    assert 'eng' in err and '--tessdata' in err


def test_a_model_directory_that_is_not_one_is_a_usage_error(tmpdir):
    code, _, err, _ = extract(tmpdir, 'agreed', '--tessdata',
                              os.path.join(str(tmpdir), 'nowhere'))
    assert code == 2, err


def test_the_vocabulary_reaches_the_reader_and_is_recorded(tmpdir, agreed):
    """The operator's terms go to Tesseract as its user words, and every
    screen's ocr block says so by the same count and digest the speech
    record carries -- never the terms.  Without --vocabulary the block has
    no such key."""
    raw = '# terms the recognizers should know\nreconcile\nZebrawood ledger\n'
    path = os.path.join(str(tmpdir), 'terms.txt')
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(raw)
    code, _, err, tree = extract(tmpdir, 'agreed', '--vocabulary', path)
    assert code == 0, err
    manifest = manifest_of(tree)
    digest = hashlib.sha256(raw.encode('utf-8')).hexdigest()
    assert manifest['screens']
    for screen in manifest['screens']:
        assert screen['ocr']['vocabulary'] == {'terms': 2, 'sha256': digest}
        with open(os.path.join(tree, screen['ocr']['evidence']),
                  encoding='utf-8') as handle:
            assert json.load(handle)['provenance']['vocabulary'] == \
                {'terms': 2, 'sha256': digest}
    for name in every_file(tree):
        with open(name, 'rb') as handle:
            assert b'Zebrawood' not in handle.read(), name
    for screen in manifest_of(agreed[3])['screens']:
        assert 'vocabulary' not in screen['ocr']


# --- description ------------------------------------------------------------

def test_every_kept_frame_has_a_context_bundle_its_record_names(diagram):
    tree = diagram[3]
    manifest = manifest_of(tree)
    images = [a for a in manifest['assets'] if a['kind'] == 'image']
    assert images
    for image in images:
        record = manifest['descriptions'][image['sha256']]
        pointer = record['context']
        assert pointer['path'] == 'context/%s.json' % \
            os.path.splitext(image['asset'])[0]
        with open(os.path.join(tree, pointer['path']), 'rb') as handle:
            raw = handle.read()
        assert hashlib.sha256(raw).hexdigest() == pointer['sha256']
        bundle = json.loads(raw.decode('utf-8'))
        assert bundle['asset'] == image['asset']
        assert bundle['sha256'] == image['sha256']
        assert bundle['coverage'] == image['coverage']
        assert bundle['unit'] == {'kind': 'screen', 'number': image['screen']}
        for field in ('kind', 'transcribed_text', 'entities',
                      'relationships', 'data', 'summary', 'model'):
            assert field in record and record[field] is None
    labels = [w['text'] for w in bundle['labels']]
    for label in EXPECTED['diagram']['labels']:
        assert label in labels


def test_what_is_owed_lists_every_unwritten_record(diagram, agreed):
    for tree in (diagram[3], agreed[3]):
        manifest = manifest_of(tree)
        owed = manifest['descriptions_owed']
        assert sorted(owed) == sorted(manifest['descriptions'])
        by_digest = {a['sha256']: a for a in manifest['assets']
                     if a['kind'] == 'image'}
        shares = [by_digest[d]['coverage'] for d in owed]
        known = [s for s in shares if s is not None]
        assert known == sorted(known)


# --- speakers ---------------------------------------------------------------

@pytest.fixture(scope='module')
def voices(tmpdir_factory):
    tmpdir = tmpdir_factory.mktemp('voices')
    return extract(tmpdir, 'voices', '--cluster-threshold',
                   str(EXPECTED['voices']['cluster_threshold']))


def test_two_voices_get_two_labels_that_alternate(voices):
    """Criterion 7.  The fixture's speakers take turns, so the units'
    labels alternate, and each voice keeps its label for the whole
    recording."""
    code, _, err, tree = voices
    assert code == 0, err
    segments = manifest_of(tree)['segments']
    assert len(segments) >= EXPECTED['voices']['turns'], segments
    labels = [s['speaker']['label'] for s in segments]
    assert all(labels), labels
    assert len(set(labels)) == EXPECTED['voices']['speakers'], labels
    assert all(a != b for a, b in zip(labels, labels[1:])), labels


def test_an_unbound_voice_has_no_name_and_a_gap_row(voices):
    manifest = manifest_of(voices[3])
    assert all(s['speaker']['name'] is None for s in manifest['segments'])
    labels = {s['speaker']['label'] for s in manifest['segments']}
    found = rows(manifest, 'attribution')
    assert sorted(r['object'] for r in found) == sorted(labels)
    assert all(r['kind'] == 'declared' for r in found)
    speakers = manifest['recording']['speakers']
    assert speakers['segments_bound'] == 0
    assert speakers['segments_unresolved'] == 0


def test_speech_is_in_the_body_and_the_transcript(voices):
    tree = voices[3]
    with open(os.path.join(tree, 'recording.md'), encoding='utf-8') as h:
        body = h.read().lower()
    assert 'fuel surcharge' in body
    with open(os.path.join(tree, 'asset', 'transcript.csv'),
              encoding='utf-8') as h:
        assert 'fuel surcharge' in h.read().lower()


def test_silence_is_not_transcribed(agreed):
    speech = manifest_of(agreed[3])['recording']['speech']
    assert speech['silent'] is True
    assert manifest_of(agreed[3])['segments'] == []


# --- redaction --------------------------------------------------------------

def holding(tree, token):
    found = []
    for path in every_file(tree):
        with open(path, 'rb') as handle:
            if token.encode('utf-8') in handle.read():
                found.append(os.path.relpath(path, tree))
    return found


def test_a_redacted_token_is_nowhere_in_the_tree(tmpdir):
    """Criterion 8, and its control: the same run without the pattern
    leaves the token in the tree, so the absence is not an OCR miss."""
    facts = EXPECTED['redact']
    code, _, err, tree = extract(tmpdir.mkdir('plain'), 'redact')
    assert code == 0, err
    assert holding(tree, facts['token'])

    code, _, err, tree = extract(tmpdir.mkdir('redacted'), 'redact',
                                 '--redact-pattern', facts['pattern'])
    assert code == 0, err
    assert holding(tree, facts['token']) == []
    manifest = manifest_of(tree)
    assert len(rows(manifest, 'redaction')) == facts['occurrences']
    assert manifest['recording']['redaction'] == {
        'patterns': 1, 'hits': facts['occurrences']}


def test_patterns_also_come_from_the_environment(tmpdir):
    facts = EXPECTED['redact']
    code, _, err, tree = extract(
        tmpdir, 'redact',
        env={'SCREENCAST_EXTRACT_REDACT_PATTERN':
             'never-matches-anything\n' + facts['pattern']})
    assert code == 0, err
    assert holding(tree, facts['token']) == []
    assert manifest_of(tree)['recording']['redaction']['patterns'] == 2


def test_redact_drops_the_capture_note_and_keeps_it_on_request(tmpdir):
    code, _, err, tree = extract(tmpdir.mkdir('on'), 'agreed')
    assert code == 0, err
    assert 'capture_note' not in manifest_of(tree)['recording']
    code, _, err, tree = extract(tmpdir.mkdir('off'), 'agreed',
                                 '--no-redact')
    assert code == 0, err
    assert 'capture_note' in manifest_of(tree)['recording']


def test_typographic_text_survives_the_reading(tmpdir):
    """Tesseract writes UTF-8.  Decoded in a Windows console's code page,
    one curly quote made the reader thread raise, the frame's text arrived
    as nothing, and the run carried on.  Found on 2026-09-15 by the first
    run over a real recording."""
    code, _, err, tree = extract(tmpdir, 'redact')
    assert code == 0, err
    assert 'UnicodeDecodeError' not in err, err
    text = manifest_of(tree)['screens'][0]['text']
    assert 'Rotate it' in text, text
    assert '“' in text or '”' in text, text
