"""The measurements under doc/design/measurement/, held to their contract.

A decision in a proposal or a decision record that rests on a measurement
cites a page there, and the page's verdicts come from a script with a
committed transcript.  `test/spike-regen.tsv` is the registry: one row per
regeneration script, or a SKIP row for a measurement that cannot be rerun
from tracked inputs.  This module holds every row to its files, and holds
every runnable directory to a row, so a measurement nobody registered
cannot be cited as if a rerun could defend it.

Under EXTRACT_MEASURE_RERUN=1 each runnable row is rerun, with the
environment its script names, and the verdict lines of the transcript it
regenerates must come back identical: verdicts are findings, the numbers
beside them are context and free to move.  The reruns take minutes on the
designated host and need its programs, so they are behind the flag; a
missing program then fails the case rather than skipping it.
"""

import glob
import os
import re
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEASUREMENTS = os.path.join(ROOT, 'doc', 'design', 'measurement')
REGISTRY = os.path.join(ROOT, 'test', 'spike-regen.tsv')
VERDICT = re.compile(r'^verdict\s')
RERUN = os.environ.get('EXTRACT_MEASURE_RERUN')


def rows():
    found = []
    with open(REGISTRY, encoding='utf-8') as handle:
        for line in handle:
            if not line.strip() or line.startswith('#'):
                continue
            cells = line.rstrip('\n').split('\t')
            assert len(cells) == 4, 'spike-regen.tsv: %r' % line
            found.append(dict(zip(('name', 'needs', 'transcripts',
                                   'command'), cells)))
    return found


ROWS = rows()
RUNNABLE = [r for r in ROWS if r['needs'] != 'SKIP']


def newest_transcript(row):
    matches = sorted(glob.glob(os.path.join(MEASUREMENTS, row['name'],
                                            row['transcripts'])))
    return matches[-1] if matches else None


def verdicts(path):
    with open(path, encoding='utf-8') as handle:
        return [line.rstrip('\n') for line in handle if VERDICT.match(line)]


@pytest.mark.parametrize('row', ROWS, ids=lambda r: r['name'])
def test_every_row_has_its_page(row):
    assert os.path.isfile(os.path.join(MEASUREMENTS, row['name'] + '.md'))


@pytest.mark.parametrize('row', RUNNABLE, ids=lambda r: r['name'])
def test_a_runnable_row_has_its_script_and_transcript(row):
    folder = os.path.join(MEASUREMENTS, row['name'])
    assert os.path.isdir(folder)
    script = os.path.join(folder, row['command'].split()[0])
    assert os.path.isfile(script), script
    with open(script, encoding='utf-8') as handle:
        assert handle.read(2) == '#!'
    transcript = newest_transcript(row)
    assert transcript, 'no transcript matches %s' % row['transcripts']
    with open(transcript, encoding='utf-8') as handle:
        assert handle.readline().startswith('script ')
    assert verdicts(transcript), 'no verdict lines in %s' % transcript
    with open(os.path.join(MEASUREMENTS, row['name'] + '.md'),
              encoding='utf-8') as handle:
        assert row['name'] + '/' in handle.read()


def test_every_measure_script_is_registered():
    on_disk = sorted(name for name in os.listdir(MEASUREMENTS)
                     if os.path.isfile(os.path.join(MEASUREMENTS, name,
                                                    'measure.sh')))
    assert on_disk == sorted(r['name'] for r in RUNNABLE)


@pytest.mark.skipif(not RERUN, reason='set EXTRACT_MEASURE_RERUN=1 to '
                    'rerun every measurement and compare its verdicts')
@pytest.mark.parametrize('row', RUNNABLE, ids=lambda r: r['name'])
def test_a_rerun_reproduces_the_verdicts(row):
    before_path = newest_transcript(row)
    before = verdicts(before_path)
    folder = os.path.join(MEASUREMENTS, row['name'])
    result = subprocess.run(['bash', '-c', row['command']], cwd=folder,
                            capture_output=True, text=True,
                            encoding='utf-8', errors='replace',
                            timeout=3600)
    assert result.returncode == 0, result.stdout + result.stderr
    after = verdicts(newest_transcript(row))
    assert after == before
