"""Measure whether the tree `pdf-extract` writes without --ocr is the tree
1.2.0 wrote, apart from what 1.3.0 added, for the last clause of
verification criterion 5 of doc/proposal/reading-pixels-and-describing-them.md.

Two trees of the same document, one from the package at the release before
the change and one from the checkout, are compared file by file.  What
1.3.0 added is named here and set aside: rendered pages and figures under
asset/, the bundles under context/, the evidence under ocr/, the manifest
keys that describe them, the gap rows that declare them, and the lines of
markdown that link them.  Everything else must match byte for byte.
Verdicts are words; the counts beside them are context.

    python tree_compat.py --old DIR --new DIR
"""
import argparse
import json
import os
import re
import sys

VERSION = "1.0"
# Files 1.3.0 adds: a directory, or an asset by name.
ADDED_DIRS = ("context", "ocr")
ADDED_ASSET = re.compile(r"^\d{3}-(page\.png|fig-\d{2}\.(png|svg))$")
# Keys whose value names the run rather than the document.
VOLATILE = {"generator"}


def files_of(root):
    found = {}
    for base, _, names in os.walk(root):
        for name in names:
            path = os.path.join(base, name)
            found[os.path.relpath(path, root).replace(os.sep, "/")] = path
    return found


def is_added(relative):
    parts = relative.split("/")
    if parts[0] in ADDED_DIRS:
        return True
    return parts[0] == "asset" and bool(ADDED_ASSET.match(parts[-1]))


def manifest_view(path):
    """The manifest with the entries 1.3.0 adds set aside: assets, gap rows
    and description records that name a new asset, and the generator."""
    with open(path, encoding="utf-8") as handle:
        manifest = json.load(handle)
    manifest.pop("generator", None)
    if "assets" in manifest:
        manifest["assets"] = [a for a in manifest["assets"]
                              if not ADDED_ASSET.match(a.get("asset", ""))]
    if "gaps" in manifest:
        manifest["gaps"] = [g for g in manifest["gaps"]
                            if not ADDED_ASSET.match(str(g.get("object", "")))]
    if "descriptions" in manifest:
        manifest["descriptions"] = {
            k: v for k, v in manifest["descriptions"].items()
            if not ADDED_ASSET.match(v.get("asset", ""))}
    for page in manifest.get("pages", []):
        if isinstance(page.get("assets"), list):
            page["assets"] = [a for a in page["assets"]
                              if not ADDED_ASSET.match(str(a))]
    return manifest


def marker_view(path):
    """The marker without the version it names."""
    with open(path, encoding="utf-8") as handle:
        return re.sub(r"pdf-extract \d+\.\d+\.\d+", "pdf-extract N",
                      handle.read())


def holds(old, new, path, added, changed):
    """Every value the old manifest had is in the new one unchanged; keys
    the new one adds are collected, not faulted."""
    if isinstance(old, dict) and isinstance(new, dict):
        for key in new:
            if key not in old:
                added.add("%s.%s" % (path, key) if path else key)
        for key, value in old.items():
            if key not in new:
                changed.append("%s.%s: removed" % (path, key))
            else:
                holds(value, new[key], "%s.%s" % (path, key) if path
                      else key, added, changed)
    elif isinstance(old, list) and isinstance(new, list):
        if len(old) != len(new):
            changed.append("%s: %d entries, now %d" % (path, len(old),
                                                     len(new)))
        for index, (a, b) in enumerate(zip(old, new)):
            holds(a, b, "%s[%d]" % (path, index), added, changed)
    elif old != new:
        changed.append("%s: %r, now %r" % (path, old, new))


def markdown_view(path):
    with open(path, encoding="utf-8") as handle:
        lines = handle.read().split("\n")
    return [l for l in lines
            if l.strip()
            and not any(ADDED_ASSET.match(t) for t in re.findall(
                r"\d{3}-(?:page\.png|fig-\d{2}\.(?:png|svg))", l))
            and "as SVG" not in l]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--old", required=True)
    parser.add_argument("--new", required=True)
    args = parser.parse_args()
    old, new = files_of(args.old), files_of(args.new)
    removed = sorted(set(old) - set(new))
    added = sorted(set(new) - set(old))
    unexpected = [a for a in added if not is_added(a)]
    print("files  old %d  new %d  added %d  removed %d"
          % (len(old), len(new), len(added), len(removed)))
    for name in added:
        print("  added    %s%s" % (name, "" if is_added(name)
                                   else "  UNEXPECTED"))
    for name in removed:
        print("  removed  %s" % name)
    print("verdict  q15_files_removed=%s" % ("none" if not removed else
                                             "some"))
    print("verdict  q15_files_added=%s"
          % ("only the new assets, context and ocr" if not unexpected
             else "unexpected"))
    same, differ = [], []
    for name in sorted(set(old) & set(new)):
        if name == "manifest.json":
            added_keys, changed = set(), []
            holds(manifest_view(old[name]), manifest_view(new[name]), "",
                  added_keys, changed)
            a, b = [], changed
            names = sorted({re.sub(r"\[\d+\]", "[]", k)
                            for k in added_keys})
            print("  manifest keys added: %s"
                  % (", ".join(names) if names else "none"))
        elif name.endswith(".md"):
            a, b = markdown_view(old[name]), markdown_view(new[name])
        elif name == ".pdf-extract":
            a, b = marker_view(old[name]), marker_view(new[name])
        else:
            with open(old[name], "rb") as h1, open(new[name], "rb") as h2:
                a, b = h1.read(), h2.read()
        (same if a == b else differ).append(name)
        if a != b:
            print("  differs  %s" % name)
            if name == "manifest.json":
                for line in b:
                    print("    " + line[:200])
            elif name.endswith(".md"):
                import difflib
                for line in difflib.unified_diff(a, b, lineterm="", n=0):
                    print("    " + line)
    print("compared  %d files, %d identical, %d differ"
          % (len(same) + len(differ), len(same), len(differ)))
    print("verdict  q15_common_files=%s"
          % ("identical" if not differ else "differ"))
    print("verdict  q15_tree=%s"
          % ("compatible" if not differ and not removed and not unexpected
             else "changed"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
