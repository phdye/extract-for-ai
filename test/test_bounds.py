"""What a hostile, or merely broken, document may cost this host.

D31 through D34.  Four separate failures with one shape: the run has no
bound, so a document decides when it ends.

These reach `extract_for_ai.common` directly.  It is not a tool -- the
never imported, and are not here -- and the alternative for a timeout is to
wait out a real conversion, which is not a test anybody runs twice.
"""

import ast
import io
import os
import stat
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(os.path.dirname(HERE), 'src', 'extract_for_ai')
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'src'))

from extract_for_ai import common                          # noqa: E402


# --- D31: nothing starts a process without a budget -------------------------

def sources():
    for name in sorted(os.listdir(BIN)):
        if name.endswith('.py'):
            yield name, io.open(os.path.join(BIN, name), encoding='utf-8').read()


def test_subprocess_run_is_called_in_one_place_only():
    """A timeout added at six call sites is a timeout missing from the
    seventh.  One runner is the fix; this is what keeps it one."""
    callers = []
    for name, text in sources():
        for node in ast.walk(ast.parse(text)):
            if (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == 'run'
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == 'subprocess'):
                callers.append((name, node.lineno))
    assert len(callers) == 1, callers
    assert callers[0][0] == 'common.py', callers


def test_the_one_subprocess_run_passes_a_timeout():
    text = io.open(os.path.join(BIN, 'common.py'),
                   encoding='utf-8').read()
    for node in ast.walk(ast.parse(text)):
        if (isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == 'run'
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == 'subprocess'):
            assert 'timeout' in [k.arg for k in node.keywords]
            return
    raise AssertionError('no subprocess.run found at all')


def test_a_command_that_overruns_its_budget_raises_rather_than_hangs():
    sleeper = [sys.executable, '-c', 'import time; time.sleep(30)']
    with pytest.raises(common.SourceError) as caught:
        common.run_command(sleeper, 1, 'the sleeper')
    assert 'the sleeper' in str(caught.value)
    assert '1 second' in str(caught.value)
    assert caught.value.code == common.EXIT_CONVERT


def test_a_soft_command_that_overruns_its_budget_returns_none():
    """Path translation has a defined fallback: the untranslated path.  A
    cygpath that hangs must not take the run with it."""
    sleeper = [sys.executable, '-c', 'import time; time.sleep(30)']
    assert common.run_command(sleeper, 1, 'the sleeper', soft=True) is None


# --- D32: the conversion gets a profile of its own --------------------------

def fake_soffice(directory, produce=True, sleep=0):
    """A stand-in for LibreOffice that records how it was called.

    Not a stub of anything this repository owns: it stands in for the
    external program, which is the only way to assert what we pass it
    without a real conversion.
    """
    log = os.path.join(directory, 'argv.txt')
    script = os.path.join(directory, 'fake.py')
    io.open(script, 'w', encoding='utf-8', newline='\n').write(
        'import io, os, sys, time\n'
        'io.open(%r, "w", encoding="utf-8").write("\\n".join(sys.argv[1:]))\n'
        'time.sleep(%d)\n'
        'out = sys.argv[sys.argv.index("--outdir") + 1]\n'
        'if %r:\n'
        '    io.open(os.path.join(out, "made.xlsx"), "w").write("x")\n'
        % (log, sleep, produce))

    if os.name == 'nt' or sys.platform.startswith('win'):
        binary = os.path.join(directory, 'fake.bat')
        io.open(binary, 'w', encoding='utf-8', newline='\r\n').write(
            '@echo off\r\n"%s" "%s" %%*\r\n' % (sys.executable, script))
    else:
        binary = os.path.join(directory, 'fake.sh')
        io.open(binary, 'w', encoding='utf-8', newline='\n').write(
            '#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, script))
        os.chmod(binary, os.stat(binary).st_mode | stat.S_IXUSR)
    return binary, log


class Quiet(object):
    def detail(self, message):
        pass

    def debug(self, message):
        pass


def test_a_conversion_runs_against_a_profile_of_its_own(tmpdir):
    directory = str(tmpdir)
    binary, log = fake_soffice(directory)
    source = os.path.join(directory, 'book.xls')
    io.open(source, 'w').write('not really a workbook')
    common.soffice_convert(source, os.path.join(directory, 'out.xlsx'),
                           'xlsx', binary, Quiet(), 'xlsx-extract')
    argv = io.open(log, encoding='utf-8').read().splitlines()
    profile = [a for a in argv if a.startswith('-env:UserInstallation=')]
    assert profile, argv


def test_the_profile_directory_does_not_survive_the_run(tmpdir):
    directory = str(tmpdir)
    binary, log = fake_soffice(directory)
    source = os.path.join(directory, 'book.xls')
    io.open(source, 'w').write('not really a workbook')
    common.soffice_convert(source, os.path.join(directory, 'out.xlsx'),
                           'xlsx', binary, Quiet(), 'xlsx-extract')
    argv = io.open(log, encoding='utf-8').read().splitlines()
    named = [a for a in argv if a.startswith('-env:UserInstallation=')][0]
    path = named.split('=', 1)[1].replace('file:///', '')
    assert not os.path.exists(path), path


def test_a_conversion_that_overruns_its_budget_is_exit_three(tmpdir):
    directory = str(tmpdir)
    binary, _ = fake_soffice(directory, sleep=30)
    source = os.path.join(directory, 'book.xls')
    io.open(source, 'w').write('not really a workbook')
    with pytest.raises(common.SourceError) as caught:
        common.soffice_convert(source, os.path.join(directory, 'out.xlsx'),
                               'xlsx', binary, Quiet(), 'xlsx-extract',
                               timeout=1)
    assert caught.value.code == common.EXIT_CONVERT
    assert 'book.xls' in str(caught.value)


def test_a_named_converter_that_is_not_there_is_exit_three(tmpdir):
    with pytest.raises(common.SourceError) as caught:
        common.soffice_convert('x.xls', 'out.xlsx', 'xlsx',
                               'soffice-that-is-not-installed', Quiet(),
                               'xlsx-extract')
    assert caught.value.code == common.EXIT_CONVERT


# --- D34: the destination is not followed -----------------------------------

def test_a_destination_that_is_a_symlink_is_refused(tmpdir):
    directory = str(tmpdir)
    real = os.path.join(directory, 'real')
    os.makedirs(real)
    io.open(os.path.join(real, 'keep.txt'), 'w').write('do not delete me')
    link = os.path.join(directory, 'tree')
    try:
        os.symlink(real, link)
    except (OSError, NotImplementedError, AttributeError) as error:
        pytest.skip('this host will not make a symlink: %s' % error)

    with pytest.raises(common.SourceError) as caught:
        common.prepare_destination(link, '.xlsx-extract', 'xlsx-extract',
                                   '1.0.0', True, Quiet(), 'workbook.md')
    assert 'symbolic link' in str(caught.value)
    assert os.path.exists(os.path.join(real, 'keep.txt'))


# --- D33: a document does not decide how much this host spends --------------

class Options(object):
    def __init__(self, **fields):
        self.__dict__.update(fields)


def test_a_ceiling_absent_from_the_command_line_is_its_default():
    assert common.ceiling(Options(), 'max_cells', 5000000) == 5000000
    assert common.ceiling(Options(max_cells=None), 'max_cells', 7) == 7
    assert common.ceiling(Options(max_cells=''), 'max_cells', 7) == 7


def test_a_ceiling_named_on_the_command_line_wins():
    assert common.ceiling(Options(max_cells='40'), 'max_cells', 7) == 40


def test_zero_lifts_a_ceiling():
    """--rows is the precedent and 0 means all there."""
    assert common.ceiling(Options(max_cells='0'), 'max_cells', 7) == 0


def test_a_ceiling_that_is_not_a_number_is_a_usage_error():
    with pytest.raises(common.SourceError) as caught:
        common.ceiling(Options(max_cells='lots'), 'max_cells', 7)
    assert caught.value.code == common.EXIT_USAGE
    assert '--max-cells' in str(caught.value)


def test_a_negative_ceiling_is_a_usage_error():
    with pytest.raises(common.SourceError) as caught:
        common.ceiling(Options(max_cells='-1'), 'max_cells', 7)
    assert caught.value.code == common.EXIT_USAGE
