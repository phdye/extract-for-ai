"""Configuration files, against the proposal that introduced them.

One implementation serves seven tools, so the layering is held to its bar
through one of them, `pdf-extract`, driven through its wrapper like every
other case here.  What every tool must show for itself -- that it reads a
file under its own name, and that its help describes the files -- is
asserted for all seven.

The walk that finds project files is exercised against `common` directly.
Its stop modes are properties of a directory tree and of the invoking user,
and a case that reached them through a tool would be measuring the tool's
interpreter first: a Windows one has no user ids to compare.

The bar:

  Layers.  System, user and project files merge, least specific first, and
  a later file overrides only the keys it sets.

  Precedence.  Command line, environment, file, default, for every option
  including the volume levels.

  Replacement.  `--config` and `<NAME>_EXTRACT_CONFIG` are the whole
  configuration, and are named on stderr whenever they take effect.

  Refusal.  A file that does not parse, an unknown key and a mistyped value
  are exit 2 naming the file.  `config_stop` in a file is ignored, aloud.

  Reporting.  `-v` names each file read, and the `--json` report lists them.

Every case isolates itself from the machine it runs on: `HOME`,
`XDG_CONFIG_HOME` and `XDG_CONFIG_DIRS` point into the case's own directory.
"""

import json
import os
import re
import stat
import sys

import pytest

import entry

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

# The shared module, imported for the walk alone.
from extract_for_ai import common

TOOL = 'pdf-extract'
PREFIX = 'PDF_EXTRACT_'

NAMES = ('pdf-extract', 'msg-extract', 'accdb-extract', 'pptx-extract',
         'docx-extract', 'xlsx-extract', 'screencast-extract')

pytestmark = pytest.mark.skipif(
    not all(entry.available(name) for name in NAMES),
    reason='the extractors are not in this tree')


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(text)
    return path


class Machine(object):
    """A home, two XDG trees and a project two levels deep, all empty.

    `CONFIG_STOP` is `depth:1`, so the walk reads the project directory and
    its parent and nothing above them.  The case's directory sits under
    whatever the host's temporary directory is, and a stray file there must
    not decide an outcome.
    """

    def __init__(self, base):
        self.base = str(base)
        self.home = os.path.join(self.base, 'home-dir')
        self.xdg_home = os.path.join(self.base, 'xdghome-dir')
        self.xdg_dirs = os.path.join(self.base, 'sys-dir')
        self.outer = os.path.join(self.base, 'outer')
        self.inner = os.path.join(self.outer, 'inner')
        for directory in (self.home, self.xdg_home, self.xdg_dirs,
                          self.inner):
            os.makedirs(directory, exist_ok=True)
        self.env = {'HOME': self.home,
                    'XDG_CONFIG_HOME': self.xdg_home,
                    'XDG_CONFIG_DIRS': self.xdg_dirs,
                    PREFIX + 'CONFIG_STOP': 'depth:1'}

    def system(self, text):
        return write(os.path.join(self.xdg_dirs, TOOL, 'config.toml'), text)

    def dotfile(self, text):
        return write(os.path.join(self.home, '.' + TOOL + '.toml'), text)

    def user(self, text, name='config.toml'):
        return write(os.path.join(self.xdg_home, TOOL, name), text)

    def parent(self, text):
        return write(os.path.join(self.outer, '.' + TOOL + '.toml'), text)

    def project(self, text):
        return write(os.path.join(self.inner, '.' + TOOL + '.toml'), text)

    def run(self, *arguments, **keywords):
        environment = dict(self.env)
        environment.update(keywords.pop('env', None) or {})
        assert not keywords, sorted(keywords)
        return entry.invoke(TOOL, arguments, environment, cwd=self.inner)


@pytest.fixture
def machine(tmpdir):
    return Machine(tmpdir)


def ending(path, parts=2):
    """The last components of a path, with forward slashes, whichever
    separator the tool's interpreter wrote."""
    return '/'.join(re.split(r'[\\/]+', path.strip())[-parts:])


def refused_output(stderr):
    """The output directory the run settled on, read off the refusal a
    directory that does not exist earns.  A bare repr, so a Windows path
    arrives with its separators doubled."""
    found = re.search(r"--output '([^']*)' is not a directory", stderr)
    assert found, stderr
    return found.group(1)


def winner(stderr):
    """Which layer set the output.  The names are unique per layer."""
    return ending(refused_output(stderr), 1)


# --- layers -----------------------------------------------------------------

def test_every_layer_merges_and_the_nearest_wins(machine):
    layers = [machine.system('output = "system-out"\n'),
              machine.dotfile('output = "dotfile-out"\n'),
              machine.user('output = "user-out"\n'),
              machine.parent('output = "parent-out"\n'),
              machine.project('output = "project-out"\n')]
    for expected in ('project-out', 'parent-out', 'user-out',
                     'dotfile-out', 'system-out'):
        assert winner(machine.run('absent.pdf')[2]) == expected
        os.remove(layers.pop())


def test_a_later_file_overrides_only_the_keys_it_sets(machine):
    """The system layer names the output and the project layer asks for
    JSON.  The output refusal proves the first; the second is proved once
    the refusal is out of the way."""
    system = machine.system('output = "system-out"\n')
    machine.project('json = true\n')
    assert winner(machine.run('absent.pdf')[2]) == 'system-out'
    os.remove(system)
    out = machine.run('absent.pdf')[1]
    assert set(json.loads(out)) == {'results', 'config'}, out


def test_files_are_read_least_specific_first(machine):
    """Merge order, as `-v` reports it: the system directory, the dotfile,
    the XDG user file and then its fragments in lexical order, then the
    project walk, nearest last."""
    machine.system('')
    machine.dotfile('')
    machine.user('')
    machine.user('', name=os.path.join('conf.d', '20-late.toml'))
    machine.user('', name=os.path.join('conf.d', '10-early.toml'))
    machine.parent('')
    machine.project('')
    err = machine.run('-v', 'absent.pdf')[2]
    read = [ending(line, 3) for line in err.splitlines()
            if line.strip().startswith('config: read ')]
    base = os.path.basename(machine.base)
    assert read == [
        'sys-dir/pdf-extract/config.toml',
        base + '/home-dir/.pdf-extract.toml',
        'xdghome-dir/pdf-extract/config.toml',
        'pdf-extract/conf.d/10-early.toml',
        'pdf-extract/conf.d/20-late.toml',
        base + '/outer/.pdf-extract.toml',
        'outer/inner/.pdf-extract.toml',
    ], err


def test_the_dotfile_is_read_once_when_the_walk_reaches_home(machine):
    """Run from the home directory, the walk's file there is the dotfile.
    It stays in the user layer, below the XDG user file, and is not read a
    second time as a project file."""
    machine.dotfile('output = "dotfile-out"\n')
    machine.user('output = "user-out"\n')
    environment = dict(machine.env)
    environment[PREFIX + 'CONFIG_STOP'] = 'depth:0'
    err = entry.invoke(TOOL, ['-v', 'absent.pdf'], environment,
                       cwd=machine.home)[2]
    assert winner(err) == 'user-out', err
    read = [line for line in err.splitlines() if 'config: read' in line]
    assert len(read) == 2, err


def test_the_first_system_directory_wins(machine):
    """XDG_CONFIG_DIRS runs the other way: its first entry matters most, so
    it is merged last.  The list is colon-separated, as the suite's own
    shell spells it."""
    first = os.path.join(machine.base, 'first')
    second = os.path.join(machine.base, 'second')
    write(os.path.join(first, TOOL, 'config.toml'), 'output = "first-out"\n')
    write(os.path.join(second, TOOL, 'config.toml'),
          'output = "second-out"\n')
    err = machine.run('absent.pdf', env={
        'XDG_CONFIG_DIRS': first + os.pathsep + second})[2]
    assert winner(err) == 'first-out'


# --- precedence -------------------------------------------------------------

def test_the_environment_beats_a_file(machine):
    machine.project('output = "project-out"\n')
    err = machine.run('absent.pdf', env={PREFIX + 'OUTPUT': 'env-out'})[2]
    assert winner(err) == 'env-out'


def test_the_command_line_beats_both(machine):
    machine.project('output = "project-out"\n')
    err = machine.run('--output', 'cli-out', 'absent.pdf',
                      env={PREFIX + 'OUTPUT': 'env-out'})[2]
    assert winner(err) == 'cli-out'


def test_a_negation_on_the_command_line_beats_a_file(machine):
    machine.project('json = true\n')
    out = machine.run('--no-json', 'absent.pdf')[1]
    assert not out.lstrip().startswith('{'), out


def test_a_false_in_the_environment_beats_a_file(machine):
    machine.project('json = true\n')
    out = machine.run('absent.pdf', env={PREFIX + 'JSON': '0'})[1]
    assert not out.lstrip().startswith('{'), out


def unparseable(machine):
    return write(os.path.join(machine.inner, 'probe.pdf'), 'not a document')


def announces(stderr):
    """Whether the run named the document it was working on: the one line
    that appears at normal volume and not at quiet."""
    return any(line.startswith('probe.pdf') for line in stderr.splitlines())


def test_a_quiet_level_on_the_command_line_beats_a_verbose_file(machine):
    """Loudest wins within one source only."""
    path = unparseable(machine)
    machine.project('verbose = true\n')
    assert 'config: read' in machine.run(path)[2]
    assert not announces(machine.run('--quiet', path)[2])


def test_a_level_in_the_environment_beats_one_in_a_file(machine):
    path = unparseable(machine)
    machine.project('debug = true\n')
    assert 'volume: debug' in machine.run(path)[2]
    err = machine.run(path, env={PREFIX + 'QUIET': '1'})[2]
    assert 'volume:' not in err and not announces(err), err


def test_a_refused_level_is_refused_in_a_file_too(machine):
    path = unparseable(machine)
    machine.project('quiet = true\n')
    assert not announces(machine.run(path)[2])
    assert announces(machine.run('--no-quiet', path)[2])


def test_a_repeatable_option_takes_an_array(machine):
    """Read back through the one tool that has one.  A pattern that is not
    a regular expression is refused naming itself, before the recording is
    opened, so the second element reaching that refusal proves the array
    arrived as the option's list."""
    write(os.path.join(machine.inner, 'clip.mp4'), 'not a recording')
    write(os.path.join(machine.inner, '.screencast-extract.toml'),
          'redact_pattern = ["fine", "([unclosed"]\n')
    environment = dict(machine.env)
    environment['SCREENCAST_EXTRACT_CONFIG_STOP'] = 'depth:0'
    code, _, err = entry.invoke('screencast-extract', ['clip.mp4'],
                                environment, cwd=machine.inner)
    assert code == 2, err
    assert '([unclosed' in err, err


# --- paths ------------------------------------------------------------------

def test_a_relative_path_is_resolved_against_its_file(machine):
    """Not against the working directory, which says nothing about what the
    file's author meant.  The run is in `inner`; the file is in `outer`."""
    machine.parent('output = "trees"\n')
    err = machine.run('absent.pdf')[2]
    assert ending(refused_output(err)) == 'outer/trees', err


def test_a_relative_path_from_the_environment_is_not_moved(machine):
    machine.parent('output = "trees"\n')
    err = machine.run('absent.pdf', env={PREFIX + 'OUTPUT': 'env-trees'})[2]
    assert refused_output(err) == 'env-trees', err


def test_an_absolute_path_is_left_alone(machine):
    target = os.path.join(machine.base, 'elsewhere')
    machine.project('output = "%s"\n' % target.replace('\\', '/'))
    err = machine.run('absent.pdf')[2]
    assert ending(refused_output(err)) == \
        os.path.basename(machine.base) + '/elsewhere', err


# --- replacement ------------------------------------------------------------

def test_config_discards_the_stack(machine):
    machine.system('output = "system-out"\n')
    machine.project('output = "project-out"\n')
    named = write(os.path.join(machine.base, 'only.toml'), 'json = true\n')
    code, out, err = machine.run('--config', named, 'absent.pdf')
    assert 'is not a directory' not in err, err
    assert [ending(p, 1) for p in json.loads(out)['config']] == \
        ['only.toml'], out
    assert '--config' in err and 'only.toml' in err, err


def test_config_names_itself_at_normal_volume_only(machine):
    named = write(os.path.join(machine.base, 'only.toml'), '')
    assert 'only.toml' in machine.run('--config', named, 'absent.pdf')[2]
    assert 'only.toml' not in \
        machine.run('-q', '--config', named, 'absent.pdf')[2]


def test_the_config_variable_is_named_at_normal_volume(machine):
    named = write(os.path.join(machine.base, 'only.toml'), 'json = true\n')
    code, out, err = machine.run('absent.pdf',
                                 env={PREFIX + 'CONFIG': named})
    assert PREFIX + 'CONFIG' in err and 'only.toml' in err, err
    assert [ending(p, 1) for p in json.loads(out)['config']] == \
        ['only.toml'], out


def test_the_command_line_config_beats_the_variable(machine):
    one = write(os.path.join(machine.base, 'one.toml'), 'json = true\n')
    two = write(os.path.join(machine.base, 'two.toml'), 'json = true\n')
    out = machine.run('--config', one, 'absent.pdf',
                      env={PREFIX + 'CONFIG': two})[1]
    assert [ending(p, 1) for p in json.loads(out)['config']] == \
        ['one.toml'], out


def test_a_config_that_is_not_there_is_a_usage_error(machine):
    code, _, err = machine.run('--config', 'missing.toml', 'absent.pdf')
    assert code == 2, err
    assert 'missing.toml' in err, err


def test_a_relative_path_in_the_named_file_follows_the_file(machine):
    named = write(os.path.join(machine.base, 'named', 'only.toml'),
                  'output = "trees"\n')
    err = machine.run('--config', named, 'absent.pdf')[2]
    assert ending(refused_output(err)) == 'named/trees', err


# --- reporting --------------------------------------------------------------

def test_the_report_lists_the_files_read_in_order(machine):
    machine.user('')
    machine.project('json = true\n')
    out = machine.run('absent.pdf')[1]
    assert [ending(p) for p in json.loads(out)['config']] == [
        'pdf-extract/config.toml', 'inner/.pdf-extract.toml'], out


def test_the_report_lists_nothing_when_nothing_was_read(machine):
    out = machine.run('--json', 'absent.pdf')[1]
    assert json.loads(out)['config'] == [], out


def test_a_file_read_is_not_named_at_normal_volume(machine):
    machine.project('')
    assert 'config: read' not in machine.run('absent.pdf')[2]


# --- refusal ----------------------------------------------------------------

def test_an_unknown_key_is_a_usage_error(machine):
    machine.project('json = true\nmax_pagez = "5"\n')
    code, out, err = machine.run('absent.pdf')
    assert code == 2, err
    assert 'max_pagez' in err and '.pdf-extract.toml' in err, err
    assert out == '', out


@pytest.mark.parametrize('line', ('json = "yes"', 'output = 5',
                                  'max_pages = 5.0', 'max_pages = true',
                                  'max_pages = ["5"]', 'color = "loud"',
                                  'output = ["a"]', 'verbose = 2',
                                  'images = {}'))
def test_a_mistyped_value_is_a_usage_error(machine, line):
    machine.project(line + '\n')
    code, _, err = machine.run('absent.pdf')
    assert code == 2, err
    assert line.split()[0] in err and '.pdf-extract.toml' in err, err


@pytest.mark.parametrize('line', ('max_pages = 50', 'max_pages = "50"'))
def test_a_number_may_be_an_integer_or_a_string(machine, line):
    machine.project(line + '\n')
    code, _, err = machine.run('absent.pdf')
    assert code == 1, err
    assert 'no such file' in err, err


def test_an_integer_arrives_as_the_options_value(machine):
    """Read back through a check the tool makes before it opens the
    recording: a negative hold is refused, naming the option."""
    write(os.path.join(machine.inner, 'clip.mp4'), 'not a recording')
    write(os.path.join(machine.inner, '.screencast-extract.toml'),
          'keep_held = -1\n')
    environment = dict(machine.env)
    environment['SCREENCAST_EXTRACT_CONFIG_STOP'] = 'depth:0'
    code, _, err = entry.invoke('screencast-extract', ['clip.mp4'],
                                environment, cwd=machine.inner)
    assert code == 2, err
    assert '--keep-held may not be negative' in err, err


def test_a_key_reaches_the_tool_that_named_it(machine):
    """`sample_over` is xlsx-extract's newest key, read back through a check
    the tool makes before it opens the workbook: a negative threshold is
    refused naming the option, whichever of the three routes set it."""
    write(os.path.join(machine.inner, '.xlsx-extract.toml'),
          'sample_over = -1\n')
    environment = dict(machine.env)
    environment['XLSX_EXTRACT_CONFIG_STOP'] = 'depth:0'
    code, _, err = entry.invoke('xlsx-extract', ['absent.xlsx'],
                                environment, cwd=machine.inner)
    assert code == 2, err
    assert '--sample-over may not be negative' in err, err


def test_a_key_is_outranked_by_the_environment(machine):
    """Command line, environment, file, default -- for the newest key as for
    every other.  The file asks for a threshold the environment refuses, and
    the refusal names the value the environment set."""
    write(os.path.join(machine.inner, '.xlsx-extract.toml'),
          'sample_over = 50\n')
    environment = dict(machine.env)
    environment['XLSX_EXTRACT_CONFIG_STOP'] = 'depth:0'
    environment['XLSX_EXTRACT_SAMPLE_OVER'] = 'lots'
    code, _, err = entry.invoke('xlsx-extract', ['absent.xlsx'],
                                environment, cwd=machine.inner)
    assert code == 2, err
    assert "--sample-over 'lots' is not a number" in err, err


def test_a_path_takes_only_a_string(machine):
    write(os.path.join(machine.inner, 'clip.mp4'), 'not a recording')
    write(os.path.join(machine.inner, '.screencast-extract.toml'),
          'model_path = 5\n')
    environment = dict(machine.env)
    environment['SCREENCAST_EXTRACT_CONFIG_STOP'] = 'depth:0'
    code, _, err = entry.invoke('screencast-extract', ['clip.mp4'],
                                environment, cwd=machine.inner)
    assert code == 2, err
    assert 'model_path' in err and 'an integer' in err, err


def test_a_file_that_does_not_parse_is_a_usage_error(machine):
    machine.user('json = true\njson = \n')
    code, _, err = machine.run('absent.pdf')
    assert code == 2, err
    assert 'config.toml' in err and 'line 2' in err, err


def test_a_broken_file_stops_the_run_before_any_source(machine):
    path = unparseable(machine)
    machine.project('nonsense = 1\n')
    code, _, err = machine.run(path)
    assert code == 2, err
    assert not announces(err), err


def test_config_stop_in_a_file_is_ignored_aloud(machine):
    """The walk is bounded at depth 0 from the environment, and the project
    file asks to lift the bound.  The parent's file stays unread."""
    machine.parent('output = "parent-out"\n')
    machine.project('config_stop = "root"\njson = true\n')
    code, out, err = machine.run('absent.pdf',
                                 env={PREFIX + 'CONFIG_STOP': 'depth:0'})
    assert 'is not a directory' not in err, err
    assert 'config_stop' in err and '.pdf-extract.toml' in err, err
    assert [ending(p) for p in json.loads(out)['config']] == [
        'inner/.pdf-extract.toml'], out


def test_config_in_a_file_is_ignored_aloud(machine):
    machine.project('config = "other.toml"\n')
    code, _, err = machine.run('absent.pdf')
    assert 'config ' in err and 'ignored' in err, err
    assert 'is not a' not in err, err


@pytest.mark.parametrize('mode', ('root,home', 'home,root', 'root,depth:2',
                                  'nowhere', 'depth:x', 'depth:', ''))
def test_a_bad_stop_mode_is_a_usage_error(machine, mode):
    code, _, err = machine.run('--config-stop', mode, 'absent.pdf')
    assert code == 2, err
    assert '--config-stop' in err, err


def test_a_bad_stop_mode_in_the_environment_is_a_usage_error(machine):
    code, _, err = machine.run('absent.pdf',
                               env={PREFIX + 'CONFIG_STOP': 'root,home'})
    assert code == 2, err
    assert PREFIX + 'CONFIG_STOP' in err, err


def test_the_stop_mode_is_checked_even_under_config(machine):
    named = write(os.path.join(machine.base, 'only.toml'), '')
    code, _, err = machine.run('--config', named, '--config-stop', 'root,home',
                               'absent.pdf')
    assert code == 2, err


# --- a platform without an ownership check ----------------------------------

NOTICE = 'ownership check is not in force'


def test_an_unchecked_walk_says_so_when_a_project_file_is_read(machine):
    """Whether the tool's interpreter can check ownership is asked of the
    tool: at debug it says which stop modes are in force.  A Windows
    interpreter cannot, and must then say so aloud whenever the walk it
    could not bound contributed a file."""
    stop = {PREFIX + 'CONFIG_STOP': 'ownership,depth:1'}
    unchecked = NOTICE in machine.run('-d', 'absent.pdf', env=stop)[2]

    machine.project('')
    err = machine.run('absent.pdf', env=stop)[2]
    assert (NOTICE in err) == unchecked, err
    assert NOTICE not in machine.run('-q', 'absent.pdf', env=stop)[2]


def test_the_notice_waits_for_a_project_file(machine):
    machine.user('')
    err = machine.run('absent.pdf',
                      env={PREFIX + 'CONFIG_STOP': 'ownership,depth:1'})[2]
    assert NOTICE not in err, err


# --- every tool -------------------------------------------------------------

@pytest.mark.parametrize('tool', NAMES)
def test_every_help_describes_the_files(tool):
    out = entry.invoke(tool, ['--help'])[1]
    flat = ' '.join(out.split())
    assert 'Configuration files:' in out, tool
    for needle in ('/etc/%s.conf' % tool, '~/.%s.toml' % tool,
                   '.%s.toml' % tool, '.%s-root' % tool, 'config_stop',
                   'ownership,home', 'depth:N', 'replaces',
                   'command line, environment, configuration file, '
                   'built-in default'):
        assert needle in flat, (tool, needle)
    assert 'no config' not in flat, tool


@pytest.mark.parametrize('tool', NAMES)
def test_every_tool_reads_its_own_file(tool, tmpdir):
    """A key no tool knows is refused naming the file, which is proof the
    file was read, by this tool and under this name."""
    work = str(tmpdir)
    write(os.path.join(work, '.' + tool + '.toml'), 'no_such_key = true\n')
    prefix = tool.upper().replace('-', '_') + '_'
    code, _, err = entry.invoke(tool, ['absent'], {
        'HOME': work,
        'XDG_CONFIG_HOME': os.path.join(work, 'xdg-home'),
        'XDG_CONFIG_DIRS': os.path.join(work, 'xdg-dirs'),
        prefix + 'CONFIG_STOP': 'depth:0'}, cwd=work)
    assert code == 2, err
    assert 'no_such_key' in err and '.%s.toml' % tool in err, err


# --- the walk, against common -----------------------------------------------

def inside(base, found):
    """The walked directories under `base`, relative to it, root-most
    first."""
    base = os.path.realpath(str(base))
    return [os.path.relpath(d, base) for d in found.directories
            if d.startswith(base + os.sep)]


def walk(start, text, **keywords):
    modes, depth = common.stop_modes(text)
    return common.walk_ancestors('probe-extract', start, modes, depth,
                                 **keywords)


A = 'a'
AB = os.path.join('a', 'b')
ABC = os.path.join('a', 'b', 'c')


@pytest.fixture
def chain(tmpdir):
    path = os.path.join(str(tmpdir), ABC)
    os.makedirs(path)
    return path


def test_depth_counts_levels_above_the_start(tmpdir, chain):
    assert inside(tmpdir, walk(chain, 'depth:0')) == [ABC]
    assert inside(tmpdir, walk(chain, 'depth:2')) == [A, AB, ABC]


def test_the_smallest_depth_wins(tmpdir, chain):
    assert inside(tmpdir, walk(chain, 'depth:2,depth:1')) == [AB, ABC]


def test_home_is_included_and_not_passed(tmpdir, chain):
    home = os.path.join(str(tmpdir), AB)
    found = walk(chain, 'home', home=home)
    assert inside(tmpdir, found) == [AB, ABC]
    assert found.stopped.mode == 'home'


@pytest.mark.parametrize('marker', ('.git', '.hg'))
def test_a_project_root_is_included_and_not_passed(tmpdir, chain, marker):
    os.makedirs(os.path.join(str(tmpdir), AB, marker))
    found = walk(chain, 'project')
    assert inside(tmpdir, found) == [AB, ABC]
    assert found.stopped.mode == 'project'


def test_a_git_file_marks_a_project_too(tmpdir, chain):
    """A worktree's `.git` is a file, not a directory."""
    write(os.path.join(str(tmpdir), AB, '.git'), 'gitdir: elsewhere\n')
    assert inside(tmpdir, walk(chain, 'project')) == [AB, ABC]


def test_group_walks_through_a_project_to_its_sentinel(tmpdir, chain):
    os.makedirs(os.path.join(str(tmpdir), AB, '.git'))
    write(os.path.join(str(tmpdir), A, '.probe-extract-root'), '')
    found = walk(chain, 'group')
    assert inside(tmpdir, found) == [A, AB, ABC]
    assert found.stopped.mode == 'group'


def test_group_without_a_sentinel_is_project(tmpdir, chain):
    os.makedirs(os.path.join(str(tmpdir), AB, '.git'))
    found = walk(chain, 'group')
    assert inside(tmpdir, found) == [AB, ABC]
    assert found.stopped.mode == 'project'


def test_another_tools_sentinel_is_not_a_group(tmpdir, chain):
    os.makedirs(os.path.join(str(tmpdir), AB, '.git'))
    write(os.path.join(str(tmpdir), A, '.other-extract-root'), '')
    assert inside(tmpdir, walk(chain, 'group')) == [AB, ABC]


def test_root_walks_to_the_top(tmpdir, chain):
    found = walk(chain, 'root')
    top = found.directories[0]
    assert os.path.dirname(top) == top
    assert inside(tmpdir, found) == [A, AB, ABC]


def test_the_walk_follows_the_resolved_path(tmpdir, chain):
    """The link's parent is the case's directory; the target's parent is
    `a/b`, and that is the one the walk must take."""
    link = os.path.join(str(tmpdir), 'link')
    try:
        os.symlink(chain, link)
    except (AttributeError, NotImplementedError, OSError) as error:
        pytest.skip('cannot make a symbolic link here: %s' % error)
    assert inside(tmpdir, walk(link, 'depth:1')) == [AB, ABC]


def test_a_change_of_filesystem_is_excluded(tmpdir, chain, monkeypatch):
    """A second filesystem is not something a case can mount, so the device
    number `a` reports is stated instead."""
    real = os.stat
    mounted = os.path.realpath(os.path.join(str(tmpdir), A))

    def stat_of(path, *arguments, **keywords):
        status = real(path, *arguments, **keywords)
        if os.path.realpath(path) != mounted:
            return status
        fields = list(status[:10])
        fields[2] = status.st_dev + 1
        return os.stat_result(fields)

    monkeypatch.setattr(os, 'stat', stat_of)
    found = walk(chain, 'mount')
    assert inside(tmpdir, found) == [AB, ABC]
    assert found.stopped.mode == 'mount'
    assert found.stopped.directory == mounted


needs_uid = pytest.mark.skipif(
    not hasattr(os, 'getuid') or os.getuid() == 0,
    reason='ownership is checked only for a POSIX user other than root')


def other_writable(path):
    os.chmod(path, os.stat(path).st_mode | stat.S_IWOTH)
    if not os.stat(path).st_mode & stat.S_IWOTH:
        pytest.skip('this filesystem does not keep the other-write bit')


@needs_uid
def test_a_world_writable_ancestor_is_excluded(tmpdir, chain):
    other_writable(os.path.join(str(tmpdir), A))
    found = walk(chain, 'ownership')
    assert inside(tmpdir, found) == [AB, ABC]
    assert found.stopped.mode == 'ownership'
    assert found.stopped.directory == \
        os.path.realpath(os.path.join(str(tmpdir), A))


@needs_uid
def test_a_directory_owned_by_someone_else_is_excluded(tmpdir, chain):
    found = walk(chain, 'ownership', uid=os.getuid() + 1)
    assert found.directories == []
    assert found.stopped.directory == os.path.realpath(chain)


@needs_uid
def test_an_ownership_stop_is_named_at_verbose(tmpdir, chain):
    other_writable(os.path.join(str(tmpdir), A))
    found = walk(chain, 'ownership')
    said = [message for level, message in found.notices
            if level == 'detail']
    assert any('--config-stop root' in message
               and os.path.realpath(os.path.join(str(tmpdir), A)) in message
               for message in said), found.notices
    assert not [n for n in found.notices if n[0] == 'info'], found.notices


@needs_uid
def test_ownership_names_a_sentinel_it_stopped_below(tmpdir, chain):
    a = os.path.realpath(os.path.join(str(tmpdir), A))
    b = os.path.realpath(os.path.join(str(tmpdir), AB))
    write(os.path.join(a, '.probe-extract-root'), '')
    other_writable(b)
    found = walk(chain, 'ownership,home', home=str(tmpdir))
    said = [message for level, message in found.notices if level == 'info']
    assert len(said) == 1, found.notices
    assert a in said[0] and b in said[0], said
    assert '--config-stop group' in said[0], said


@needs_uid
def test_ownership_ignores_its_default_when_nothing_is_there(tmpdir, chain):
    """Ordinary work: every directory the user's own, nothing to say."""
    found = walk(chain, 'ownership,home', home=str(tmpdir))
    assert found.notices == [] or all(n[0] == 'debug'
                                      for n in found.notices)


def test_root_is_trusted_everywhere(tmpdir, chain):
    found = walk(chain, 'ownership,depth:2', uid=0, groups=())
    assert inside(tmpdir, found) == [A, AB, ABC]
    assert not found.unchecked


def test_a_platform_without_uids_drops_ownership(tmpdir, chain,
                                                  monkeypatch):
    monkeypatch.delattr(os, 'getuid', raising=False)
    found = walk(chain, 'ownership,depth:1')
    assert found.unchecked
    assert inside(tmpdir, found) == [AB, ABC]


def status(mode, uid, gid):
    return os.stat_result((stat.S_IFDIR | mode, 0, 0, 0, uid, gid,
                           0, 0, 0, 0))


@pytest.mark.parametrize('mode,uid,gid,groups,trusted', (
    (0o755, 1000, 1000, (1000,), True),
    (0o700, 1000, 1000, (1000,), True),
    (0o775, 1000, 1000, (1000,), True),
    (0o775, 1000, 2000, (1000,), False),
    (0o775, 1000, 2000, (1000, 2000), True),
    (0o757, 1000, 1000, (1000,), False),
    (0o1777, 1000, 1000, (1000,), False),
    (0o755, 1001, 1000, (1000,), False),
))
def test_what_ownership_trusts(mode, uid, gid, groups, trusted):
    reason = common.untrusted(status(mode, uid, gid), 1000, groups)
    assert (reason is None) == trusted, reason


@pytest.mark.parametrize('text', ('root,home', 'ownership,root',
                                  'root,depth:0', 'home,,project',
                                  'depth:-1', 'Home'))
def test_a_bad_stop_set_is_refused(text):
    with pytest.raises(common.SourceError) as caught:
        common.stop_modes(text)
    assert caught.value.code == common.EXIT_USAGE


def test_the_default_stop_is_ownership_and_home():
    assert common.stop_modes(common.STOP_DEFAULT) == (
        {'ownership', 'home'}, None)


def test_every_mode_is_accepted_alone():
    for text in ('ownership', 'mount', 'project', 'group', 'home',
                 'depth:3', 'root'):
        common.stop_modes(text)
    assert common.stop_modes('group,mount') == ({'group', 'mount'}, None)
