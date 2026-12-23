#!/usr/bin/env python3
"""Read saved canvas pages two ways and say what each way sees.

Usage:
  canvas-shape.py [PAGES]

PAGES is a directory of saved canvas pages, `*.html`; without the
argument, CANVAS_SHAPE_PAGES names it.  One of the two is required.  See
canvas-shape.md for what the result settled.

Candidate A is the pair of patterns a fetch script already used: find every
`innerHTML` and `titleHTML` value in the raw file, escaped once or twice, and
unescape what matched.  Candidate B decodes what the page actually carries:
the argument of `spClientSidePageContext=JSON.parse('...')` as a JavaScript
string, that as JSON, and `page.Content.CanvasContent1` inside it as JSON
again, which is a list of controls.

Pages are numbered in name order and never named, so the transcript says
nothing about whose pages they were.  Verdicts are words; numbers ride along.
"""

import html
import json
import os
import re
import sys

VERSION = "1.0"

PATTERNS = (
    r'\\\\"(?:innerHTML|titleHTML)\\\\":\\\\"(.*?)(?<!\\)\\\\"',
    r'"(?:innerHTML|titleHTML)":"(.*?)(?<!\\)"',
)
ESCAPES = {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f",
           "v": "\v", "0": "\0"}


def words(markup):
    return len(re.findall(r"\w+", html.unescape(re.sub(r"<[^>]+>", " ", markup))))


def hrefs(markup):
    return len(re.findall(r"<a\s[^>]*href=", markup))


def by_pattern(page):
    """Candidate A."""
    for pattern in PATTERNS:
        blocks = re.findall(pattern, page, re.S)
        if blocks:
            out = []
            for block in blocks:
                block = re.sub(r'\\{2,}"', '"', block)
                block = re.sub(r"\\+u([0-9a-fA-F]{4})",
                               lambda m: chr(int(m.group(1), 16)), block)
                out.append(re.sub(r"\\+/", "/", block))
            return out
    return []


def js_string(literal):
    def one(match):
        code = match.group(1)
        if code[0] in "ux":
            return chr(int(code[1:], 16))
        return ESCAPES.get(code, code)
    return re.sub(r"\\(u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|.)", one, literal,
                  flags=re.S)


def by_structure(page):
    """Candidate B: the controls, or the name of the step that failed."""
    opener = "spClientSidePageContext=JSON.parse('"
    start = page.find(opener)
    if start < 0:
        return None, "no page context"
    start += len(opener)
    end = page.find("');", start)
    if end < 0:
        return None, "context not closed"
    try:
        context = json.loads(js_string(page[start:end]))
        controls = json.loads(context["page"]["Content"]["CanvasContent1"])
    except (ValueError, KeyError, TypeError) as error:
        return None, type(error).__name__
    return controls, context


def keys_naming(node, suffix, path=""):
    """Dotted paths of the string values that end with `suffix`."""
    if isinstance(node, dict):
        for key, value in sorted(node.items()):
            for hit in keys_naming(value, suffix, path + "." + key if path else key):
                yield hit
    elif isinstance(node, str) and node.lower().endswith(suffix):
        yield path


def main(argv):
    folder = argv[1] if len(argv) > 1 else os.environ.get("CANVAS_SHAPE_PAGES")
    if not folder:
        sys.stderr.write("canvas-shape: no pages: give a directory, or set "
                         "CANVAS_SHAPE_PAGES to one\n")
        return 2
    names = sorted(n for n in os.listdir(folder) if n.lower().endswith(".html"))
    if not names:
        sys.stderr.write("canvas-shape: no *.html in %s\n" % folder)
        return 2

    print("script      canvas-shape %s" % VERSION)
    print("python      %s" % sys.version.split()[0])
    print("pages       %d" % len(names))
    print()

    decoded = self_named = ordered = 0
    url_keys = set()
    totals = {"a_words": 0, "b_words": 0, "a_links": 0, "b_links": 0,
              "part_words": 0, "part_links": 0, "parts": 0}
    titles = {}
    headings = {}
    for number, name in enumerate(names, 1):
        with open(os.path.join(folder, name), encoding="utf-8",
                  errors="replace") as handle:
            page = handle.read()
        blocks = by_pattern(page)
        a_words = sum(words(b) for b in blocks)
        a_links = sum(hrefs(b) for b in blocks)
        controls, context = by_structure(page)
        print("page-%d  %d bytes" % (number, len(page)))
        print("  A  %d block(s), %d words, %d link(s)"
              % (len(blocks), a_words, a_links))
        if controls is None:
            print("  B  not decoded: %s" % context)
            continue
        decoded += 1
        stem = os.path.splitext(name)[0].lower() + ".aspx"
        here = sorted(set(keys_naming(context, stem)))
        if here:
            self_named += 1
            url_keys.update(k for k in here if "CanvasContent" not in k)
        b_words = b_links = 0
        placed = [c["position"] for c in controls
                  if isinstance(c.get("position"), dict)]
        order = [(p.get("zoneIndex", 0), p.get("sectionIndex", 0),
                  p.get("controlIndex", 0)) for p in placed]
        if order == sorted(order):
            ordered += 1
        for control in controls:
            if "innerHTML" in control:
                for level in re.findall(r"<h([1-6])[\s>]", control["innerHTML"]):
                    headings[level] = headings.get(level, 0) + 1
                b_words += words(control["innerHTML"])
                b_links += hrefs(control["innerHTML"])
                continue
            data = control.get("webPartData") or {}
            if not data:
                continue
            served = data.get("serverProcessedContent") or {}
            texts = served.get("searchablePlainTexts") or {}
            links = served.get("links") or {}
            title = data.get("title") or "(untitled)"
            titles[title] = titles.get(title, 0) + 1
            totals["parts"] += 1
            totals["part_words"] += sum(words(v) for v in texts.values()
                                        if isinstance(v, str))
            totals["part_links"] += len(links)
        print("  B  %d control(s), %d words and %d link(s) in text parts"
              % (len(controls), b_words, b_links))
        totals["a_words"] += a_words
        totals["b_words"] += b_words
        totals["a_links"] += a_links
        totals["b_links"] += b_links
    print()
    for title in sorted(titles):
        print("web part    %-24s %d" % (title, titles[title]))
    print()

    def share(count, total):
        return "all" if count == total else "none" if count == 0 else "some"

    print("verdict structured_decode=%s-pages   (%d of %d)"
          % (share(decoded, len(names)), decoded, len(names)))
    close = totals["b_words"] and abs(totals["a_words"] - totals["b_words"]) \
        <= 0.2 * totals["b_words"]
    print("verdict pattern_reader_text=%s   (A %d words, B text parts %d)"
          % ("close-to-structured" if close else "differs-from-structured",
             totals["a_words"], totals["b_words"]))
    print("verdict pattern_reader_links=%s   (A %d, B %d)"
          % ("kept" if totals["a_links"] >= totals["b_links"] else
             "lost" if totals["b_links"] else "none-to-keep",
             totals["a_links"], totals["b_links"]))
    levels = sorted(headings)
    print("verdict text_part_headings=%s   (%s)"
          % ("none" if not levels else "h%s-and-below" % levels[0],
             ", ".join("h%s %d" % (k, headings[k]) for k in levels) or "-"))
    print("verdict controls_listed_in_position_order=%s   (%d of %d)"
          % (share(ordered, decoded), ordered, decoded))
    print("verdict context_names_its_own_page=%s   (%d of %d; keys: %s)"
          % (share(self_named, len(names)), self_named, len(names),
             ", ".join(sorted(url_keys)[:6]) or "-"))
    print("verdict web_parts_beside_text=%s   (%d part(s), %d kind(s))"
          % ("present" if totals["parts"] else "absent", totals["parts"],
             len(titles)))
    print("verdict web_parts_carry_content_in_the_file=%s   (%d words, "
          "%d link(s) in serverProcessedContent)"
          % ("yes" if totals["part_words"] or totals["part_links"] else "no",
             totals["part_words"], totals["part_links"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
