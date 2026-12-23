"""The shared reader's pure half, reached directly.

`extract_for_ai.reading` has two halves.  One runs Tesseract on pixels and
is certified through `screencast-extract` and `pdf-extract`, which are the
only callers.  The other takes values and returns values -- Tesseract's TSV
as text, a grey image as bytes, a width and a height -- and is imported
here the way `test_recording.py` imports the screencast rules, so each rule
is held to its contract by calling it.

The TSV comes from a program reading somebody else's screen, so the parser
is driven with arbitrary text and must not raise.
"""

import os
import sys

import pytest
from hypothesis import given, settings, strategies as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

from extract_for_ai import reading as rd                      # noqa: E402

HEADER = ("level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\t"
          "left\ttop\twidth\theight\tconf\ttext")


def row(level, block, par, line, word, left, top, width, height, conf, text):
    return "\t".join(str(v) for v in (level, 1, block, par, line, word, left,
                                      top, width, height, conf, text))


def tsv(*rows):
    return "\n".join((HEADER,) + rows) + "\n"


# --- the TSV ----------------------------------------------------------------

def test_words_come_back_with_boxes_and_confidence():
    text = tsv(row(1, 0, 0, 0, 0, 0, 0, 800, 600, -1, ""),
               row(4, 1, 1, 1, 0, 10, 20, 300, 30, -1, ""),
               row(5, 1, 1, 1, 1, 10, 20, 100, 30, 91.5, "Total"),
               row(5, 1, 1, 1, 2, 120, 20, 80, 30, 45.0, "due"))
    words = rd.parse_tsv(text)
    assert [w["text"] for w in words] == ["Total", "due"]
    assert words[0]["box"] == (10, 20, 110, 50)
    assert words[0]["confidence"] == 91.5
    assert words[0]["line"] == words[1]["line"]


def test_boxes_are_returned_in_source_pixels():
    """The reader enlarges a region before Tesseract sees it, and crops it
    out of a frame first.  A box in the enlarged crop's pixels points at
    nothing a later reader has."""
    text = tsv(row(5, 1, 1, 1, 1, 40, 60, 100, 20, 90, "Post"))
    word = rd.parse_tsv(text, scale=2, origin=(300, 400))[0]
    assert word["box"] == (320, 430, 370, 440)


def test_empty_words_and_unrecognized_rows_are_dropped():
    text = tsv(row(5, 1, 1, 1, 1, 0, 0, 10, 10, -1, ""),
               row(5, 1, 1, 1, 2, 0, 0, 10, 10, 50, "   "),
               "5\tnot\ta\trow",
               row(5, 1, 1, 1, 3, 0, 0, 10, 10, 50, "kept"))
    assert [w["text"] for w in rd.parse_tsv(text)] == ["kept"]


@settings(max_examples=300)
@given(st.text())
def test_any_text_parses_without_raising(text):
    for word in rd.parse_tsv(text):
        assert word["text"].strip()
        left, top, right, bottom = word["box"]
        assert right >= left and bottom >= top


def test_lines_keep_tesseracts_reading_order():
    """Two columns, read column by column.  Sorted by height they would be
    interleaved into sentences neither column contains."""
    text = tsv(row(5, 1, 1, 1, 1, 10, 10, 50, 20, 95, "Left"),
               row(5, 1, 1, 2, 1, 10, 40, 50, 20, 95, "column"),
               row(5, 2, 1, 1, 1, 300, 10, 50, 20, 60, "hello"),
               row(5, 2, 1, 1, 2, 360, 10, 50, 20, 80, "world"))
    lines = rd.lines_of(rd.parse_tsv(text))
    assert [l["text"] for l in lines] == ["Left", "column", "hello world"]
    assert lines[2]["box"] == (300, 10, 410, 30)
    # Weighted by length: five characters at 60, five at 80.
    assert lines[2]["confidence"] == 70.0


def test_text_breaks_where_tesseract_starts_a_paragraph():
    text = tsv(row(5, 1, 1, 1, 1, 10, 10, 50, 20, 95, "Title"),
               row(5, 2, 1, 1, 1, 10, 60, 50, 20, 95, "First"),
               row(5, 2, 1, 2, 1, 10, 90, 50, 20, 95, "Second"),
               row(5, 2, 2, 1, 1, 10, 140, 50, 20, 95, "Next"))
    assert rd.text_of(rd.parse_tsv(text)) == \
        "Title\n\nFirst\nSecond\n\nNext"
    assert rd.text_of([]) == ""


def test_confidence_is_weighted_by_length_and_absent_without_words():
    words = [{"text": "a", "confidence": 10.0},
             {"text": "abcd", "confidence": 60.0}]
    assert rd.mean_confidence(words) == 50.0
    assert rd.mean_confidence([]) is None


# --- ink coverage -----------------------------------------------------------

def image(width, height, ink=()):
    """White bytes with black rectangles."""
    pixels = bytearray([255] * (width * height))
    for left, top, right, bottom in ink:
        for y in range(top, bottom):
            for x in range(left, right):
                pixels[y * width + x] = 0
    return bytes(pixels)


def test_a_region_with_no_ink_has_no_coverage():
    """Neither read nor unread: there was nothing to read."""
    assert rd.ink_coverage(image(20, 10), 20, 10, []) is None


def test_ink_inside_the_boxes_is_the_share_covered():
    pixels = image(20, 10, ink=[(0, 0, 10, 2), (0, 5, 10, 7)])
    assert rd.ink_coverage(pixels, 20, 10, []) == 0.0
    assert rd.ink_coverage(pixels, 20, 10, [(0, 0, 10, 2)]) == 0.5
    assert rd.ink_coverage(pixels, 20, 10, [(0, 0, 20, 10)]) == 1.0


def test_the_background_is_whatever_most_of_the_region_is():
    """A dark theme is light ink on dark ground, not a page of ink."""
    width, height = 20, 10
    pixels = bytearray([30] * (width * height))
    for x in range(10):
        pixels[x] = 220
    assert rd.ink_coverage(bytes(pixels), width, height,
                           [(0, 0, 10, 1)]) == 1.0


def test_boxes_outside_the_region_are_clipped():
    pixels = image(10, 10, ink=[(8, 8, 10, 10)])
    assert rd.ink_coverage(pixels, 10, 10, [(5, 5, 50, 50)]) == 1.0
    assert rd.ink_coverage(pixels, 10, 10, [(-20, -20, 2, 2)]) == 0.0


def test_a_short_buffer_is_refused():
    with pytest.raises(ValueError):
        rd.ink_coverage(b"\x00" * 10, 5, 5, [])


BOXES = st.lists(st.tuples(st.integers(-5, 30), st.integers(-5, 30),
                           st.integers(-5, 30), st.integers(-5, 30)),
                 max_size=6)


@settings(max_examples=150)
@given(st.binary(min_size=24 * 16, max_size=24 * 16), BOXES, BOXES)
def test_coverage_is_bounded_and_grows_with_boxes(pixels, some, more):
    first = rd.ink_coverage(pixels, 24, 16, some)
    second = rd.ink_coverage(pixels, 24, 16, some + more)
    if first is None:
        assert second is None
        return
    assert 0.0 <= first <= second <= 1.0


# --- labels -----------------------------------------------------------------

def word(text, box, confidence=90.0):
    return {"text": text, "box": box, "confidence": confidence,
            "line": (1, 1, 1)}


def test_a_label_the_page_pass_already_has_is_not_a_label():
    page = [word("Nightly", (10, 10, 80, 30))]
    found = [word("Nightly", (12, 11, 81, 29)),
             word("Ingest", (100, 300, 160, 320))]
    assert [w["text"] for w in rd.merge_labels(page, found)] == ["Ingest"]


def test_a_label_read_twice_in_one_place_is_kept_once():
    found = [word("Ingest", (100, 300, 160, 320)),
             word("Ingest", (101, 300, 161, 321))]
    assert len(rd.merge_labels([], found)) == 1


def test_the_same_word_in_two_places_is_two_labels():
    found = [word("Post", (100, 300, 140, 320)),
             word("Post", (600, 300, 640, 320))]
    assert len(rd.merge_labels([], found)) == 2


@given(st.lists(st.tuples(st.text(min_size=1, max_size=6),
                          st.integers(0, 50), st.integers(0, 50)),
                max_size=8))
def test_merging_the_page_pass_with_itself_finds_nothing(items):
    words = [word(t, (x, y, x + 10, y + 10)) for t, x, y in items
             if t.strip()]
    assert rd.merge_labels(words, words) == []


# --- the lexicon ------------------------------------------------------------

def test_the_lexicon_is_each_word_of_the_terms_once():
    terms = ["Nightly shipping", "ROUTE_CODE", "shipping run", "# a comment",
             "", "  ", "ROUTE_CODE"]
    assert rd.lexicon_of(terms) == ["Nightly", "shipping", "ROUTE_CODE",
                                    "run"]


def test_no_terms_is_no_lexicon():
    assert rd.lexicon_of([]) == []
    assert rd.lexicon_of(["#only", ""]) == []


@given(st.lists(st.text(max_size=12), max_size=10))
def test_the_lexicon_holds_no_blanks_and_no_repeats(terms):
    words = rd.lexicon_of(terms)
    assert all(w and not w.isspace() for w in words)
    assert len(words) == len(set(words))
    assert all(w in " ".join(t for t in terms
                             if not t.lstrip().startswith("#"))
               for w in words)
