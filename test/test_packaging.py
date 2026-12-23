"""The distribution metadata, against the code it describes.

Building a wheel takes a network and a minute, so the build itself is a
phase gate rather than a case.  What is a case is the part that rots
silently: a seventh tool with no console script, an extra naming a library
the tool no longer imports, a floor that drifts from the one the wrappers
enforce.  Each of those ships as a package that installs and then fails for
somebody else.
"""

import io
import os
import re

import pytest

try:
    import tomllib
except ImportError:                                           # pragma: no cover
    tomllib = None

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PYPROJECT = os.path.join(ROOT, 'pyproject.toml')
PACKAGE = os.path.join(ROOT, 'src', 'extract_for_ai')

TOOLS = ('pdf', 'docx', 'pptx', 'xlsx', 'msg', 'accdb', 'screencast')

pytestmark = [
    pytest.mark.skipif(not os.path.exists(PYPROJECT),
                       reason='not packaged in this tree'),
    # Hand-parsing TOML is how a check ends up testing its own parser.  The
    # standard library has one from 3.11 and the floor is 3.12.
    pytest.mark.skipif(tomllib is None,
                       reason='no tomllib in this interpreter'),
]


def project():
    with io.open(PYPROJECT, 'rb') as handle:
        return tomllib.load(handle)


def extras():
    return project()['project']['optional-dependencies']


def test_every_tool_has_a_console_script():
    scripts = project()['project']['scripts']
    for tool in TOOLS:
        assert scripts.get('%s-extract' % tool) == \
            'extract_for_ai.%s_extract:main' % tool, tool
    # Two names that are not tools: the dispatcher and the map.  Neither
    # reads a document, and the count is written out rather than relaxed to
    # `>=` so that a console script added by accident still fails here.
    assert set(scripts) == set('%s-extract' % t for t in TOOLS) \
        | {'extract-for-ai', 'extract-for-ai-map'}, sorted(scripts)


def test_no_console_script_names_a_module_that_is_not_there():
    for name, target in project()['project']['scripts'].items():
        module = target.split(':')[0].split('.')[-1]
        assert os.path.isfile(os.path.join(PACKAGE, module + '.py')), name


def test_every_tool_has_an_extra():
    named = extras()
    for tool in TOOLS:
        assert tool in named, tool
    assert 'all' in named


def test_the_all_extra_carries_every_other_one():
    named = extras()
    every = set()
    for name, requirements in named.items():
        if name != 'all':
            every |= set(requirements)
    assert every <= set(named['all']), sorted(every - set(named['all']))


def test_the_extras_name_what_the_tools_import():
    """The library a tool imports and the library its extra installs are the
    same claim made twice.  D8 was the first half of this going wrong."""
    wanted = {
        'pdf': ['pypdf', 'pypdfium2'], 'docx': ['python-docx', 'olefile'],
        'pptx': ['python-pptx'], 'xlsx': ['openpyxl'],
        'msg': ['extract-msg'], 'accdb': ['pyodbc'],
        'screencast': ['pillow'],
    }
    named = extras()
    for extra, libraries in wanted.items():
        joined = ' '.join(named[extra])
        for library in libraries:
            assert library in joined, (extra, library)


def test_the_base_install_has_no_third_party_dependency():
    """A user who reads one format pays for one format."""
    assert project()['project']['dependencies'] == []


def test_the_floor_matches_what_the_wrappers_enforce():
    """The wrappers refuse an interpreter below 3.12.  A distribution that
    says otherwise installs somewhere it cannot run."""
    assert project()['project']['requires-python'] == '>=3.12'
    wrapper = io.open(os.path.join(ROOT, 'bin', 'pdf-extract'),
                      encoding='utf-8').read()
    assert '(3, 12)' in wrapper


def test_a_version_ceiling_is_above_its_floor():
    """PEP 440 compares version segments as numbers, so 0.47 is greater than
    0.5 and `olefile>=0.47,<0.5` can never resolve.  The accepted plan
    carried exactly that range, and an install found it; this is cheaper
    than an install."""
    def parts(version):
        return [int(p) for p in re.findall(r'\d+', version)]

    for requirements in extras().values():
        for requirement in requirements:
            floor = re.search(r'>=\s*([\d.]+)', requirement)
            ceiling = re.search(r'<\s*([\d.]+)', requirement)
            if floor and ceiling:
                assert parts(floor.group(1)) < parts(ceiling.group(1)), \
                    requirement


def test_every_wrapper_reseeds_when_its_requirements_differ():
    """AGENTS.md: a wrapper rebuilds its virtual environment whenever its
    requirements file differs from the stamp.  Every checkout's wrapper
    shares one environment per tool, so comparing times alone let an older
    checkout reseed it and a newer one then run on the older pins: on
    2026-09-17 `main`, checked out beside a branch that added pypdfium2,
    reseeded pdf-extract without it and 72 cases failed on the branch.
    Rebuilding the environment is the network, so this reads the wrapper
    rather than running it."""
    for tool in TOOLS:
        name = tool + '-extract'
        text = io.open(os.path.join(ROOT, 'bin', name),
                       encoding='utf-8').read()
        assert '! cmp -s "$requirements" "$stamp"' in text, name
