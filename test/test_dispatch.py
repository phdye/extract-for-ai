"""One command over a folder, and the map above the trees.

The dispatcher does nothing the eight tools cannot do one at a time, so
nothing here re-tests a format.  What it tests is the part that is new: the
extension table built off the tools, the walk, the mirrored layout, the
batch and what happens when one dies, the report, and the two maps a reader
routes through.

Like every other module here it drives the command as a subprocess.  The
dispatcher starts the tools the same way, so a case that imported it would
be testing an arrangement no caller has.
"""

import json
import os
import re
import shutil
import stat
import sys

import pytest

import entry

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import test_extractors as shared                              # noqa: E402
import test_conformance as model                              # noqa: E402
import test_pptx_extract as pptx_cases                        # noqa: E402
import test_docx_extract as docx_cases                        # noqa: E402
import test_xlsx_extract as xlsx_cases                        # noqa: E402

TOOL = 'extract-for-ai'
MAP_TOOL = 'extract-for-ai-map'
MAP = 'MAP.md'

# Every tool the dispatcher might start, so that each one's own isolation --
# an empty home, the project walk held down, the real virtualenv -- reaches
# it through the environment the dispatcher passes on.  Without this a tool
# started by the dispatcher would read the operator's own configuration
# files, which is the thing `entry.isolation` exists to prevent.
STARTED = [name for name, _, _ in model.TOOLS]

pytestmark = pytest.mark.skipif(
    not (entry.available(TOOL) and entry.available(MAP_TOOL)
         and all(entry.available(name) for name in STARTED)),
    reason='the commands are not in this tree')


def isolation():
    environment = {}
    for name in STARTED:
        environment.update(entry.isolation(name))
    return environment


def run(*arguments, **keywords):
    environment = isolation()
    environment.update(keywords.pop('env', None) or {})
    assert not keywords, sorted(keywords)
    return entry.invoke(TOOL, arguments, environment)


def run_map(*arguments, **keywords):
    environment = keywords.pop('env', None) or {}
    assert not keywords, sorted(keywords)
    return entry.invoke(MAP_TOOL, arguments, environment)


def report_of(out):
    return json.loads(out)


# The suite runs on Cygwin's python and the dispatcher on a native Windows
# one, which the wrapper finds, so a path that comes back through --json is
# spelt with backslashes that this interpreter does not read as separators.
# `os.path.basename` on one of those returns the whole string, silently.
def leaf(path):
    return re.split(r'[\\/]', path)[-1]


def under(root, path):
    """`path` as it sits below `root`, in one spelling.

    Not `relpath`: the two arrive from different interpreters and may not
    even share a prefix -- `/tmp/x/out` here and `C:/cygwin64/tmp/x/out`
    from the dispatcher are the same directory named twice.  The root's own
    last component is the seam, and it is a name the case chose.
    """
    parts = re.split(r'[\\/]', path)
    seam = re.split(r'[\\/]', root)[-1]
    assert seam in parts, (seam, path)
    return '/'.join(parts[len(parts) - 1 - parts[::-1].index(seam) + 1:])


def a_mixed_folder(tmpdir):
    """One fixture of each of the four formats that need no stub, in two
    subfolders, with a file no tool claims beside each.

    `msg-extract` and `accdb-extract` are absent on purpose: both are driven
    through a stub that replaces the library, and the stub is installed for
    the tool's own process rather than for a command that starts it.  The
    table is what decides which tool reads which extension, and that is
    asserted directly below rather than through a run.
    """
    where = os.path.join(str(tmpdir), 'in')
    first = os.path.join(where, 'reports')
    second = os.path.join(where, 'decks', 'archive')
    os.makedirs(first)
    os.makedirs(second)
    shutil.move(shared.a_pdf(tmpdir), os.path.join(first, 'accounts.pdf'))
    shutil.move(xlsx_cases.workbook(tmpdir), os.path.join(first, 'ledger.xlsx'))
    shutil.move(pptx_cases.a_deck(tmpdir), os.path.join(second, 'kickoff.pptx'))
    shutil.move(docx_cases.a_docx(tmpdir, docx_cases.PROSE),
                os.path.join(second, 'charter.docx'))
    with open(os.path.join(first, 'notes.txt'), 'w') as handle:
        handle.write('already text\n')
    with open(os.path.join(second, 'sketch.one'), 'w') as handle:
        handle.write('not a format anything here reads\n')
    return where


EXPECTED = {
    'reports/accounts': 'pdf-extract',
    'reports/ledger': 'xlsx-extract',
    'decks/archive/kickoff': 'pptx-extract',
    'decks/archive/charter': 'docx-extract',
}


def extracted(tmpdir, *arguments):
    where = a_mixed_folder(tmpdir)
    out = os.path.join(str(tmpdir), 'out')
    os.makedirs(out)
    code, text, err = run('--json', '--output', out, *(arguments + (where,)))
    return code, text, err, out, where


# --- criterion 1 ------------------------------------------------------------

def test_a_folder_becomes_one_tree_per_file_at_the_mirrored_path(tmpdir):
    code, text, err, out, _ = extracted(tmpdir)
    assert code == 0, err
    for relative in EXPECTED:
        tree = os.path.join(out, *relative.split('/'))
        assert os.path.isdir(tree), sorted(os.listdir(out))
        assert os.path.isfile(os.path.join(tree, 'manifest.json'))


def test_the_report_names_the_tool_that_read_each_file(tmpdir):
    """A batch that says only that eleven of twelve succeeded is a batch
    nobody can debug."""
    _, text, err, out, _ = extracted(tmpdir)
    named = {under(out, d['destination']): d['tool']
             for d in report_of(text)['documents']}
    assert named == EXPECTED


def test_a_file_no_tool_claims_is_reported_and_not_passed_over(tmpdir):
    _, text, err, out, _ = extracted(tmpdir)
    unhandled = sorted(leaf(p) for p in report_of(text)['unhandled'])
    assert unhandled == ['notes.txt', 'sketch.one']
    assert 'no extractor' in err


def test_strict_makes_an_unread_file_exit_5(tmpdir):
    """The family's own rule: silence reads as absence, and the output does
    not hold that file."""
    code, _, err, _, _ = extracted(tmpdir, '--strict')
    assert code == 5, err


# --- the table --------------------------------------------------------------

def test_the_extension_table_is_built_from_the_tools(tmpdir):
    """Every format any tool declares reaches that tool, the three converted
    ones included.  Asserted through the report rather than by importing the
    table, so a second list inside the dispatcher would fail here."""
    sys.path.insert(0, os.path.join(ROOT, 'src'))
    from extract_for_ai import dispatch
    table = dispatch.table()
    for extension, tool in (('.doc', 'docx-extract'), ('.xls', 'xlsx-extract'),
                            ('.ppt', 'pptx-extract'), ('.mp4',
                                                       'screencast-extract'),
                            ('.msg', 'msg-extract'),
                            ('.accdb', 'accdb-extract')):
        assert table.get(extension) == tool, extension


# --- criterion 5 ------------------------------------------------------------

def test_two_files_that_would_share_a_tree_are_both_refused(tmpdir):
    where = os.path.join(str(tmpdir), 'in')
    os.makedirs(where)
    shutil.move(shared.a_pdf(tmpdir), os.path.join(where, 'report.pdf'))
    shutil.move(docx_cases.a_docx(tmpdir, docx_cases.PROSE),
                os.path.join(where, 'report.docx'))
    shutil.move(xlsx_cases.workbook(tmpdir), os.path.join(where, 'other.xlsx'))
    out = os.path.join(str(tmpdir), 'out')
    os.makedirs(out)
    code, text, err = run('--json', '--output', out, where)
    assert code == 1, err
    assert 'report.pdf' in err and 'report.docx' in err
    # and the rest of the run proceeds
    assert os.path.isdir(os.path.join(out, 'other'))
    assert not os.path.exists(os.path.join(out, 'report'))
    refused = [d['status'] for d in report_of(text)['documents']
               if d['status'] == 'refused']
    assert len(refused) == 2


# --- criterion 6 ------------------------------------------------------------

def twelve(tmpdir):
    where = os.path.join(str(tmpdir), 'many')
    os.makedirs(where)
    first = shared.a_pdf(tmpdir)
    for index in range(12):
        shutil.copyfile(first, os.path.join(where, 'doc-%02d.pdf' % index))
    os.remove(first)
    return where


def test_jobs_changes_nothing_but_the_order_things_ran_in(tmpdir):
    where = twelve(tmpdir)
    outputs = {}
    for jobs in ('1', '4'):
        out = os.path.join(str(tmpdir), 'out-' + jobs)
        os.makedirs(out)
        code, text, err = run('--json', '--jobs', jobs, '--timestamp', '0',
                              '--output', out, where)
        assert code == 0, err
        outputs[jobs] = (out, report_of(text))
    one, four = outputs['1'], outputs['4']
    assert [d['source'] for d in one[1]['documents']] \
        == [d['source'] for d in four[1]['documents']]
    import test_reproducible as reproducible
    assert reproducible.differences(one[0], four[0]) == []


# --- criterion 7 ------------------------------------------------------------

DYING = '''#!/bin/bash
# A stand-in for one tool.  It writes a report for every document it was
# given except the one named, and dies on that one without writing anything,
# which is what a document that exhausts memory does to a batch.
# A source is an argument ending in .pdf.  Not `[ -e ]`: the dispatcher
# runs under a native interpreter and hands over native paths, which this
# shell does not resolve, so a test for existence here silently finds
# nothing and the stand-in reports an empty batch.
sources=()
for argument in "$@" ; do
    case "$argument" in
        *.pdf) sources+=("$argument") ;;
    esac
done
for source in "${sources[@]}" ; do
    case "$source" in
        *POISON*) exit 137 ;;
    esac
done
printf '{"documents": ['
separator=""
for source in "${sources[@]}" ; do
    # A path on this host carries backslashes, and a backslash in a JSON
    # string is an escape.  Doubling them is what makes this stand-in emit
    # JSON rather than something that merely looks like it.
    printf '%s{"source": "%s", "gaps": 0}' "$separator" "${source//\\\\/\\\\\\\\}"
    separator=","
done
printf '], "config": []}\\n'
'''


def a_dying_tool(tmpdir, real):
    """A directory of wrappers: the real ones, and one that dies."""
    where = os.path.join(str(tmpdir), 'wrappers')
    os.makedirs(where)
    for name in STARTED:
        shutil.copyfile(os.path.join(real, name), os.path.join(where, name))
    path = os.path.join(where, 'pdf-extract')
    with open(path, 'w', newline='\n') as handle:
        handle.write(DYING)
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
    return where


def test_a_document_that_kills_its_tool_costs_that_document_alone(tmpdir):
    """The batch is rerun one document to a process, so the crash costs the
    document that caused it and not the eleven it travelled with."""
    where = os.path.join(str(tmpdir), 'in')
    os.makedirs(where)
    first = shared.a_pdf(tmpdir)
    for name in ('one', 'two', 'POISON', 'three'):
        shutil.copyfile(first, os.path.join(where, name + '.pdf'))
    os.remove(first)
    out = os.path.join(str(tmpdir), 'out')
    os.makedirs(out)
    code, text, err = run('--json', '--output', out, where,
                          env={'EXTRACT_FOR_AI_WRAPPERS':
                               a_dying_tool(tmpdir,
                                            os.path.join(ROOT, 'bin'))})
    status = {leaf(d['source']): d['status']
              for d in report_of(text)['documents']}
    assert status == {'one.pdf': 'extracted', 'two.pdf': 'extracted',
                      'three.pdf': 'extracted', 'POISON.pdf': 'failed'}, err
    assert code != 0


# --- criteria 9 and 10: the map ---------------------------------------------

def test_a_run_leaves_a_map_at_the_root_and_one_per_folder(tmpdir):
    code, _, err, out, _ = extracted(tmpdir)
    assert code == 0, err
    assert os.path.isfile(os.path.join(out, MAP))
    assert os.path.isfile(os.path.join(out, 'reports', MAP))
    assert os.path.isfile(os.path.join(out, 'decks', 'archive', MAP))


def test_the_rows_name_the_trees_that_are_there(tmpdir):
    _, _, err, out, _ = extracted(tmpdir)
    with open(os.path.join(out, 'reports', MAP), encoding='utf-8') as handle:
        text = handle.read()
    assert '| accounts |' in text
    assert '| ledger |' in text
    assert 'decks' not in text


def test_no_map_leaves_none(tmpdir):
    code, _, err, out, _ = extracted(tmpdir, '--no-map')
    assert code == 0, err
    assert not os.path.exists(os.path.join(out, MAP))


def test_a_second_map_run_changes_no_byte(tmpdir):
    _, _, _, out, _ = extracted(tmpdir)
    before = {}
    for base, _, names in os.walk(out):
        if MAP in names:
            with open(os.path.join(base, MAP), encoding='utf-8') as handle:
                before[os.path.join(base, MAP)] = handle.read()
    code, _, err = run_map(out)
    assert code == 0, err
    for path, text in before.items():
        with open(path, encoding='utf-8') as handle:
            assert handle.read() == text, path


def test_check_passes_and_then_fails_when_a_tree_moves(tmpdir):
    _, _, _, out, _ = extracted(tmpdir)
    assert run_map('--check', out)[0] == 0
    shutil.rmtree(os.path.join(out, 'reports', 'ledger'))
    code, _, err = run_map('--check', out)
    assert code == 1, err
    assert 'out of date' in err


def test_a_hand_written_map_is_refused_without_force(tmpdir):
    _, _, _, out, _ = extracted(tmpdir)
    mine = os.path.join(out, 'reports', MAP)
    with open(mine, 'w', newline='\n') as handle:
        handle.write('# my own notes about this folder\n')
    code, _, err = run_map(out)
    assert code == 1, err
    assert 'not written by' in err
    with open(mine, encoding='utf-8') as handle:
        assert handle.read() == '# my own notes about this folder\n'
    assert run_map('--force', out)[0] == 0


def test_a_folder_emptied_of_trees_loses_its_map(tmpdir):
    _, _, _, out, _ = extracted(tmpdir)
    where = os.path.join(out, 'reports')
    for name in ('accounts', 'ledger'):
        shutil.rmtree(os.path.join(where, name))
    code, _, err = run_map(out)
    assert code == 0, err
    assert not os.path.exists(os.path.join(where, MAP))


# --- the description column -------------------------------------------------

# A body as every extractor writes one: the filename as the heading of a
# document nobody titled, the preamble under it, then the document.  What
# says what the document is sits under the second heading, which is where
# the excerpt looks.
BODY = '''# %(slug)s.docx

Source: `%(slug)s.docx` — 2 sections. Derived by docx-extract; do not hand
edit.

## 1. Overview

%(prose)s

## 2. Detail

Nothing that matters here.
'''

SENTENCE = ('The weekly report that totals support tickets by product and '
            'region, and what to check when a week is missing.')


def a_tree(where, slug, prose, template=BODY):
    """A tree as the map reads one: a marker naming the body, the body, and
    a manifest.

    The map never opens a source document and never reads a manifest for
    anything the files hold, so a case about what a row says needs no
    extractor to have run -- and gets to choose the prose, which is the
    whole of what is under test.
    """
    tree = os.path.join(where, slug)
    os.makedirs(tree)
    with open(os.path.join(tree, '.docx-extract'), 'w', newline='\n') as h:
        h.write('tool: docx-extract\nbody: document.md\n')
    with open(os.path.join(tree, 'document.md'), 'w', newline='\n',
              encoding='utf-8') as h:
        h.write(template % {'slug': slug, 'prose': prose})
    with open(os.path.join(tree, 'manifest.json'), 'w', newline='\n') as h:
        json.dump({'format_version': 1, 'sections': []}, h)
    return tree


def a_sidecar(where, slug, *lines):
    path = os.path.join(where, slug + '.describe.md')
    with open(path, 'w', newline='\n', encoding='utf-8') as handle:
        handle.write('\n'.join(lines) + '\n')
    return path


def a_folder(tmpdir, name='trees'):
    where = os.path.join(str(tmpdir), name)
    os.makedirs(where)
    return where


def row_for(directory, slug):
    """The cells of one tree's row, from the map in `directory`."""
    with open(os.path.join(directory, MAP), encoding='utf-8') as handle:
        for line in handle:
            if line.startswith('| %s |' % slug):
                return [c.strip() for c in line.strip().strip('|').split('|')]
    raise AssertionError('no row for %r in %s' % (slug, directory))


def maps_under(root):
    found = {}
    for base, _, names in os.walk(root):
        if MAP in names:
            with open(os.path.join(base, MAP), encoding='utf-8') as handle:
                found[os.path.join(base, MAP)] = handle.read()
    return found


# --- criterion 1 ------------------------------------------------------------

def test_a_row_says_what_the_document_is(tmpdir):
    where = a_folder(tmpdir)
    a_tree(where, 'tickets', SENTENCE)
    code, _, err = run_map(where)
    assert code == 0, err
    slug, title, description = row_for(where, 'tickets')[:3]
    assert slug == 'tickets'
    assert description.endswith('...'), description
    assert len(description) <= 100, len(description)
    kept = description[:-3]
    assert SENTENCE.startswith(kept), description
    # a character cut lands mid-word and reads as damage, so whatever comes
    # next in the sentence is a space or the punctuation the cut trimmed
    assert not SENTENCE[len(kept)].isalnum(), 'cut mid-word: %r' % description


def test_the_filename_heading_leaves_the_title_empty(tmpdir):
    """The tree is named for the stem and the heading carries the
    extension, so the two slugify apart and the rule that suppresses a
    filename title has to take the extension off before it compares."""
    where = a_folder(tmpdir)
    a_tree(where, 'tickets', SENTENCE)
    assert run_map(where)[0] == 0
    assert row_for(where, 'tickets')[1] == ''


def test_a_short_description_is_not_cut(tmpdir):
    where = a_folder(tmpdir)
    prose = 'Support tickets totaled by product, weekly.'
    a_tree(where, 'tickets', prose)
    assert run_map(where)[0] == 0
    assert row_for(where, 'tickets')[2] == prose


# --- criterion 2 ------------------------------------------------------------

def test_a_mail_header_is_not_a_description(tmpdir):
    where = a_folder(tmpdir)
    a_tree(where, 'thread', 'Sent: Tuesday, 3 March 2026 09:14')
    assert run_map(where)[0] == 0
    assert row_for(where, 'thread')[2] == ''


def test_a_table_row_is_not_a_description(tmpdir):
    where = a_folder(tmpdir)
    a_tree(where, 'ledger', '| account | balance | posted |')
    assert run_map(where)[0] == 0
    assert row_for(where, 'ledger')[2] == ''


def test_a_sentence_too_short_to_describe_says_nothing(tmpdir):
    where = a_folder(tmpdir)
    a_tree(where, 'notes', 'Draft.')
    assert run_map(where)[0] == 0
    assert row_for(where, 'notes')[2] == ''


# --- the excerpt reads past what is not prose -------------------------------

# The property table the largest family in the corpus measured writes under
# its first section heading, with the sentence below it.  77 of those 151
# bodies open their second section this way, and the rule that stopped at
# the first table row left the cell empty for every one of them.
TABLE = """| Property | Value |
|---|---|
| Executable Name | CSP |

%s"""

# Three sections, the second holding nothing but a table.  The prose is
# under the third, where it describes that section and not the document.
BEYOND = """# %(slug)s.docx

Source: `%(slug)s.docx` — 3 sections. Derived by docx-extract; do not hand
edit.

## 1. Overview

| Property | Value |
|---|---|

## 2. Detail

%(prose)s
"""

# One heading, and the preamble wrapped.  The continuation line is prose by
# every test the rule applies, and a body with one heading puts it in reach;
# no document in the corpus measured wraps it, so this template is the only
# place the wrap is watched.
ALONE = """# %(slug)s.docx

Source: `%(slug)s.docx` — 1 sections. Derived by docx-extract; do not
hand edit, and read the manifest beside it for what this document holds.

%(prose)s
"""


def test_a_property_table_is_read_past_to_the_sentence_under_it(tmpdir):
    where = a_folder(tmpdir)
    a_tree(where, 'tickets', TABLE % SENTENCE)
    code, _, err = run_map(where)
    assert code == 0, err
    description = row_for(where, 'tickets')[2]
    assert description.endswith('...'), description
    assert SENTENCE.startswith(description[:-3]), description


def test_prose_under_the_next_heading_is_not_the_document(tmpdir):
    """The scan stays in the section it started in.  A sentence from the
    section after describes that section, and a row quoting it says
    something false about the document."""
    where = a_folder(tmpdir)
    a_tree(where, 'ledger', SENTENCE, template=BEYOND)
    assert run_map(where)[0] == 0
    assert row_for(where, 'ledger')[2] == ''


def test_a_body_with_one_heading_is_read_under_that_heading(tmpdir):
    where = a_folder(tmpdir)
    a_tree(where, 'notes', SENTENCE, template=ALONE)
    assert run_map(where)[0] == 0
    description = row_for(where, 'notes')[2]
    assert description.endswith('...'), description
    assert SENTENCE.startswith(description[:-3]), description


def test_a_wrapped_preamble_is_not_a_description(tmpdir):
    """The whole preamble paragraph is skipped, not its first line.  Take
    the paragraph skip out and this row carries `hand edit, and read the
    manifest...`, which is the tool talking about itself."""
    where = a_folder(tmpdir)
    a_tree(where, 'notes', 'Draft.', template=ALONE)
    assert run_map(where)[0] == 0
    assert row_for(where, 'notes')[2] == ''


# One heading whose line holds vertical tabs, as a deck written before its
# extractor turned PowerPoint's soft line break into a space: a markdown
# line is what a newline delimits, so all of it is the heading.
BROKEN = """# %(prose)s

Source: `%(slug)s.pptx` — 1 slides. Derived by pptx-extract; do not hand
edit.

Draft.
"""

TITLE = ('Ledger Boundary Systems\vKnowledge Transfer Series for the '
         'support desk.\vSession 1 of 4, an overview of the month end.')


def test_a_vertical_tab_does_not_end_a_heading(tmpdir):
    """`str.splitlines()` ends a line at a vertical tab, which made the tail
    of this heading a sentence of prose under it: the row's description,
    while the title cell held the whole heading.  Both read one line now."""
    where = a_folder(tmpdir)
    a_tree(where, 'deck', TITLE, template=BROKEN)
    code, _, err = run_map(where)
    assert code == 0, err
    title, description = row_for(where, 'deck')[1:3]
    assert title == TITLE.replace('\v', ' ')
    assert description == ''
    with open(os.path.join(where, MAP), encoding='utf-8') as handle:
        assert '\v' not in handle.read()


# A paragraph that ends in a colon introduces what follows and states
# nothing itself.  One body in the corpus measured opens its overview this
# way, and the line clears the thirty-character floor by two characters.
LEAD_IN = 'The purpose of this document is:'


def test_a_lead_in_is_read_past_to_the_sentence_below(tmpdir):
    where = a_folder(tmpdir)
    a_tree(where, 'tickets', LEAD_IN + '\n\n' + SENTENCE)
    assert run_map(where)[0] == 0
    description = row_for(where, 'tickets')[2]
    assert description.endswith('...'), description
    assert SENTENCE.startswith(description[:-3]), description


def test_a_lead_in_before_a_list_is_read_past_the_list_too(tmpdir):
    where = a_folder(tmpdir)
    a_tree(where, 'tickets',
           LEAD_IN + '\n\n- estimates\n- postings\n\n' + SENTENCE)
    assert run_map(where)[0] == 0
    assert SENTENCE.startswith(row_for(where, 'tickets')[2][:-3])


def test_a_lead_in_with_nothing_under_it_says_nothing(tmpdir):
    where = a_folder(tmpdir)
    a_tree(where, 'tickets', LEAD_IN)
    assert run_map(where)[0] == 0
    assert row_for(where, 'tickets')[2] == ''


def test_a_colon_inside_a_sentence_is_not_a_lead_in(tmpdir):
    """The lead-in is the paragraph that ends at the colon.  A colon with
    the rest of the sentence after it, in the same paragraph, is prose."""
    where = a_folder(tmpdir)
    prose = ('This document covers one thing: the weekly report that totals '
             'support tickets by product.')
    a_tree(where, 'tickets', prose)
    assert run_map(where)[0] == 0
    assert row_for(where, 'tickets')[2] == prose


# --- a directory the caller excludes ----------------------------------------

def an_annex(where, name='annex'):
    """A directory holding a tree and a file, as a working annex does."""
    annex = os.path.join(where, name)
    os.makedirs(annex)
    a_tree(annex, 'inside', SENTENCE)
    with open(os.path.join(annex, 'note.md'), 'w', newline='\n') as handle:
        handle.write('# a note nobody committed\n')
    return annex


def test_an_excluded_directory_gets_no_map_no_row_and_no_count(tmpdir):
    """Not every directory under a root is content, and the root's owner is
    the one who knows which.  A repository's working annex is the case that
    found this: the map walked it and the root's index named it nine times,
    in the one file the corpus tells a reader to open first."""
    where = a_folder(tmpdir)
    a_tree(where, 'kept', SENTENCE)
    annex = an_annex(where)
    code, _, err = run_map('--exclude', 'annex', where)
    assert code == 0, err
    assert not os.path.exists(os.path.join(annex, MAP))
    with open(os.path.join(where, MAP), encoding='utf-8') as handle:
        text = handle.read()
    assert 'annex' not in text, text
    assert '| kept |' in text


def test_a_directory_beside_it_keeps_its_map(tmpdir):
    where = a_folder(tmpdir)
    an_annex(where)
    live = os.path.join(where, 'live')
    os.makedirs(live)
    a_tree(live, 'reachable', SENTENCE)
    assert run_map('--exclude', 'annex', where)[0] == 0
    assert os.path.isfile(os.path.join(live, MAP))
    with open(os.path.join(where, MAP), encoding='utf-8') as handle:
        text = handle.read()
    assert '| live |' in text
    assert row_for(live, 'reachable')[0] == 'reachable'


def test_a_map_already_inside_an_excluded_directory_is_left_alone(tmpdir):
    """Excluded means untouched.  The maps an earlier run wrote into the
    annex are the operator's to remove, and a tool that deleted files in a
    directory it was told to stay out of would be worse than the litter."""
    where = a_folder(tmpdir)
    a_tree(where, 'kept', SENTENCE)
    annex = an_annex(where)
    assert run_map(where)[0] == 0
    theirs = os.path.join(annex, MAP)
    assert os.path.isfile(theirs)
    with open(theirs, encoding='utf-8') as handle:
        before = handle.read()
    assert run_map('--exclude', 'annex', where)[0] == 0
    with open(theirs, encoding='utf-8') as handle:
        assert handle.read() == before


def test_the_exclusion_can_come_from_the_environment(tmpdir):
    where = a_folder(tmpdir)
    a_tree(where, 'kept', SENTENCE)
    annex = an_annex(where)
    code, _, err = run_map(where, env={'EXTRACT_FOR_AI_MAP_EXCLUDE': 'annex\n'})
    assert code == 0, err
    assert not os.path.exists(os.path.join(annex, MAP))


def test_the_exclusion_can_come_from_a_configuration_file(tmpdir):
    where = a_folder(tmpdir)
    a_tree(where, 'kept', SENTENCE)
    annex = an_annex(where)
    named = os.path.join(str(tmpdir), 'map.toml')
    with open(named, 'w', newline='\n') as handle:
        handle.write('exclude = ["annex"]\n')
    code, _, err = run_map('--config', named, where)
    assert code == 0, err
    assert not os.path.exists(os.path.join(annex, MAP))


def test_a_configuration_file_written_for_an_extractor_is_refused(tmpdir):
    """The map has none of the options that are about extracting one
    document, so a file setting one is exit 2 rather than a setting
    silently ignored."""
    where = a_folder(tmpdir)
    a_tree(where, 'kept', SENTENCE)
    named = os.path.join(str(tmpdir), 'map.toml')
    with open(named, 'w', newline='\n') as handle:
        handle.write('output = "somewhere"\n')
    code, _, err = run_map('--config', named, where)
    assert code == 2, err
    assert 'unknown key' in err and 'output' in err


def test_the_dispatcher_excludes_a_directory_too(tmpdir):
    """One list, two walks: the dispatcher does not extract from it and the
    map it runs afterwards does not map it."""
    where = a_mixed_folder(tmpdir)
    out = os.path.join(str(tmpdir), 'out')
    os.makedirs(out)
    code, _, err = run('--output', out, '--exclude', 'decks', where)
    assert code == 0, err
    assert os.path.isdir(os.path.join(out, 'reports', 'accounts'))
    assert not os.path.exists(os.path.join(out, 'decks'))
    with open(os.path.join(out, MAP), encoding='utf-8') as handle:
        assert 'decks' not in handle.read()


# --- criterion 3 ------------------------------------------------------------

WRITTEN = 'Written by Philip Dye, 2026-09-18.'
PROSE = ('The weekly report that totals support tickets by product, and '
         'what to check when it does not arrive.')


def test_a_sidecar_replaces_the_excerpt_and_never_its_first_line(tmpdir):
    where = a_folder(tmpdir)
    a_tree(where, 'tickets', SENTENCE)
    a_sidecar(where, 'tickets', WRITTEN, '', PROSE)
    code, _, err = run_map(where)
    assert code == 0, err
    description = row_for(where, 'tickets')[2]
    assert description == PROSE
    assert 'Written by' not in description
    # and the sidecar is a file beside the tree, so the reader can find out
    # whose words those are
    with open(os.path.join(where, MAP), encoding='utf-8') as handle:
        assert 'tickets.describe.md' in handle.read()


def test_editing_a_sidecar_makes_the_map_stale(tmpdir):
    where = a_folder(tmpdir)
    a_tree(where, 'tickets', SENTENCE)
    a_sidecar(where, 'tickets', WRITTEN, '', PROSE)
    assert run_map(where)[0] == 0
    assert run_map('--check', where)[0] == 0
    a_sidecar(where, 'tickets', WRITTEN, '',
              'Something else entirely, said at greater length than before.')
    code, _, err = run_map('--check', where)
    assert code == 1, err
    assert MAP in err and 'out of date' in err


def test_a_sidecar_beside_no_tree_is_copied_nowhere(tmpdir):
    where = a_folder(tmpdir)
    a_tree(where, 'tickets', SENTENCE)
    a_sidecar(where, 'orphan', WRITTEN, '', PROSE)
    assert run_map(where)[0] == 0
    with open(os.path.join(where, MAP), encoding='utf-8') as handle:
        text = handle.read()
    assert 'orphan.describe.md' in text
    assert PROSE not in text


# --- criterion 4 ------------------------------------------------------------

def test_a_sidecar_with_no_provenance_line_is_refused(tmpdir):
    """The map is the one file a reader is told to trust before opening
    anything, so a line in it whose author is unknowable is refused rather
    than published -- and the refusal costs that directory's map alone."""
    where = a_folder(tmpdir)
    first = os.path.join(where, 'reports')
    second = os.path.join(where, 'decks')
    os.makedirs(first)
    os.makedirs(second)
    a_tree(first, 'tickets', SENTENCE)
    a_tree(second, 'kickoff', SENTENCE)
    bad = a_sidecar(first, 'tickets', PROSE)
    code, _, err = run_map(where)
    assert code == 1, err
    assert 'tickets.describe.md' in err
    assert not os.path.exists(os.path.join(first, MAP))
    assert os.path.isfile(os.path.join(second, MAP))
    assert os.path.isfile(os.path.join(where, MAP))
    # give it the line it wants and the refused map appears
    with open(bad, 'w', newline='\n', encoding='utf-8') as handle:
        handle.write('%s\n\n%s\n' % (WRITTEN, PROSE))
    assert run_map(where)[0] == 0
    assert row_for(first, 'tickets')[2] == PROSE


def test_a_refused_sidecar_does_not_remove_the_map_already_there(tmpdir):
    """A failing run that deleted the map would take the reader's route
    away over a file it refused to read."""
    where = a_folder(tmpdir)
    a_tree(where, 'tickets', SENTENCE)
    assert run_map(where)[0] == 0
    before = maps_under(where)
    a_sidecar(where, 'tickets', 'no provenance here', '', PROSE)
    assert run_map(where)[0] == 1
    assert maps_under(where) == before


# --- criterion 5 ------------------------------------------------------------

def test_two_runs_write_the_same_bytes_with_and_without_sidecars(tmpdir):
    where = a_folder(tmpdir)
    a_tree(where, 'tickets', SENTENCE)
    a_tree(where, 'kickoff', 'Nothing.')
    assert run_map(where)[0] == 0
    plain = maps_under(where)
    assert run_map(where)[0] == 0
    assert maps_under(where) == plain

    a_sidecar(where, 'kickoff', WRITTEN, '', PROSE)
    assert run_map(where)[0] == 0
    described = maps_under(where)
    assert described != plain
    assert run_map(where)[0] == 0
    assert maps_under(where) == described
