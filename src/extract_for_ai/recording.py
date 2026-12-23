"""The decisions a screencast run makes, with no pixels and no programs.

Everything here takes plain values and returns plain values: hashes as
integers, text as strings, times as seconds.  Reading a frame, running a
recognizer and writing a tree all happen elsewhere, so each rule below can
be certified by calling it, and a defect in one is found here rather than
three layers up inside a forty-minute run.

The rules are the ones a hand extraction of one recording got wrong first.
Each docstring says what the wrong version cost.
"""

import re
from difflib import SequenceMatcher

# --------------------------------------------------------------------------
# Distinct states
# --------------------------------------------------------------------------

# A difference hash over a 33 by 32 reduction gives 1024 bits, so a
# threshold is a count out of 1024 and means the same thing on any
# recording.  Forty is the value the hand extraction settled on: a moved
# pointer or a ticking clock stays under it, a scroll does not.
HASH_THRESHOLD = 40
HASH_BITS = 1024


def hamming(a, b):
    """Bits in which two hashes differ."""
    return bin(a ^ b).count("1")


def runs(hashes, threshold=HASH_THRESHOLD):
    """Split a sequence of frame hashes into runs of the same picture.

    A frame joins the current run while it stays within `threshold` bits of
    the run's first frame.  Comparing against the first frame rather than
    the previous one is deliberate: a slow scroll changes a little each
    second, and chaining neighbour to neighbour would let a whole document
    drift into one state.

    Returns (first, last) index pairs, inclusive, covering every frame in
    order.  An empty sequence has no runs.
    """
    if threshold < 0:
        raise ValueError("a threshold is a bit count and cannot be negative")
    found = []
    start = 0
    for index in range(1, len(hashes)):
        if hamming(hashes[index], hashes[start]) > threshold:
            found.append((start, index - 1))
            start = index
    if hashes:
        found.append((start, len(hashes) - 1))
    return found


# What a window says about its own state.  Only an announcement that fixes
# the whole view may merge states: "Slide 4 of 13" does, because a slide is
# the same picture wherever the pointer is.  A word count does not -- every
# scroll position of a document shows the same count, and merging on it
# would keep one window of the document and throw the rest away.
SLIDE = re.compile(r"\bslide\s*(\d{1,4})\s*(?:of|0f)\s*(\d{1,4})\b", re.I)


def slide_of(text):
    """(number, total) from a PowerPoint status bar, or None."""
    found = SLIDE.search(text or "")
    if not found:
        return None
    number, total = int(found.group(1)), int(found.group(2))
    if not 1 <= number <= total:
        return None
    return number, total


def merge_announced(states):
    """Join neighbouring states that announce the same whole view.

    `states` is a list of dicts carrying `application`, `start_s`, `end_s`
    and `announcement` (a hashable value or None).  Two neighbours merge only
    when both carry an announcement, the announcements are equal, and the
    application is the same.  The earlier state keeps its identity and takes
    the later one's end; `merged` counts how many hash runs it now covers.

    Measured on the recording this was written for: a perceptual hash split
    one slide into five states that differed by a clock and a pointer.
    """
    merged = []
    for state in states:
        previous = merged[-1] if merged else None
        if (previous is not None
                and state.get("announcement") is not None
                and previous.get("announcement") == state["announcement"]
                and previous.get("application") == state.get("application")):
            previous["end_s"] = state["end_s"]
            previous["merged"] = previous.get("merged", 1) + state.get("merged", 1)
            continue
        merged.append(dict(state))
    return merged


# --------------------------------------------------------------------------
# Which application a state shows
# --------------------------------------------------------------------------

# What the top strip of a window says about the application, checked in
# order.  The strip is cheap to read, but on a captured Office window it
# usually shows the ribbon's tab names rather than a title, and PowerPoint's
# ribbon carries a "Present in Teams" button, so an application's own name
# is weak evidence and a tab name only it has is strong.  Measured on one
# private capture of Office, VS Code and Edge on Windows 11.
APPLICATIONS = (
    ("powerpoint", re.compile(r"\btransitions\b|\banimations\b|"
                              r"\bslide\s*show\b|power\s*point\s*$", re.I)),
    ("word", re.compile(r"\bmailings\b|(?:^|[\s\-|])word\s*$|"
                        r"microsoft word", re.I)),
    ("excel", re.compile(r"\bformulas\b|(?:^|[\s\-|])excel\s*$|"
                         r"microsoft excel", re.I)),
    ("editor", re.compile(r"selection\s+view\s+go\s+run|"
                          r"visual\s+studio\s+code|\bvs\s*code\b", re.I)),
    ("browser", re.compile(r"microsoft.?edge|google chrome|firefox", re.I)),
    ("teams", re.compile(r"microsoft\s+teams(?!\s*\))", re.I)),
)
# A browser's tab strip: a title and a close mark per tab.
TAB = re.compile(r"\b[x\u00d7]\s*\|", re.I)
BROWSER_TABS = 3
# Excel's own status message after a copy.
EXCEL_STATUS = re.compile(r"press\s+enter\s+or\s+choose\s+paste", re.I)
# The page control under a Teams gallery: "< 2/2", "1/2 >".
GALLERY = re.compile(r"(?:[<\u2039]\s*\d{1,2}/\d{1,2}\b|\b\d{1,2}/\d{1,2}\s*[>\u203a])")

WORDS_SHOWN = re.compile(r"([\d][\d,\.]{0,8})\s*words\b", re.I)
CHARACTERS_SHOWN = re.compile(r"([\d][\d,\.]{0,8})\s*characters\b", re.I)


def classify(title, status=""):
    """The application a state shows, from its top and bottom strips.

    An announcement only one application makes decides first: "Slide N of
    M" is PowerPoint, a word or character count is Word.  Then the top
    strip: a ribbon tab or menu only one application has, a browser's tab
    strip, an application's name.  Then Excel's paste message and a Teams
    gallery's page control in the bottom strip.  Anything else is `other`,
    which says the tool does not know rather than guessing.
    """
    status = status or ""
    if slide_of(status):
        return "powerpoint"
    if WORDS_SHOWN.search(status) or CHARACTERS_SHOWN.search(status):
        return "word"
    for line in (title or "").splitlines():
        for name, pattern in APPLICATIONS:
            if pattern.search(line.strip()):
                return name
        if len(TAB.findall(line)) >= BROWSER_TABS:
            return "browser"
    if EXCEL_STATUS.search(status):
        return "excel"
    if GALLERY.search(status):
        return "teams"
    return "other"


def _number(text):
    return int(re.sub(r"[,\.]", "", text))


def words_shown(text):
    """Every word count a frame's text shows, as a set of integers.

    Two Word windows show two counts.  The range excludes what OCR invents
    out of a page number or a zoom level.
    """
    return {n for n in (_number(m.group(1))
                        for m in WORDS_SHOWN.finditer(text or ""))
            if 50 <= n <= 500000}


def characters_shown(text):
    """Character counts, which Word shows instead in Protected View."""
    return {n for n in (_number(m.group(1))
                        for m in CHARACTERS_SHOWN.finditer(text or ""))
            if 200 <= n <= 3000000}


# --------------------------------------------------------------------------
# Which document a state shows
# --------------------------------------------------------------------------

# Below this many states a count is OCR noise, not a document.
MIN_STATES = 3
# Counts this close are one document read wrong once: OCR turns 4758 into
# 4788 often enough to invent a second document out of a digit.
SAME_DOCUMENT = 0.01
# The characters-per-word band an English document falls in.  Word shows
# characters rather than words in Protected View, and a character count is
# bound to a known document only when exactly one lands in this band.
CHARACTERS_PER_WORD = (4.5, 8.5)
# Applications whose windows scroll over a document longer than the screen.
# PowerPoint is not one: a slide is shown whole.
SCROLLED = ("word", "excel", "editor", "browser")

TITLE_TAIL = re.compile(
    r"\s*[-–—|]\s*(?:microsoft\s+)?(?:word|excel|powerpoint|"
    r"visual studio code|microsoft.?edge|google chrome|mozilla firefox|"
    r"firefox|teams)\b.*$", re.I)


FILE_NAME = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[_.][A-Za-z0-9]+)+")


def title_name(title):
    """The document name a title bar shows.

    "Name.docx - Word" gives "Name.docx".  An Office title bar without the
    application's name -- "AutoSave Off  Name_v2  Saved to this PC" --
    gives the first word that looks like a file name: letters and digits
    joined by underscores or dots, eight characters or more.
    """
    for line in (title or "").splitlines():
        line = line.strip()
        if TITLE_TAIL.search(line):
            return TITLE_TAIL.sub("", line).strip(" -|") or None
    for line in (title or "").splitlines():
        for found in FILE_NAME.finditer(line):
            if len(found.group(0)) >= 8 and "_" in found.group(0):
                return found.group(0)
    return None


def title_key(title):
    """A title flattened so two OCR readings of it agree.

    Letters and digits only, with the confusions OCR makes most often
    undone.  The key groups states; it is never written to a tree.
    """
    name = title_name(title)
    if not name:
        return None
    flat = re.sub(r"[^a-z0-9]", "", name.lower())
    flat = flat.translate(str.maketrans("oisl", "0151"))
    return flat if len(flat) >= 6 else None


def _misread(count, known):
    """Whether OCR could have made `count` out of `known`: a digit misread,
    which lands within SAME_DOCUMENT, or the leading digit lost, which on
    one recording turned 4758 into 758 often enough to invent a document."""
    if abs(count - known) <= SAME_DOCUMENT * known:
        return True
    shown, whole = str(count), str(known)
    return len(shown) == len(whole) - 1 and whole.endswith(shown)


def _fold(counts):
    """Map each count to the most-seen count it could be a misreading of."""
    canonical = {}
    for count in sorted(counts, key=lambda n: (-counts[n], n)):
        for known in list(canonical.values()):
            if _misread(count, known):
                canonical[count] = known
                break
        else:
            canonical[count] = count
    return canonical


def group_documents(states, min_states=MIN_STATES):
    """Assign states to the documents they show.

    `states` is in time order; each carries `number`, `application`, `text`
    (everything read from the frame), `title` (the title-bar text) and
    `slide` (a (number, total) pair or None).

    Word documents are keyed on the word count their status bar shows,
    because that count identifies a document as well as measuring it: two
    windows show two numbers.  A state showing two counts has two windows
    visible and goes to neither, since nothing in the frame says which has
    focus and filing text under the wrong document is worse than leaving it
    out.  A state with no count is bound by a character count in the
    plausible band, then by a title seen beside exactly one count, then by
    lying between two states that agree.  What none of that places is
    returned as unplaced.

    A deck is keyed on the total its status bar announces, and its witness
    is that total.  Every other scrolled application is one document per
    application, with no witness, because nothing on its screen measures
    it.

    Returns (documents, ambiguous, unplaced).  Each document is a dict:
    `kind` (word, deck or stretch), `application`, `states` (numbers, in
    order), `name` (the most common title, or None), and `witness`, which
    is {"unit": ..., "shown": n} or None.
    """
    by_number = {s["number"]: s for s in states}
    order = [s["number"] for s in states]
    words = {s["number"]: words_shown(s.get("text", "")) for s in states
             if s.get("application") == "word"}
    chars = {s["number"]: characters_shown(s.get("text", "")) for s in states
             if s.get("application") == "word"}

    solid = {}
    for seen in words.values():
        if len(seen) == 1:
            count = next(iter(seen))
            solid[count] = solid.get(count, 0) + 1
    canonical = _fold(solid)
    tally = {}
    for count, times in solid.items():
        tally[canonical[count]] = tally.get(canonical[count], 0) + times
    known = sorted(n for n, times in tally.items() if times >= min_states)

    owner, ambiguous = {}, []
    for number in words:
        found = {canonical.get(n, n) for n in words[number]} & set(known)
        if not found:
            for c in sorted(chars[number]):
                fits = [n for n in known
                        if CHARACTERS_PER_WORD[0] <= c / float(n)
                        <= CHARACTERS_PER_WORD[1]]
                if len(fits) == 1:
                    found = {fits[0]}
                    break
        if len(found) == 1:
            owner[number] = found.pop()
        elif len(found) > 1:
            ambiguous.append(number)

    titled = {}
    for number, count in owner.items():
        key = title_key(by_number[number].get("title"))
        if key:
            titled.setdefault(key, set()).add(count)
    titled = {k: next(iter(v)) for k, v in titled.items() if len(v) == 1}
    for number in words:
        if number in owner or number in ambiguous:
            continue
        key = title_key(by_number[number].get("title"))
        if key in titled:
            owner[number] = titled[key]

    word_order = [n for n in order if n in words]
    for position, number in enumerate(word_order):
        if number in owner or number in ambiguous:
            continue
        before = next((owner[word_order[j]] for j in range(position - 1, -1, -1)
                       if word_order[j] in owner), None)
        after = next((owner[word_order[j]]
                      for j in range(position + 1, len(word_order))
                      if word_order[j] in owner), None)
        if before is not None and before == after:
            owner[number] = before
    unplaced = [n for n in word_order if n not in owner and n not in ambiguous]

    documents = []
    for count in known:
        members = [n for n in order if owner.get(n) == count]
        documents.append({"kind": "word", "application": "word",
                          "states": members,
                          "name": _common_name(by_number, members),
                          "witness": {"unit": "words", "shown": count}})

    decks = {}
    for s in states:
        if s.get("application") == "powerpoint" and s.get("slide"):
            decks.setdefault(s["slide"][1], []).append(s["number"])
    for total, members in decks.items():
        documents.append({"kind": "deck", "application": "powerpoint",
                          "states": members,
                          "name": _common_name(by_number, members),
                          "witness": {"unit": "slides", "shown": total}})

    for application in SCROLLED:
        if application == "word":
            continue
        members = [s["number"] for s in states
                   if s.get("application") == application]
        if members:
            documents.append({"kind": "stretch", "application": application,
                              "states": members,
                              "name": _common_name(by_number, members),
                              "witness": None})

    documents.sort(key=lambda d: order.index(d["states"][0]))
    return documents, sorted(ambiguous), unplaced


def _common_name(by_number, members):
    names = {}
    for number in members:
        name = title_name(by_number[number].get("title"))
        if name:
            names[name] = names.get(name, 0) + 1
    if not names:
        return None
    return sorted(names, key=lambda n: (-names[n], n))[0]


# --------------------------------------------------------------------------
# Rebuilding a scrolled document
# --------------------------------------------------------------------------

CONFUSE = str.maketrans({"|": "l", "—": "-", "–": "-",
                         "‘": "'", "’": "'",
                         "“": '"', "”": '"'})
# Words of kept text the next window is aligned against.
TAIL_TOKENS = 1500
# Words that must agree, in order, before an agreement counts as overlap.
MIN_TOKENS = 8
# How far from the end of the kept text a match may stop and still be a
# scroll rather than a jump back.
END_SLACK = 40
# A window that overlaps nothing and is mostly old text is a reader
# scrolling back.  Below this share of new lines it adds nothing.
JUMP_NEW_FRACTION = 0.20
SIGNATURE_HEAD, SIGNATURE_TAIL, SIGNATURE_MIN_WORDS = 5, 3, 8

MARKER = re.compile(r"^\s*<!--.*-->\s*$")
WORD = re.compile(r"[A-Za-z0-9_]+")


def normal(line):
    line = (line or "").translate(CONFUSE).lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", line).split())


def useful(line):
    """Whether a line is text rather than a border, rule or scrollbar."""
    if len(normal(line)) < 2:
        return False
    letters = sum(c.isalnum() for c in line)
    return letters >= max(2, len(line.strip()) * 0.4)


def signature(line):
    """A line's identity for spotting it again, tolerant of one misread.

    The first few words and the last few.  A letter misread in the middle of
    a long line leaves this intact, which is what catches one paragraph read
    on two passes.  A short line is its own signature.
    """
    words = normal(line).split()
    if len(words) < SIGNATURE_MIN_WORDS:
        return " ".join(words)
    return " ".join(words[:SIGNATURE_HEAD] + ["..."]
                    + words[-SIGNATURE_TAIL:])


def _tokens(lines):
    return [(word, index) for index, line in enumerate(lines)
            for word in normal(line).split()]


def _overlap(kept, fresh):
    """The index into `fresh` of the first word not already kept, or None
    when nothing aligns with the end of what is kept.

    On words, never on lines.  One letter misread spoils a whole line as a
    unit of comparison, while the words around it still match; at line
    granularity a hand extraction found no overlap for most windows of a
    document being scrolled slowly.
    """
    if not kept or not fresh:
        return 0
    tail = kept[-TAIL_TOKENS:]
    words = [word for word, _ in fresh]
    matcher = SequenceMatcher(None, tail, words, autojunk=False)
    best = None
    for a, b, size in matcher.get_matching_blocks():
        if size < MIN_TOKENS or a + size < len(tail) - END_SLACK:
            continue
        if best is None or b + size > best:
            best = b + size
    return best


def hm(seconds):
    seconds = int(seconds)
    return "%02d:%02d" % (seconds // 60, seconds % 60)


def stitch(windows):
    """Join the overlapping text of successive windows into one document.

    `windows` is a sequence of (state_number, start_s, text).  Each window's
    tail-aligned overlap with what is already kept is dropped and only its
    new lines are appended.  A window that aligns with nothing is a jump; if
    most of it is text already kept it is a reader scrolling back and adds
    nothing, since appending a re-shown passage whole is how a
    reconstruction comes to double.

    Returns (text, stats).  The text carries a `<!-- state N at MM:SS -->`
    comment where each window's contribution begins, and a `jump` comment
    where a window overlapped nothing before it; those are navigation and
    `document_words` does not count them.  `stats` counts windows used,
    jumps and revisits.
    """
    kept, kept_tokens, seen = [], [], set()
    out = []
    stats = {"windows": 0, "used": 0, "jumps": 0, "revisits": 0}
    for number, start, text in windows:
        stats["windows"] += 1
        lines = [line.rstrip() for line in (text or "").splitlines()
                 if useful(line)]
        tokens = _tokens(lines)
        if not tokens:
            continue
        cut = _overlap(kept_tokens, tokens)
        jump = cut is None and bool(kept)
        if cut is None:
            first = 0
        elif cut >= len(tokens):
            continue
        else:
            first = tokens[cut][1]
        fresh = [line for line in lines[first:] if signature(line) not in seen]
        if jump and len(fresh) < JUMP_NEW_FRACTION * len(lines):
            stats["revisits"] += 1
            continue
        if not fresh:
            continue
        if jump:
            stats["jumps"] += 1
            out.append("")
            out.append("<!-- jump: no overlap with the window before; "
                       "state %d at %s -->" % (number, hm(start)))
        else:
            out.append("")
            out.append("<!-- state %d at %s -->" % (number, hm(start)))
        stats["used"] += 1
        out.extend(fresh)
        kept.extend(fresh)
        seen.update(signature(line) for line in fresh)
        kept_tokens.extend(word for word, _ in _tokens(fresh))
    return "\n".join(out).strip("\n") + ("\n" if out else ""), stats


def document_words(text):
    """Words in a reconstruction, not counting the comments this tool put
    there.  Counting them flattered every comparison by several percent, in
    the direction that makes a run look better."""
    return len(WORD.findall("\n".join(
        line for line in (text or "").splitlines()
        if not MARKER.match(line))))


# --------------------------------------------------------------------------
# The witness
# --------------------------------------------------------------------------

TOLERANCE = 10.0


def reconcile(document, unit, shown, recovered, tolerance=TOLERANCE):
    """Compare a reconstruction with the number its recording showed.

    `result` is one of:

      agreed       within the tolerance
      over         recovered exceeds shown by more than the tolerance; the
                   stitcher is at fault, and the gap it writes is unintended
      under        recovered falls short by more than the tolerance; usually
                   a document never fully shown, and the gap is declared
      unwitnessed  nothing on screen measured this document

    The record is kept whatever the result.  A check that is written down
    only when it fails leaves a reader unable to tell a passed check from
    one never made.
    """
    if tolerance < 0:
        raise ValueError("a tolerance cannot be negative")
    record = {"document": document, "unit": unit, "shown": shown,
              "recovered": recovered, "tolerance_percent": tolerance,
              "drift_percent": None, "result": "unwitnessed"}
    if shown is None:
        return record
    if shown <= 0:
        raise ValueError("a witness must be a positive count")
    drift = 100.0 * (recovered - shown) / shown
    record["drift_percent"] = round(drift, 1)
    if abs(drift) <= tolerance:
        record["result"] = "agreed"
    else:
        record["result"] = "over" if drift > 0 else "under"
    return record


# --------------------------------------------------------------------------
# Redaction
# --------------------------------------------------------------------------

REDACTED = "[redacted]"


def compile_patterns(patterns):
    """The operator's patterns, compiled, or ValueError naming the bad one."""
    compiled = []
    for pattern in patterns or ():
        try:
            compiled.append(re.compile(pattern))
        except re.error as error:
            raise ValueError("--redact-pattern %r: %s" % (pattern, error))
        if compiled[-1].search(""):
            raise ValueError("--redact-pattern %r matches the empty string"
                             % pattern)
    return compiled


def redact(text, patterns):
    """(text with every match replaced, number of matches).

    Patterns apply in the order given, each to the output of the one
    before, so a later pattern never sees a match an earlier one removed.

    A match that crosses lines is replaced on its first line and leaves
    its newlines behind, so the text keeps its line count: the OCR evidence
    holds the same text split into boxed lines, and the two must agree on
    which line is which.
    """
    total = 0
    text = text or ""
    for pattern in patterns:
        text, count = pattern.subn(
            lambda m: REDACTED + "\n" * m.group(0).count("\n"), text)
        total += count
    return text, total


# --------------------------------------------------------------------------
# Which frames the tree keeps
# --------------------------------------------------------------------------

KEEP_HELD = 15


def retained(states, keep_held=KEEP_HELD):
    """{state number: [reasons]} for the states whose frames are kept.

    Three reasons.  The first state of each stretch in one application, so
    the recording can be walked by eye one chapter at a time.  Any state
    held `keep_held` seconds or longer, which is the meeting dwelling on
    something rather than passing over it; zero keeps every state.  And any
    state whose `read` is False: its content is not in its text, and the
    frame is the only copy a later pass can describe.  None means there was
    nothing to read, which is not the same.

    Keeping none makes every reading in the tree unfalsifiable; keeping all
    put tens of megabytes into a repository for one meeting-length
    recording.
    """
    if keep_held < 0:
        raise ValueError("--keep-held cannot be negative")
    kept = {}
    previous = object()
    for state in states:
        reasons = []
        if state.get("application") != previous:
            reasons.append("chapter opening")
        previous = state.get("application")
        if state["end_s"] - state["start_s"] >= keep_held:
            reasons.append("held %d s or longer" % keep_held)
        if state.get("read") is False:
            reasons.append("not read")
        if reasons:
            kept[state["number"]] = reasons
    return kept


# --------------------------------------------------------------------------
# Speakers
# --------------------------------------------------------------------------

# A segment belongs to a speaker when that speaker's turns cover at least
# this share of it.  Two speakers both over the line is overlapping speech,
# and so is nobody over it: either way the segment is unresolved.
LABEL_COVER = 0.5


def label_segments(segments, turns):
    """The diarizer's label for each recognized segment, or None.

    `segments` carry `start` and `end`; `turns` are (start, end, label).
    Returns a list parallel to `segments`.
    """
    labels = []
    for segment in segments:
        span = max(segment["end"] - segment["start"], 1e-6)
        cover = {}
        for start, end, label in turns:
            shared = min(end, segment["end"]) - max(start, segment["start"])
            if shared > 0:
                cover[label] = cover.get(label, 0.0) + shared
        over = [label for label, seconds in cover.items()
                if seconds / span >= LABEL_COVER]
        labels.append(over[0] if len(over) == 1 else None)
    return labels


# A recognizer that has lost its place repeats itself: the same sentence,
# window after window.  Three in a row is not something people say.
REPEAT_RUN = 3


def repeated_runs(texts, minimum=REPEAT_RUN):
    """(first, last) index pairs of runs of at least `minimum` identical
    consecutive texts, compared with case and spacing folded."""
    found, start = [], 0
    keys = [" ".join((t or "").lower().split()) for t in texts]
    for index in range(1, len(keys) + 1):
        if index == len(keys) or keys[index] != keys[start] or not keys[start]:
            if index - start >= minimum and keys[start]:
                found.append((start, index - 1))
            start = index
    return found


# One sighting of a name beside a highlight is a coincidence; two that
# agree are a binding.
BIND_MIN = 2


def bind_names(turns, detections, minimum=BIND_MIN):
    """Names for diarizer labels, from on-screen sightings.

    `detections` are (second, name): a moment the video showed who was
    speaking.  A sighting counts toward the one label whose turn covers that
    second; a second covered by two labels, or by none, counts for nobody.

    A label is named when at least `minimum` sightings agree on one name and
    none names anybody else.  Two names for one label is a conflict, and a
    conflict leaves the name null: a wrong name is worse than none.

    Returns (names, conflicts): names maps label to {"name", "bound_by",
    "sightings"}; conflicts maps label to the sorted names seen.
    """
    seen = {}
    for second, name in detections:
        active = {label for start, end, label in turns if start <= second < end}
        if len(active) == 1 and name:
            counted = seen.setdefault(active.pop(), {})
            counted[name] = counted.get(name, 0) + 1
    names, conflicts = {}, {}
    for label, counted in seen.items():
        if len(counted) > 1:
            conflicts[label] = sorted(counted)
            continue
        name, times = next(iter(counted.items()))
        if times >= minimum:
            names[label] = {"name": name, "bound_by": "highlight",
                            "sightings": times}
    return names, conflicts


UNIT_SECONDS = 60


def speech_units(segments, unit_seconds=UNIT_SECONDS):
    """Group recognized segments into retrieval-sized units.

    A unit is a run of segments with the same speaker label, closed when the
    label changes or when the next segment would carry it past
    `unit_seconds` from its start.  Returns lists of indices into
    `segments`, in order.
    """
    units = []
    for index, segment in enumerate(segments):
        label = (segment.get("speaker") or {}).get("label")
        if units:
            first = segments[units[-1][0]]
            if ((first.get("speaker") or {}).get("label") == label
                    and segment["end"] - first["start"] <= unit_seconds):
                units[-1].append(index)
                continue
        units.append([index])
    return units
