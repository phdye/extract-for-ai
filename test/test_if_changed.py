"""A second run over an unchanged folder writes nothing.

Without this, importing five hundred documents a second time is a second
full extraction; the corpus these tools feed pays that on every import.  The
question a tree is asked is four questions, and all four are needed: is this
tree mine, is it from this source, did this version write it, and under
these options.  Each case below is one of those four failing to hold.
"""

import json
import os
import shutil
import sys
import time

import pytest

import entry

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import test_extractors as shared                              # noqa: E402
import test_conformance as model                              # noqa: E402

EVERY = [(name, build) for name, build, why in model.TOOLS if why is None]

pytestmark = pytest.mark.skipif(
    not all(entry.available(name) for name, _, _ in model.TOOLS),
    reason='the extractors are not in this tree')


def stamps(root):
    """Every file under `root`, by modification time and size.  Both,
    because a rewrite inside one clock tick would keep the time and a
    rewrite to the same length would keep the size; together they catch
    what either alone would let past."""
    found = {}
    for base, _, names in os.walk(root):
        for name in names:
            path = os.path.join(base, name)
            found[os.path.relpath(path, root)] = (os.path.getmtime(path),
                                                  os.path.getsize(path))
    return found


def first_run(tool, build, tmpdir, *arguments):
    source, _, environment = build(tmpdir)
    where = os.path.join(str(tmpdir), 'out')
    os.makedirs(where, exist_ok=True)
    code, _, err = shared.run(tool, '--output', where, *(arguments +
                                                         (source,)),
                              env=environment)
    assert code == 0, err
    return source, environment, where


def again(tool, source, environment, where, *arguments):
    code, out, err = shared.run(tool, '--json', '--output', where,
                                *(arguments + (source,)), env=environment)
    return code, out, err


def records(out):
    payload = json.loads(out)
    for key, value in payload.items():
        if key != 'config' and isinstance(value, list):
            return value
    return []


@pytest.mark.parametrize('tool,build', EVERY)
def test_a_second_run_writes_nothing(tool, build, tmpdir):
    source, environment, where = first_run(tool, build, tmpdir)
    before = stamps(where)
    assert before
    # A whole second, so that a rewrite would be visible in the timestamps
    # on a filesystem whose resolution is one.
    time.sleep(1.1)
    code, out, err = again(tool, source, environment, where, '--if-changed')
    assert code == 0, err
    assert stamps(where) == before
    assert [r.get('unchanged') for r in records(out)] == [True], out


@pytest.mark.parametrize('tool,build', EVERY)
def test_force_wins_over_if_changed(tool, build, tmpdir):
    source, environment, where = first_run(tool, build, tmpdir)
    before = stamps(where)
    time.sleep(1.1)
    code, out, err = again(tool, source, environment, where,
                           '--if-changed', '--force')
    assert code == 0, err
    assert stamps(where) != before
    assert [r.get('unchanged') for r in records(out)] == [None], out


@pytest.mark.parametrize('tool,build', EVERY)
def test_a_changed_source_is_extracted_again(tool, build, tmpdir):
    """The digest question.  A tree left alone after its source moved under
    it is the failure that would make --if-changed worse than useless."""
    source, environment, where = first_run(tool, build, tmpdir)
    with open(source, 'ab') as handle:
        handle.write(b'\n')
    code, out, err = again(tool, source, environment, where, '--if-changed')
    # Appending a byte makes some formats unreadable; what matters is that
    # the tool did not call the tree current.
    assert [r.get('unchanged') for r in records(out)] != [True], out


@pytest.mark.parametrize('tool,build', EVERY)
def test_a_tree_from_another_version_is_extracted_again(tool, build, tmpdir):
    """The version question.  Without it every tree looks current across an
    upgrade that changed what a tree holds."""
    source, environment, where = first_run(tool, build, tmpdir)
    tree = os.path.join(where, os.listdir(where)[0])
    path = os.path.join(tree, 'manifest.json')
    with open(path, encoding='utf-8') as handle:
        manifest = json.load(handle)
    manifest['generator']['version'] = '0.0.1-before'
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        json.dump(manifest, handle, indent=2)
    code, out, err = again(tool, source, environment, where, '--if-changed')
    assert code == 0, err
    assert [r.get('unchanged') for r in records(out)] == [None], out


@pytest.mark.parametrize('tool,build', EVERY)
def test_a_tree_with_no_manifest_is_extracted_again(tool, build, tmpdir):
    source, environment, where = first_run(tool, build, tmpdir)
    tree = os.path.join(where, os.listdir(where)[0])
    os.remove(os.path.join(tree, 'manifest.json'))
    code, out, err = again(tool, source, environment, where, '--if-changed')
    assert code == 0, err
    assert [r.get('unchanged') for r in records(out)] == [None], out


# --- the settings question --------------------------------------------------

def test_an_option_that_changes_the_tree_makes_it_stale(tmpdir):
    """`--no-redact` puts person-naming metadata in the manifest that
    `--redact` leaves out, so a tree written under one is not the tree the
    other would write.  Digest and version both still match, which is the
    whole point of recording the settings."""
    source, environment, where = first_run('xlsx-extract', model.an_xlsx,
                                           tmpdir)
    code, out, err = again('xlsx-extract', source, environment, where,
                           '--if-changed', '--no-redact')
    assert code == 0, err
    assert [r.get('unchanged') for r in records(out)] == [None], out


def test_the_settings_a_run_used_are_in_the_manifest(tmpdir):
    """Recorded rather than inferred, so a tree says how it was made."""
    _, _, where = first_run('xlsx-extract', model.an_xlsx, tmpdir,
                            '--no-redact', '--timestamp', '0')
    tree = os.path.join(where, os.listdir(where)[0])
    settled = model.manifest_of(tree)['generator']['settings']
    assert settled['redact'] is False
    assert settled['timestamp'] == '1970-01-01T00:00:00+00:00'
    assert 'output' not in settled and 'json' not in settled


def test_a_default_option_is_not_recorded(tmpdir):
    """Only the differences.  A manifest listing every option at its default
    would grow with the option set and say nothing."""
    _, _, where = first_run('xlsx-extract', model.an_xlsx, tmpdir)
    tree = os.path.join(where, os.listdir(where)[0])
    assert model.manifest_of(tree)['generator']['settings'] == {}


def test_a_path_option_is_recorded_as_a_digest(tmpdir):
    """A path is a fact about the extracting machine: `source.path` is left
    out of every manifest for that reason, and a path smuggled back in under
    another key would be the same lie."""
    _, _, where = first_run('xlsx-extract', model.an_xlsx, tmpdir,
                            '--soffice', '/nowhere/soffice')
    tree = os.path.join(where, os.listdir(where)[0])
    settled = model.manifest_of(tree)['generator']['settings']
    assert settled['soffice'].startswith('sha256:')
    assert 'nowhere' not in json.dumps(settled)
