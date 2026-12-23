"""The PDF drawing module's pure half, reached directly.

`extract_for_ai.drawing` opens pages through pypdfium2, which publishes no
wheel for the interpreter this suite runs on; that half is certified
through `pdf-extract` in `test_pdf_pixels.py`.  The other half takes boxes
and text and returns boxes and text, and is imported here the way
`test_recording.py` imports the screencast rules.
"""

import os
import sys
import xml.etree.ElementTree as ET

from hypothesis import given, settings, strategies as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

from extract_for_ai import drawing as dr                      # noqa: E402

SVG = "{http://www.w3.org/2000/svg}"


def test_a_box_and_the_arrow_leaving_it_are_one_figure():
    box = (60, 500, 140, 550)
    arrow = (140, 523, 160, 527)
    other = (160, 500, 240, 550)
    far = (60, 100, 140, 150)
    found = dr.clusters([box, arrow, other, far])
    assert found == [(60.0, 500.0, 240.0, 550.0), (60.0, 100.0, 140.0, 150.0)]


def test_a_rule_or_a_bullet_is_not_a_figure():
    assert dr.clusters([(72, 700, 76, 704)]) == []
    assert dr.clusters([(72, 700, 540, 700.5)]) == [(72.0, 700.0, 540.0,
                                                      700.5)]


COORD = st.floats(min_value=0, max_value=800, allow_nan=False)
BOX = st.tuples(COORD, COORD, COORD, COORD).map(
    lambda b: (min(b[0], b[2]), min(b[1], b[3]),
               max(b[0], b[2]), max(b[1], b[3])))


@settings(max_examples=200)
@given(st.lists(BOX, max_size=25))
def test_clusters_are_apart_and_hold_every_figure_sized_box(boxes):
    found = dr.clusters(boxes)
    for i, a in enumerate(found):
        for b in found[i + 1:]:
            assert not dr.overlaps(a, b, dr.CLUSTER_GAP)
    for box in boxes:
        if box[2] - box[0] >= dr.MIN_FIGURE or \
                box[3] - box[1] >= dr.MIN_FIGURE:
            assert any(c[0] <= box[0] and c[1] <= box[1] and
                       box[2] <= c[2] and box[3] <= c[3] for c in found)


def test_a_page_sized_fill_is_a_background_and_a_stroked_one_is_not():
    assert dr.is_background((0, 0, 612, 792), True, False, 612, 792)
    assert not dr.is_background((0, 0, 612, 792), True, True, 612, 792)
    assert not dr.is_background((0, 0, 300, 792), True, False, 612, 792)
    assert not dr.is_background((0, 0, 612, 792), False, False, 612, 792)


def test_a_pdf_box_becomes_a_pixel_box_with_y_flipped():
    assert dr.to_pixels((72, 692, 144, 792), 792, 72) == (72, 0, 144, 100)
    assert dr.to_pixels((72, 692, 144, 792), 792, 144) == (144, 0, 288, 200)
    # Clipped to the page, and never empty.
    assert dr.to_pixels((-10, -10, 900, 900), 792, 72, 612) == \
        (0, 0, 612, 792)
    assert dr.to_pixels((10, 10, 10, 10), 792, 72, 612)[2:] == (11, 783)


def test_the_pixel_ceiling_counts_what_a_rendering_allocates():
    assert dr.pixel_count(612, 792, 72) == 612 * 792
    assert dr.pixel_count(612, 792, 144) == 1224 * 1584


def run(text, box):
    return {"text": text, "box": box}


def test_a_caption_is_the_nearest_matching_line_above_or_below():
    figure = (100, 400, 500, 600)
    runs = [run("Figure 1: Process flow", (100, 380, 300, 392)),
            run("Figure 9: too far", (100, 200, 300, 212)),
            run("Body text", (100, 390, 300, 398)),
            run("Table 2 beside it", (600, 380, 700, 392))]
    assert dr.caption_near(runs, figure) == "Figure 1: Process flow"
    assert dr.caption_near(runs[1:], figure) is None


def test_text_around_a_figure_is_split_above_and_below():
    figure = (100, 400, 500, 600)
    runs = [run("second above", (100, 620, 300, 630)),
            run("first above", (100, 700, 300, 710)),
            run("inside", (150, 500, 200, 510)),
            run("just below", (100, 380, 300, 390)),
            run("further below", (100, 300, 300, 310))]
    above, below = dr.around(runs, figure)
    assert above == ["first above", "second above"]
    assert below == ["just below", "further below"]


def test_the_svg_is_well_formed_and_carries_its_labels_as_text():
    doc = dr.svg_document(
        (60, 500, 240, 550), 792,
        [("M60 292 L140 292", "none", "#000000", 2.0)],
        [(68, 270, 10, "Ingest & <Validate>")])
    root = ET.fromstring(doc)
    assert root.get("viewBox") == "60 242 180 50"
    assert [t.text for t in root.iter(SVG + "text")] == \
        ["Ingest & <Validate>"]
    assert len(list(root.iter(SVG + "path"))) == 1


@given(st.text())
def test_any_label_survives_the_svg(text):
    text = "".join(c for c in text if c == "\t" or c == "\n" or
                   (" " <= c and c not in "￾￿" and
                    not "\ud800" <= c <= "\udfff"))
    doc = dr.svg_document((0, 0, 10, 10), 10, [], [(1, 1, 1, text)])
    found = [t.text or "" for t in ET.fromstring(doc).iter(SVG + "text")]
    assert found == [text]
