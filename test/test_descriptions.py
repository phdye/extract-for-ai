"""The description record, the context bundle and the OCR evidence file,
in `extract_for_ai.common`, against their bar.

Imported rather than driven, for the reason `test_gaps.py` gives: these
are the shared half, written for every tool that carries pictures, and a
failure that names the function beats one that names whichever tool
noticed.

The bar:

  The record.  A run writes it never attempted, with every field a
  describer fills present and null, so a reader can tell "not yet" from a
  field nobody defined.

  The bundle.  Written under `context/`, named for the asset, and named
  back by the record with its digest, so a description can be traced to
  what its writer was shown.

  What is owed.  Every record not written, lowest coverage first, and an
  asset nobody measured before one that was.
"""

import hashlib
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

from extract_for_ai import common                             # noqa: E402

FILLED_BY_A_DESCRIBER = ("text", "writer", "written", "model", "kind",
                         "transcribed_text", "entities", "relationships",
                         "data", "summary")


def test_a_record_starts_never_attempted_with_every_field_present():
    record = common.description_record("001-frame.png")
    assert record["asset"] == "001-frame.png"
    assert record["state"] == "never_attempted"
    for field in FILLED_BY_A_DESCRIBER:
        assert field in record and record[field] is None
    assert record["context"] is None


def test_a_bundle_is_written_under_context_and_named_by_the_record(tmpdir):
    tree = str(tmpdir)
    bundle = {"asset": "003-fig-01.png", "labels": ["Ingest"]}
    pointer = common.write_context(tree, "003-fig-01.png", bundle)
    path = os.path.join(tree, pointer["path"])
    assert pointer["path"] == "context/003-fig-01.json"
    with open(path, "rb") as handle:
        raw = handle.read()
    assert json.loads(raw.decode("utf-8")) == bundle
    assert pointer["sha256"] == hashlib.sha256(raw).hexdigest()
    record = common.description_record("003-fig-01.png", pointer)
    assert record["context"] == pointer


def test_evidence_is_written_under_ocr(tmpdir):
    tree = str(tmpdir)
    path = common.write_evidence(tree, "screen-004", {"lines": []})
    assert path == "ocr/screen-004.json"
    with open(os.path.join(tree, path), encoding="utf-8") as handle:
        assert json.load(handle) == {"lines": []}


@pytest.mark.parametrize("name", ["../escape", "a/b", "", ".."])
def test_a_name_that_is_not_one_file_is_refused(tmpdir, name):
    with pytest.raises(ValueError):
        common.write_evidence(str(tmpdir), name, {})
    with pytest.raises(ValueError):
        common.write_context(str(tmpdir), name, {})


def test_what_is_owed_is_every_unwritten_record_least_covered_first():
    records = {
        "a": dict(common.description_record("a.png"), state="written"),
        "b": common.description_record("b.png"),
        "c": dict(common.description_record("c.png"), state="failed"),
        "d": common.description_record("d.png"),
        "e": common.description_record("e.png"),
    }
    coverage = {"b": 0.9, "c": 0.1, "d": None, "a": 0.0}
    assert common.descriptions_owed(records, coverage) == ["d", "e", "c",
                                                           "b"]


def test_nothing_is_owed_by_an_empty_tree():
    assert common.descriptions_owed({}, {}) == []
