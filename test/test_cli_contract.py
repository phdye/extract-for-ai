"""The command line every extractor keeps, asserted for all seven.

Two claims, made here rather than in the per-format modules because they
are claims about the shared contract and belong somewhere a seventh tool
would have to satisfy before it could be called finished:

  The volume flags negate.  A level set in the environment can be refused
  from the command line.  That is the whole reason `--no-quiet`,
  `--no-terse` and `--no-debug` exist: a wrapper that exports one leaves
  the caller no way out of it otherwise, and the level a run settled on is
  invisible until something says so.

  The help and the parser name the same options.  An option a tool accepts
  and does not document is undiscoverable; one it documents and does not
  accept is a lie.  They are the same defect seen from two sides, and a
  set comparison catches both.

Nothing here imports a tool, as in every other module: the wrapper and
what it prints are the interface, and an option only counts as accepted if
the shipped command line accepts it.  Where a set of options cannot be
read off `--help` it is read off the source with `ast`, which parses the
file without executing any of it.
"""

import ast
import os
import sys
import re
import subprocess

import pytest

import entry

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, 'bin')
sys.path.insert(0, os.path.join(ROOT, 'src'))
PACKAGE = os.path.join(ROOT, 'src', 'extract_for_ai')


def module(tool):
    """The file a tool's code lives in.  Dashes at the shell, underscores
    in a Python identifier, and this is the one place the two meet."""
    return os.path.join(PACKAGE, tool.replace('-', '_') + '.py')


# The tool, its environment prefix, and an extension it will accept.  The
# extension matters: three of the seven reject an unexpected one before they
# open the file, so a probe named `junk.txt` would never reach the code
# these cases are about.
TOOLS = (
    ('pdf-extract', 'PDF_EXTRACT_', '.pdf'),
    ('msg-extract', 'MSG_EXTRACT_', '.msg'),
    ('accdb-extract', 'ACCDB_EXTRACT_', '.accdb'),
    ('pptx-extract', 'PPTX_EXTRACT_', '.pptx'),
    ('docx-extract', 'DOCX_EXTRACT_', '.docx'),
    ('xlsx-extract', 'XLSX_EXTRACT_', '.xlsx'),
    ('screencast-extract', 'SCREENCAST_EXTRACT_', '.mp4'),
)
NAMES = [tool[0] for tool in TOOLS]


def wrapper(name):
    return os.path.join(SCRIPTS, name)


pytestmark = pytest.mark.skipif(
    not all(entry.available(name) for name in NAMES),
    reason='the extractors are not in this tree')


def run(tool, *arguments, **keywords):
    """The tool, with the environment this case wants added to ours."""
    environment = keywords.pop('env', None) or {}
    assert not keywords, sorted(keywords)
    return entry.invoke(tool, arguments, environment)


def unparseable(tmpdir, extension):
    """A file the tool will accept by name and fail to read.

    Enough to reach the line that announces which document is being worked
    on, which is the cheapest thing in these tools that appears at NORMAL
    and disappears at QUIET.
    """
    path = os.path.join(str(tmpdir), 'probe' + extension)
    with open(path, 'w') as handle:
        handle.write('not a document')
    return path


def announces(stderr, named):
    """Whether the run named the document it was working on.

    A line rather than a substring: the error a failed run also prints
    carries the whole path, so `named in stderr` would be true at every
    level and would assert nothing.  The announcement is the only line
    that starts with the bare filename.
    """
    return any(line.startswith(named) for line in stderr.splitlines())


# --- a level the environment set can be refused ----------------------------

@pytest.mark.parametrize('tool,prefix,extension', TOOLS)
@pytest.mark.parametrize('level', ('QUIET', 'TERSE'))
def test_a_quiet_level_from_the_environment_can_be_refused(
        tool, prefix, extension, level, tmpdir):
    """D9.  Both levels suppress the per-document line; the --no- form
    puts it back without the caller having to unset the variable, which
    they may not be able to do."""
    path = unparseable(tmpdir, extension)
    named = os.path.basename(path)
    environment = {prefix + level: '1'}

    silenced = run(tool, path, env=environment)[2]
    assert not announces(silenced, named), silenced

    refused = run(tool, '--no-' + level.lower(), path, env=environment)[2]
    assert announces(refused, named), refused


@pytest.mark.parametrize('tool,prefix,extension', TOOLS)
def test_a_debug_level_from_the_environment_can_be_refused(
        tool, prefix, extension, tmpdir):
    """D9 for the loud end, where the evidence is the level itself: the
    run says which volume it settled on, and only at debug."""
    path = unparseable(tmpdir, extension)
    environment = {prefix + 'DEBUG': '1'}

    loud = run(tool, path, env=environment)[2]
    assert 'volume: debug' in loud, loud

    refused = run(tool, '--no-debug', path, env=environment)[2]
    assert 'volume:' not in refused, refused


@pytest.mark.parametrize('tool,prefix,extension', TOOLS)
def test_refusing_a_level_does_not_itself_set_one(
        tool, prefix, extension, tmpdir):
    """A negation says what the caller did not want and nothing about what
    they did, so with DEBUG also set in the environment `--no-quiet` leaves
    the debug level standing rather than dropping to normal."""
    path = unparseable(tmpdir, extension)
    stderr = run(tool, '--no-quiet', path,
                 env={prefix + 'QUIET': '1', prefix + 'DEBUG': '1'})[2]
    assert 'volume: debug' in stderr, stderr


# --- the help and the parser agree -----------------------------------------

OPTION = re.compile(r'(?<![\w-])(--?[A-Za-z][\w-]*)')
COLUMN = 28          # where the description starts in every Options: block
VALUES = {'--color': 'auto'}


def documented(tool):
    """Every option named in the tool's own `Options:` block, and whether
    it takes a value.

    Only the option column is read.  A description mentioning another
    option -- `implies --verbose` -- is prose about an option, not a
    listing of one, and counting it would make the comparison meaningless.
    """
    # splitlines, not split: the tools run on a Windows interpreter and
    # end their lines with CRLF, which this suite reads on Cygwin.
    lines = run(tool, '--help')[1].splitlines()
    assert 'Options:' in lines, tool
    found = {}
    for line in lines[lines.index('Options:') + 1:]:
        if line and not line.startswith(' '):
            break
        column = line[:COLUMN]
        # A metavar belongs to the whole line, not to the long form alone:
        # `-o, --output DIR` documents one option with two spellings, and
        # both of them take the directory.
        takes_value = bool(re.search(r'\b[A-Z]+\b', OPTION.sub('', column)))
        for option in OPTION.findall(column):
            found[option] = found.get(option, False) or takes_value
    return found


def literal(node):
    """The string a literal node holds, on 3.6 through current.

    `ast.Str` carries it on `.s` and `ast.Constant` on `.value`, and which
    of the two the parser produces has changed twice; asking for whichever
    the node has is stable across all of them.

    The two are checked in that order and never together.  A single
    `getattr(node, 'value', getattr(node, 's', None))` reads `.s` on every
    node, because Python evaluates the default before the lookup that would
    have made it unnecessary, and `.s` is deprecated from 3.12 and removed
    in 3.14.  On 3.12 that is a warning per node walked; on 3.14 it is an
    error.
    """
    if hasattr(node, 'value'):
        value = node.value
    else:
        value = getattr(node, 's', None)
    return value if isinstance(value, str) else None


def parsed(tool):
    return ast.parse(open(module(tool), encoding='utf-8').read())


def own_parser_options(tree):
    """The option strings a file hands to add_argument itself."""
    found = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        function = node.func
        if not (isinstance(function, ast.Attribute)
                and function.attr == 'add_argument'):
            continue
        for argument in node.args:
            text = literal(argument)
            if text and text.startswith('-'):
                found.add(text)
    return found


# What `common.build_parser` gives every tool that uses it, stated
# once here rather than derived.  The shared builder composes some of its
# options out of the caller's arguments, so nothing static can read them
# off it; writing the contract down means a change to the shared option
# set has to be made here as well, which is the point.
# --strict belongs to a tool that records gaps: it turns one into exit 5.
# A tool that records none must not offer it, so it is not in the set every
# tool shares.
STRICT = {'--strict', '--no-strict'}

SHARED = {
    '-o', '--output',
    '--timestamp',
    '--if-changed', '--no-if-changed',
    '--config', '--config-stop',
    '-f', '--force', '--no-force',
    '-n', '--dry-run', '--no-dry-run',
    '--json', '--no-json',
    '-r', '--redact', '--no-redact',
    '-v', '--verbose', '--no-verbose',
    '-t', '--terse', '--no-terse',
    '-q', '--quiet', '--no-quiet',
    '-d', '--debug', '--no-debug',
    '--color', '--no-color',
    '-h', '--help',
    '-V', '--version',
}


def literal_bool(node):
    """The boolean a keyword holds, on 3.6 through current."""
    if hasattr(node, 'value') and isinstance(getattr(node, 'value'), bool):
        return node.value
    return getattr(node, 'id', 'True') == 'True'


def option_name(node):
    """The option a `values` entry names.

    An entry is either the bare name or a (name, metavar) pair, since a
    value option may label itself: --rows takes N, not PATH.
    """
    if isinstance(node, ast.Tuple):
        return literal(node.elts[0])
    return literal(node)


def shared_call_arguments(tree, tool):
    """`flags_off`, `flags_on` and `values` as the tool names them."""
    for node in ast.walk(tree):
        # `common.run`, not any `.run`.  Matching the attribute alone bound
        # this to the `subprocess.run` inside a converting tool, which has
        # none of these keywords, so the tool read as taking no options of
        # its own and the mismatch was reported against the wrong thing.
        if not (isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == 'run'
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == 'common'):
            continue
        found = {'flags_off': [], 'flags_on': [], 'values': [],
                 'repeated': [], 'gaps': True}
        for keyword in node.keywords:
            if keyword.arg == 'gaps':
                found['gaps'] = literal_bool(keyword.value)
            elif keyword.arg in found:
                found[keyword.arg] = [option_name(e) for e in
                                      constant_elements(tree, keyword.value)]
        return found
    raise AssertionError('no common.run() call in ' + tool)


def constant_elements(tree, node):
    """The elements of a tuple given inline, or of the module-level
    constant it names.  A tool with a dozen options of its own names them
    once, at the top of the file, rather than inside the call."""
    if isinstance(node, ast.Name):
        for statement in tree.body:
            if (isinstance(statement, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == node.id
                            for t in statement.targets)):
                return statement.value.elts
        raise AssertionError('no module-level %s' % node.id)
    return node.elts


def accepted(tool):
    """Every option the tool's parser takes."""
    tree = parsed(tool)
    own = own_parser_options(tree)
    if own:
        return own

    named = shared_call_arguments(tree, tool)
    options = set(SHARED)
    if named['gaps']:
        options |= STRICT
    for name in named['flags_off'] + named['flags_on']:
        options.add('--' + name.replace('_', '-'))
        options.add('--no-' + name.replace('_', '-'))
    for name in named['values'] + named['repeated']:
        options.add('--' + name.replace('_', '-'))
    return options


@pytest.mark.parametrize('tool', NAMES)
def test_the_help_and_the_parser_name_the_same_options(tool):
    """D10's other half.  Undocumented options and documented ones that do
    not exist are the same defect, and the difference between two sets
    names whichever it is."""
    described = set(documented(tool))
    takes = accepted(tool)
    assert described == takes, (
        'documented but not accepted: %s; accepted but not documented: %s'
        % (sorted(described - takes), sorted(takes - described)))


@pytest.mark.parametrize('tool', NAMES)
def test_every_documented_option_is_accepted_by_the_running_tool(tool):
    """The set comparison above reads the source; this one reads the tool.
    Passing the whole documented option set in one invocation costs one
    process and fails with exit 2 if any single one is unrecognized."""
    arguments = []
    for option, takes_value in sorted(documented(tool).items()):
        arguments.append(option)
        if takes_value:
            arguments.append(VALUES.get(option, 'x'))
    code, out, err = run(tool, *(arguments + ['--help']))
    assert code == 0, err
    assert 'Usage:' in out


# --- a value option, and the three spellings it gets ------------------------

def test_a_value_option_gets_its_variable_and_its_key_from_one_entry():
    """`--sample-over`, xlsx-extract's newest option, named once.

    The shared builder derives the option, `XLSX_EXTRACT_SAMPLE_OVER` and the
    `sample_over` key from a single entry in `values`, which is the whole
    reason the family cannot document one spelling and accept another.  A
    tool that grew an option by hand would be missing two of the three and
    nothing else here would say which.
    """
    named = shared_call_arguments(parsed('xlsx-extract'), 'xlsx-extract')
    assert 'sample_over' in named['values'], named['values']
    described = documented('xlsx-extract')
    assert described.get('--sample-over') is True, sorted(described)


def test_the_environment_counterpart_reaches_the_option(tmpdir):
    """The variable, read back off the refusal a bad value earns.

    A threshold that is not a number is a usage error naming the option, and
    the option is named as the command line spells it whichever route the
    value arrived by -- which is what tells the caller where to go.
    """
    path = os.path.join(str(tmpdir), 'absent.xlsx')
    code, _, err = run('xlsx-extract', path,
                       env={'XLSX_EXTRACT_SAMPLE_OVER': 'lots'})
    assert code == 2, 'exit %d: %s' % (code, err)
    assert '--sample-over' in err, err


# --- the format version -----------------------------------------------------

def builds_its_manifest_with(tool, function):
    """Whether the tool's manifest comes from `common.<function>`."""
    for node in ast.walk(parsed(tool)):
        if not isinstance(node, ast.Assign):
            continue
        if 'manifest' not in [t.id for t in node.targets
                              if isinstance(t, ast.Name)]:
            continue
        call = node.value
        return (isinstance(call, ast.Call)
                and isinstance(call.func, ast.Attribute)
                and call.func.attr == function
                and isinstance(call.func.value, ast.Name)
                and call.func.value.id == 'common')
    raise AssertionError('no `manifest = ...` assignment in ' + tool)


@pytest.mark.parametrize('tool', NAMES)
def test_every_manifest_comes_from_the_shared_constructor(tool):
    """The four core keys are true by construction or they are true by six
    tools remembering, and the second is what let three of them stop writing
    `gaps` without anyone noticing.  A tool that assembles its own manifest
    fails here, by name."""
    assert builds_its_manifest_with(tool, 'manifest_core'), tool


@pytest.mark.parametrize('tool', NAMES)
def test_no_tool_spells_the_core_keys_itself(tool):
    """One number for the family, and one place that writes it.  A tool
    spelling its own literal is how six manifests come to disagree about
    what format they are."""
    source = open(module(tool), encoding='utf-8').read()
    for key in ('"format_version"', '"generator":'):
        assert key not in source, (tool, key)


def test_the_constructor_names_the_format_version_first():
    """A reader that stops after the opening object has already seen which
    format it is holding.  First rather than merely present, because a
    version found after the thing it governs is a version found too late."""
    from extract_for_ai import common

    class Nothing(object):
        def __iter__(self):
            return iter(())

    core = common.manifest_core('x-extract', '1.0.0', __file__, ('.py',),
                                Nothing(), 'body.md')
    assert list(core)[0] == 'format_version', list(core)
    assert list(core) == ['format_version', 'generator', 'source', 'gaps']


def test_the_constructor_omits_gaps_rather_than_inventing_an_empty_one():
    """An empty array says nothing was lost.  Absence says unknown.  A tool
    with no machinery must say the second."""
    from extract_for_ai import common

    core = common.manifest_core('x-extract', '1.0.0', __file__, ('.py',),
                                None, 'body.md')
    assert 'gaps' not in core


# --- no message names a directory that does not exist ----------------------

def test_no_tool_sends_the_reader_to_a_scripts_directory():
    """D8.  The wrappers live in `bin/`; `scripts/` has never existed, and
    the message a user meets when a library is missing is the one place
    they cannot check that for themselves."""
    offenders = []
    for name in sorted(os.listdir(SCRIPTS)):
        path = os.path.join(SCRIPTS, name)
        if not os.path.isfile(path):
            continue
        with open(path, encoding='utf-8', errors='replace') as handle:
            for number, line in enumerate(handle, 1):
                if 'scripts/' in line:
                    offenders.append('%s:%d: %s' % (name, number, line.strip()))
    assert offenders == [], '\n'.join(offenders)


# --- a converter that is needed and missing ---------------------------------

# The tool, and a legacy extension it can only read through LibreOffice.
CONVERTERS = (
    ('pptx-extract', '.ppt'),
    ('docx-extract', '.doc'),
    ('xlsx-extract', '.xls'),
)

ABSENT_CONVERTER = 'soffice-that-is-not-installed'


@pytest.mark.parametrize('tool,extension', CONVERTERS)
def test_a_converter_that_is_named_and_absent_exits_three(
        tool, extension, tmpdir):
    """D14.  Exit 3 is `a converter was needed and missing`, and until now
    nothing exercised it.

    The converter is stubbed by naming one that is not installed, which is
    the same condition as a machine without LibreOffice and needs no
    fixture the host has to cooperate with.  A real binary would make the
    case depend on what happens to be on the machine, which is what makes
    exit 3 hard to test in the first place.
    """
    path = os.path.join(str(tmpdir), 'legacy' + extension)
    with open(path, 'w') as handle:
        handle.write('not a document')

    code, _, err = run(tool, '--soffice', ABSENT_CONVERTER, path)
    assert code == 3, 'exit %d: %s' % (code, err)
    assert ABSENT_CONVERTER in err, err


@pytest.mark.parametrize('tool,extension', CONVERTERS)
def test_a_missing_converter_is_not_reported_as_a_general_failure(
        tool, extension, tmpdir):
    """The distinction exit 3 exists to make.  A caller that reads exit 1
    goes looking for a defect in the document; one that reads exit 3
    installs LibreOffice, and only one of those is the right move."""
    path = os.path.join(str(tmpdir), 'legacy' + extension)
    with open(path, 'w') as handle:
        handle.write('not a document')
    assert run(tool, '--soffice', ABSENT_CONVERTER, path)[0] != 1
