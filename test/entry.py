"""How the suite reaches a tool.

Every case drives a tool as a subprocess, and there are two things worth
driving.  By default it is the development wrapper in `bin/`, which runs the
package from `src/` -- that is the checkout, and it is what a developer
edits.  With `EXTRACT_FOR_AI_ENTRY=console` it is the installed console
script, resolved from PATH, which is what a user gets.

The accepted plan asks for both: criterion 14 says the suite passes against
the installed distribution and not only the checkout.  One switch in one
place is how that stays true, rather than a second copy of the suite whose
divergence nobody would notice.
"""

import atexit
import os
import shutil
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WRAPPERS = os.path.join(ROOT, 'bin')

CONSOLE = 'console'
ENTRY = 'EXTRACT_FOR_AI_ENTRY'


def installed():
    return os.environ.get(ENTRY, '').strip().lower() == CONSOLE


def command(tool):
    """The argv prefix that runs `tool`."""
    if installed():
        return [tool]
    return ['bash', os.path.join(WRAPPERS, tool)]


def available(tool):
    if installed():
        from shutil import which
        return which(tool) is not None
    return os.path.exists(os.path.join(WRAPPERS, tool))


# An empty home for every tool the suite starts.  The tools read
# configuration files from the home directory, the XDG directories and the
# working directory's ancestors, and a file the operator keeps for real work
# would otherwise decide what a case sees.  Made once, removed at exit.
EMPTY = tempfile.mkdtemp(prefix='extract-for-ai-suite-')
atexit.register(shutil.rmtree, EMPTY, True)


def prefix_of(tool):
    return tool.upper().replace('-', '_') + '_'


def isolation(tool):
    """The variables that keep a tool's configuration files out of a case.

    The walk for project files is held to the working directory, which is
    the checkout or a case's own directory.  The system file under /etc
    cannot be moved by a variable, so its presence fails the case rather
    than letting it decide the outcome unseen.

    The wrapper keeps its virtual environment under the home directory, so
    the real one is named outright; otherwise the empty home would get a
    fresh one, built from the network, on every run.
    """
    system = '/etc/%s.conf' % tool
    if os.path.exists(system):
        raise AssertionError('%s exists on this host and would be read by '
                             'every case; move it aside to run the suite'
                             % system)
    prefix = prefix_of(tool)
    home = os.environ.get('HOME') or os.path.expanduser('~')
    return {
        'HOME': EMPTY,
        'XDG_CONFIG_HOME': os.path.join(EMPTY, '.config'),
        'XDG_CONFIG_DIRS': os.path.join(EMPTY, 'xdg'),
        prefix + 'CONFIG_STOP': 'depth:0',
        prefix + 'VENV': os.environ.get(prefix + 'VENV')
        or os.path.join(home, '.venv', tool),
    }


def invoke(tool, arguments, env=None, cwd=None):
    """(code, stdout, stderr).  `env` adds to this process's environment
    rather than replacing it: a case that cleared PATH would be testing the
    absence of a shell.  The isolation above goes in first, so a case can
    still override any of it."""
    environment = dict(os.environ)
    # SOURCE_DATE_EPOCH sits in the timestamp's precedence, below the
    # option and the variable and above the clock, so an operator who
    # exports it for other build tools would otherwise pin every tree the
    # suite writes and the cases that assert the clock's shape would pass
    # for the wrong reason.  A case that wants it sets it.
    environment.pop('SOURCE_DATE_EPOCH', None)
    environment.update(isolation(tool))
    environment.update(env or {})
    process = subprocess.Popen(
        command(tool) + [str(a) for a in arguments],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL, env=environment, cwd=cwd)
    out, err = process.communicate()
    return (process.returncode,
            out.decode('utf-8', 'replace'),
            err.decode('utf-8', 'replace'))
