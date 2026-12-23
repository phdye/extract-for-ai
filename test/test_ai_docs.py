"""doc/ai/, the pages another session reads to use this family, against the
two gates `ai-docs-check` applies.

Structure.  `ai-docs-check`, found through AI_DOCS_CHECK and then PATH,
passes over the tree: page heads, index pages, route tables generated from
the pages, relative links.  Where neither yields it the case skips, naming
AI_DOCS_CHECK.  On the designated host that skip is a failure to run the
gate, not a pass, and AGENTS.md says how the suite is started there.

Interface.  Every option a tool accepts is named in `cli/option.md` or in
that tool's own page, so a caller who reads only these pages is never
surprised by the parser.  The accepted set is the one
`test_cli_contract.py` reads from the source, so the two gates cannot
disagree about what a tool takes.
"""

import os
import re
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOCS = os.path.join(ROOT, 'doc', 'ai')
sys.path.insert(0, HERE)

import test_cli_contract as contract                          # noqa: E402

CHECKER = 'AI_DOCS_CHECK'


def checker():
    named = os.environ.get(CHECKER)
    if named:
        if not os.path.isfile(named):
            raise AssertionError('%s names %r, which is not a file'
                                 % (CHECKER, named))
        return named
    return shutil.which('ai-docs-check')


def test_the_tree_passes_ai_docs_check():
    found = checker()
    if not found:
        pytest.skip('ai-docs-check is not on PATH and %s is not set; set it '
                    'to the path of ai-docs-check' % CHECKER)
    result = subprocess.run([sys.executable, found, DOCS],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out = result.stdout.decode('utf-8', 'replace')
    assert result.returncode == 0, out + result.stderr.decode('utf-8',
                                                              'replace')


def page(*parts):
    with open(os.path.join(DOCS, *parts), encoding='utf-8') as handle:
        return handle.read()


def named_options(text):
    """Long options, and the short ones written beside them."""
    return set(re.findall(r'(?<![\w-])--[a-z][a-z0-9-]*', text)) | \
        set(re.findall(r'(?<![\w-])-[A-Za-z](?=,)', text))


@pytest.mark.parametrize('tool', contract.NAMES)
def test_every_option_a_tool_accepts_is_documented(tool):
    stem = tool[:-len('-extract')]
    documented = named_options(page('cli', 'option.md')) | \
        named_options(page('cli', 'tool', stem + '.md'))
    # `cli/option.md` states that every flag has a `--no-` counterpart, so
    # a `--no-` form whose flag is named is documented by that rule.
    missing = sorted(o for o in contract.accepted(tool) - documented
                     if not (o.startswith('--no-')
                             and '--' + o[len('--no-'):] in documented))
    assert not missing, ('%s accepts options doc/ai does not name: %s'
                         % (tool, missing))


@pytest.mark.parametrize('tool', contract.NAMES)
def test_every_tool_has_its_page(tool):
    stem = tool[:-len('-extract')]
    assert os.path.isfile(os.path.join(DOCS, 'cli', 'tool', stem + '.md'))
    assert os.path.isfile(os.path.join(DOCS, 'api', 'tree', 'format',
                                       stem + '.md'))
