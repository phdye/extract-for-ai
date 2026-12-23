"""The design documents, held to the shape they claim.

Prose rots quietly. A document that stops matching the tree it describes
looks exactly like one that still matches, which is why the claims worth
keeping get a check rather than a review.

Four of them here, and each is deliberately shallow: presence, structure,
one rule about what a committed document may name, and the index agreeing
with its own directory. None of this reads
the prose or judges it. The failure these guard against is not a badly
written document; it is a document that vanished, lost its ending, or picked
up a reference to something no reader outside this machine can follow.

The per-tool documents joined the required set in Phase 14, after the
PowerPoint extractor was renamed, so that none of them was authored against a
name about to change.
"""

import os
import re
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESIGN = os.path.join(ROOT, 'doc', 'design')

# The whole set.  A format adds one line here and then has to write the
# document; the seventh, screencast, did on 2026-09-15.
REQUIRED = ('Architecture.md', 'Requirements.md', 'Verification-Plan.md',
            'Tree-Format.md', 'Command-Line.md',
            'tool/pdf.md', 'tool/docx.md', 'tool/pptx.md',
            'tool/xlsx.md', 'tool/msg.md', 'tool/accdb.md',
            'tool/screencast.md')



def documents(including_records=False):
    """The design documents.

    Records are excluded by default, and they are a different artifact from
    a specification rather than a smaller one. A specification describes the
    present and is amended as the present changes, so the gap between what
    it claims and what anything checks is a live fact worth stating. A
    record settles one question at one moment and is never amended; it has
    no such gap, and a section inviting one would be answered once and then
    be wrong forever.
    """
    found = []
    for base, _, names in os.walk(DESIGN):
        if not including_records and os.path.basename(base) == 'decisions':
            continue
        for name in sorted(names):
            if name.endswith('.md'):
                found.append(os.path.join(base, name))
    return sorted(found)


def read(path):
    with open(path, encoding='utf-8') as handle:
        return handle.read()


pytestmark = pytest.mark.skipif(
    not os.path.isdir(DESIGN), reason='the design documents are not in this tree')


@pytest.mark.parametrize('name', REQUIRED)
def test_the_document_is_there(name):
    assert os.path.exists(os.path.join(DESIGN, name))


def test_every_document_says_what_it_does_not_verify():
    """A document with nothing unverified says so in those words. The
    section exists so that the gap between what a document claims and what
    anything checks is written down by the person best placed to know it,
    rather than discovered later by somebody who trusted the document."""
    missing = [os.path.relpath(p, ROOT) for p in documents()
               if '\n## Not verified\n' not in read(p)]
    assert missing == []


def path_like(line):
    """Every token in a line that could be a path into this repository."""
    for token in re.findall(r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+', line):
        yield token.strip('`.,;:)')


def ignored(tokens):
    """Which of these git refuses to track.  Asked of git rather than
    compared against a name written here, because a module that spells the
    name it forbids is a module that has to evade its own check -- this one
    built the string by concatenation for a fortnight to do exactly that."""
    # `check-ignore` takes paths relative to the repository and dies, whole,
    # on the first one that is not: a single token beginning with a slash
    # made it exit 128 and this module skip itself, so the gate had not run
    # on this host since it was written.  A token git cannot be asked about
    # is not a path any document meant, so it is dropped rather than sent.
    tokens = {token for token in tokens
              if not token.startswith(('/', '~', '-'))}
    if not tokens:
        return set()
    process = subprocess.Popen(
        ['git', '-C', ROOT, 'check-ignore', '--stdin'],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL)
    out, _ = process.communicate('\n'.join(sorted(tokens)).encode('utf-8'))
    # 0 means some were ignored, 1 means none were, 128 means no repository.
    if process.returncode not in (0, 1):
        pytest.skip('git cannot answer here: exit %d' % process.returncode)
    return set(out.decode('utf-8', 'replace').split())


def test_no_document_names_a_path_git_refuses_to_track():
    """Committed files do not reference the untracked working notes. A
    reader outside this machine cannot follow such a path, and a design
    document is written for exactly that reader.

    The rule is stated as "a path git ignores" rather than as a name,
    because the name is the thing this file may not contain."""
    offenders = []
    for path in documents(including_records=True):
        lines = read(path).splitlines()
        tokens = set()
        for line in lines:
            tokens.update(path_like(line))
        refused = ignored(tokens)
        if not refused:
            continue
        for number, line in enumerate(lines, 1):
            if any(token in refused for token in path_like(line)):
                offenders.append('%s:%d: %s'
                                 % (os.path.relpath(path, ROOT), number,
                                    line.strip()))
    assert offenders == []


def test_the_decision_records_and_the_index_agree():
    """One entry per record and one record per entry. An index that has
    drifted from its directory is worse than no index, because it is
    consulted and believed."""
    where = os.path.join(DESIGN, 'decisions')
    if not os.path.isdir(where):
        pytest.skip('no decision records yet')

    records = sorted(name for name in os.listdir(where)
                     if re.match(r'^\d{4}-.*\.md$', name))
    index = read(os.path.join(where, 'index.md'))
    listed = sorted(re.findall(r'\((\d{4}-[^)]*\.md)\)', index))

    assert records == listed, (
        'on disk but not indexed: %s; indexed but not on disk: %s'
        % (sorted(set(records) - set(listed)),
           sorted(set(listed) - set(records))))
