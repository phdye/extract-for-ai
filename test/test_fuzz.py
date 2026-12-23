"""Malformed documents, and what the tools may do about them.

All six read binary files supplied by whoever sent them, which is the case
where a silent wrong answer costs the most.  The bar is deliberately narrow
and is about behaviour rather than content: whatever the file turns out to
be, the tool exits 0, 1 or 4, says something on stderr if it failed, and
does not leave a traceback for a user to read.

    0   it managed
    1   it could not, and said so
    4   the document would not parse

Anything else is a defect.  A traceback is a defect whatever the code beside
it, because the contract is that a document is data and never a cause of a
crash report.

The corpus is generated rather than committed: a mutation seeded from a
fixed number is reproducible, reviewable in the diff that changes it, and
does not put a few hundred kilobytes of broken binaries in the history.  A
case that fails names its seed, which is enough to rebuild the exact file.
"""

import io
import os
import random
import sys

import pytest

import entry

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import test_extractors as shared                              # noqa: E402
import test_docx_extract as docx_cases                        # noqa: E402
import test_pptx_extract as pptx_cases                        # noqa: E402
import test_xlsx_extract as xlsx_cases                        # noqa: E402

ALLOWED = (0, 1, 4)
SEEDS = range(8)


def seed_documents(tmpdir):
    """One valid document per native format.  The legacy formats are left
    out on purpose: those route through LibreOffice, whose own exit code is
    3, and this bar is about what the tools do rather than what a converter
    does with a file nobody can read."""
    return {
        'pdf-extract': ('.pdf', shared.a_pdf(tmpdir)),
        'pptx-extract': ('.pptx', pptx_cases.a_deck(tmpdir)),
        'docx-extract': ('.docx', docx_cases.a_docx(tmpdir, docx_cases.PROSE)),
        'xlsx-extract': ('.xlsx', xlsx_cases.workbook(tmpdir)),
    }


def mutate(data, seed):
    """Three mutations, each a thing that happens to real files: a truncated
    download, a corrupted byte range, and a header that survives a body that
    did not."""
    random = _Random(seed)
    kind = seed % 3
    if kind == 0:
        return data[:max(1, len(data) * random.percent() // 100)]
    if kind == 1:
        out = bytearray(data)
        for _ in range(max(1, len(out) // 200)):
            out[random.index(len(out))] = random.byte()
        return bytes(out)
    head = data[:min(len(data), 64)]
    return head + bytes(random.byte() for _ in range(256))


class _Random(object):
    """A generator pinned to its seed, so a failure is rebuildable from the
    number the case prints."""

    def __init__(self, seed):
        self.source = random.Random(seed * 7919 + 13)

    def percent(self):
        return self.source.randint(1, 90)

    def index(self, size):
        return self.source.randrange(size)

    def byte(self):
        return self.source.randrange(256)


TOOLS = ('docx-extract', 'pdf-extract', 'pptx-extract', 'xlsx-extract')
CASES = [(tool, seed) for tool in TOOLS for seed in SEEDS]


@pytest.mark.parametrize('tool,seed', CASES)
def test_a_malformed_document_is_refused_rather_than_survived(
        tool, seed, tmpdir):
    extension, valid = seed_documents(tmpdir)[tool]
    with io.open(valid, 'rb') as handle:
        data = handle.read()

    broken = os.path.join(str(tmpdir), 'fuzz-%d%s' % (seed, extension))
    with io.open(broken, 'wb') as handle:
        handle.write(mutate(data, seed))

    code, out, err = shared.run(tool, '--output', str(tmpdir), broken)
    assert code in ALLOWED, (
        'seed %d: %s exited %d\nstdout: %s\nstderr: %s'
        % (seed, tool, code, out[-2000:], err[-2000:]))
    assert 'Traceback (most recent call last)' not in err, (
        'seed %d: %s left a traceback' % (seed, tool))
    if code != 0:
        assert err.strip(), 'seed %d: %s failed silently' % (seed, tool)
