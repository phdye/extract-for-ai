#!/usr/bin/env python3
"""Render an Outlook message into a file tree an AI agent can read.

Usage:
  msg-extract [options] <message>...
  msg-extract -h | --help
  msg-extract -V | --version

Arguments:
  <message>                 A .msg file.

Options:
  -o, --output DIR          Parent directory for the per-message output
                            trees.  [default: the directory holding
                            <message>]
  -f, --force               Replace an existing output tree not written by
                            this tool.
      --no-force            Refuse to touch such a tree.  [default]
  -n, --dry-run             Report what would be written; write nothing.
      --no-dry-run          Write.  [default]
  -r, --redact              Omit person-naming metadata from manifest.json.
                            The sender and recipients stay in message.md,
                            where they are the message rather than metadata
                            about it.  [default]
      --no-redact           Keep it.
      --source              Keep a copy of the message as source.msg.
      --no-source           Do not; the original is usually beside the
                            tree.  [default]
      --attachments         Write attachments to attachment/.  [default]
      --no-attachments      Skip them; index them in the manifest only.
      --headers             Keep the full internet header block.  [default]
      --no-headers          Drop it; the manifest still names the parties.
      --strict              Exit 5 when the run recorded any gap.
      --no-strict           A gap does not change the exit code.  [default]
      --json                Emit the run report as JSON on stdout.
      --no-json             Human-readable report.  [default]
  -v, --verbose             More detail; repeatable.
  -t, --terse               Minimal output.
  -q, --quiet               Errors only.
  -d, --debug               Trace output; implies --verbose.
      --no-verbose          Refuse a verbose level set in the environment.
      --no-terse            Refuse a terse level set in the environment.
      --no-quiet            Refuse a quiet level set in the environment.
      --no-debug            Refuse a debug level set in the environment.
      --color WHEN          auto | always | never.  [default: auto]
      --no-color            Alias for --color never.
      --if-changed          Leave a tree alone when it was written by this
                            version of this tool, from a source with this
                            digest, under these options.  --force wins.
      --no-if-changed       Re-extract regardless.  [default]
      --timestamp WHEN      What generator.generated says: seconds since the
                            epoch, or an ISO 8601 date and time.  Pin it and
                            two runs over an unchanged document write
                            identical trees.  Below this option sits
                            SOURCE_DATE_EPOCH, and below that the clock.
                            [default: the clock]
      --config FILE         Read this configuration file and no other.
      --config-stop MODE    Where the search for project files stops.
                            [default: ownership,home]
  -h, --help                This text; exit 0.
  -V, --version             Version; exit 0.

Volume and format are separate axes:
  Volume decides how much this tool says about the run, on stderr: --quiet,
  --terse, the default, --verbose, --debug.  Format decides the shape of the
  run report on stdout: prose, or --json.  Neither silences the other.
  `-q --json` still writes the whole report, because the report is a result
  and volume governs diagnostics only; `-v` without `--json` still writes
  prose.  Results go to stdout and diagnostics to stderr, at every level.

  `--output` diverges from the option standard on purpose, and the exception
  is deliberate rather than an oversight: it names the parent directory the
  output trees are created in, not a destination to write.  One run takes
  many <message> arguments and each gets its own tree, named for the message, so an
  option naming a single destination could not express the ordinary case.

Environment:
  Every option above has an MSG_EXTRACT_<OPTION> counterpart, uppercased with
  dashes as underscores (MSG_EXTRACT_OUTPUT, MSG_EXTRACT_ATTACHMENTS, ...).
  Precedence: command line, environment, configuration file, built-in default.
  MSG_EXTRACT_CONFIG and MSG_EXTRACT_CONFIG_STOP are --config and
  --config-stop.

Configuration files:
  Read least specific first; each overrides only the keys it sets.

    /etc/msg-extract.conf
    <dir>/msg-extract/config.toml
    <dir>/msg-extract/conf.d/*.toml
        for each <dir> in $XDG_CONFIG_DIRS, the first entry last
        [default: /etc/xdg]
    ~/.msg-extract.toml
    $XDG_CONFIG_HOME/msg-extract/config.toml
    $XDG_CONFIG_HOME/msg-extract/conf.d/*.toml
        [default: ~/.config]
    .msg-extract.toml in the working directory and each parent the
        walk reaches, the nearest last

  Each file is TOML, keyed by the option names with underscores:

    attachments = false
    source = true

  A flag takes true or false, a path a string, and every other option a string
  or an integer.  A relative path is taken from the directory of the file that
  sets it.  An unknown key, or a value of the wrong type, is exit 2 naming the
  file.  ~ is $HOME when it is set.

  --config FILE, or MSG_EXTRACT_CONFIG, replaces the whole stack rather than
  adding to it: the named file is the entire configuration, unlike git's -c.
  Either is named on stderr whenever it takes effect.

  --config-stop MODE, or MSG_EXTRACT_CONFIG_STOP, bounds the walk for project
  files: a comma-separated set, stopping at the first reached.  ownership
  stops below a directory someone else could write; mount below a change of
  filesystem; project at a .git or .hg; group at a .msg-extract-root sentinel,
  or as project where there is none; home at $HOME; depth:N N levels up; root
  nowhere, and only alone.  config_stop cannot be set from a file, and one
  there is ignored with a warning.  A Windows interpreter cannot check
  ownership, and says so whenever a project file is read.

  -v names each file as it is read; --json lists them under "config".

Exit codes:
  0  success                      2  usage error
  1  general failure              4  a message could not be parsed
                                  5  gaps were recorded, under --strict

Output tree, one directory per message:

  <slug>/
    message.md         headers and body: the file to read first
    manifest.json      provenance, parties, dates, attachment index
    attachment/*       what the message carried, under its own filename

A .msg is an OLE compound file, not text, and three things about it decide
whether the tree is worth anything.

The body exists in up to three forms -- plain, RTF and HTML -- and they are
not always the same text.  The plain body is preferred because it is what
the sender typed; the HTML one is taken only when there is no plain body,
and the manifest records which was used so a reader knows whether markup was
flattened underneath it.

A thread is not a message.  A reply carries the whole conversation quoted
beneath it, so a hundred messages in a thread hold the first message a
hundred times.  Nothing is deduplicated here -- that would be the tool
deciding what a reader may see -- but the quoted depth is measured and
recorded, which is enough to sort originals from echoes.

An attachment may itself be a message.  Outlook nests them, and one that is
saved under a name Windows will not take, or under no name at all, is
written by index rather than skipped.
"""

import os
import re
import shutil
import sys


from . import __version__
from . import common
from .common import SourceError


PROG = "msg-extract"
ENV_PREFIX = "MSG_EXTRACT_"
MARKER = ".msg-extract"
BODY = "message.md"
NATIVE = (".msg",)

# `> ` at the head of a line, and Outlook's own `-----Original Message-----`.
QUOTED_LINE = re.compile(r"^\s*>", re.M)
QUOTE_BANNER = re.compile(
    r"^\s*(-{2,}\s*Original Message\s*-{2,}|_{10,}|From:\s)", re.M | re.I)

UNSAFE_IN_FILENAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_name(name, fallback):
    """A filename Windows will accept, or the fallback.

    An attachment can arrive named `AUX`, or `report:final.xlsx`, or with no
    name at all.  Writing it by index beats dropping it."""
    if not name:
        return fallback
    cleaned = UNSAFE_IN_FILENAME.sub("_", name).strip(" .")
    stem = os.path.splitext(cleaned)[0].upper()
    reserved = {"CON", "PRN", "AUX", "NUL"} | {
        "%s%d" % (p, n) for p in ("COM", "LPT") for n in range(1, 10)}
    if not cleaned or stem in reserved:
        return fallback
    return cleaned[:120]


def address_of(entry):
    """`Name <box@example>` from whatever extract_msg hands back."""
    if entry is None:
        return ""
    text = getattr(entry, "formatted", None) or str(entry)
    return text.strip()


def parties(message):
    return {
        "sender": address_of(message.sender),
        "to": address_of(message.to),
        "cc": address_of(message.cc),
        "bcc": address_of(message.bcc),
    }


def body_of(message, console, gaps):
    """(text, which form it came from).

    The plain body is what the sender typed.  The HTML one is a rendering of
    it, and taking that when a plain body exists flattens markup into the
    text for no gain."""
    plain = message.body
    if plain and plain.strip():
        return plain, "plain"
    html = None
    try:
        raw = message.htmlBody
        html = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw
    except Exception as error:                                # noqa: BLE001
        gaps.record(common.unit("message", None), "htmlBody", "read", error,
                    scope="message")
        html = None
    if html and html.strip():
        console.detail("no plain body; falling back to the HTML one")
        gaps.declare(
            common.unit("message", None), "body", "plain text",
            "the message carries no plain body; this one is its HTML with "
            "the markup stripped, so emphasis, tables and links are gone",
            scope="message")
        return re.sub(r"<[^>]+>", " ", html), "html"
    gaps.declare(common.unit("message", None), "body", "any form",
                 "the message carries no body in any form", scope="message")
    return "", "none"


def quoted_depth(text):
    """How much of this message is the conversation under it.

    Not removed: a hundred replies in a thread hold the first message a
    hundred times, and deciding which copy a reader may see is not this
    tool's call.  Measured, so originals can be sorted from echoes."""
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return {"lines": 0, "quoted_lines": 0, "quote_banners": 0}
    return {
        "lines": len(lines),
        "quoted_lines": len(QUOTED_LINE.findall(text)),
        "quote_banners": len(QUOTE_BANNER.findall(text)),
    }


def read_attachments(message, console):
    found = []
    for index, attachment in enumerate(message.attachments, start=1):
        name = getattr(attachment, "longFilename", None) or \
            getattr(attachment, "shortFilename", None)
        # A nested message has no filename and its payload is a Message.
        data = getattr(attachment, "data", None)
        nested = not isinstance(data, (bytes, bytearray)) and data is not None
        fallback = "%02d-attachment%s" % (index, ".msg" if nested else ".bin")
        found.append({
            "index": index,
            "name": safe_name(name, fallback),
            "declared_name": name or "",
            "nested_message": nested,
            "bytes": len(data) if isinstance(data, (bytes, bytearray)) else 0,
            "data": data,
        })
    return found


def message_markdown(message, body, form, attachments, options):
    party = parties(message)
    lines = ["# %s" % (message.subject or "(no subject)"), ""]
    lines.append("| | |")
    lines.append("|---|---|")
    lines.append("| Date | %s |" % common.md_escape_cell(str(message.date or "")))
    for label in ("sender", "to", "cc", "bcc"):
        if party[label]:
            lines.append("| %s | %s |" % (label.capitalize(),
                                          common.md_escape_cell(party[label])))
    if attachments:
        lines.append("| Attachments | %d |" % len(attachments))
    lines.append("")
    if form == "html":
        lines.append("*No plain body; the text below is the HTML one with "
                     "its markup removed.*")
        lines.append("")
    elif form == "none":
        lines.append("*This message has no body.*")
        lines.append("")
    if body:
        lines.append(body.strip())
        lines.append("")
    if attachments:
        lines.append("## Attachments")
        lines.append("")
        for item in attachments:
            note = " (a message)" if item["nested_message"] else ""
            lines.append("- `%s`%s" % (item["name"], note))
        lines.append("")
    if options.headers:
        header = getattr(message, "header", None)
        if header:
            lines.append("## Internet headers")
            lines.append("")
            lines.append("```")
            lines.append(str(header).strip())
            lines.append("```")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def write_tree(destination, source, message, body, form, attachments,
               options, console, gaps):
    if options.source:
        shutil.copy2(source, os.path.join(destination, "source.msg"))
    common.write_text(os.path.join(destination, "message.md"),
                      message_markdown(message, body, form, attachments,
                                       options))
    if not options.attachments or not attachments:
        return []
    folder = os.path.join(destination, "attachment")
    os.makedirs(folder, exist_ok=True)
    written = []
    for item in attachments:
        data = item["data"]
        target = os.path.join(folder, item["name"])
        try:
            if isinstance(data, (bytes, bytearray)):
                with open(target, "wb") as handle:
                    handle.write(data)
            elif item["nested_message"]:
                data.save(customPath=folder, customFilename=item["name"])
            else:
                # Neither bytes nor a nested message.  extract-msg hands back
                # a shape this tool does not know how to write, and the
                # attachment is simply not in the tree.
                gaps.declare(
                    common.unit("attachment", name=item["name"]),
                    item["declared_name"] or item["name"], "payload",
                    "the library returned neither bytes nor a nested "
                    "message for this attachment", scope="attachment")
                continue
        except Exception as error:                            # noqa: BLE001
            console.warn("attachment %s: %s" % (item["name"], error))
            gaps.record(common.unit("attachment", name=item["name"]),
                        item["declared_name"] or item["name"], "write", error,
                        scope="attachment")
            continue
        written.append({"attachment": item["name"],
                        "declared_name": item["declared_name"],
                        "nested_message": item["nested_message"],
                        "bytes": item["bytes"]})
        gaps.uninterpreted(common.unit("attachment", name=item["name"]),
                           item["name"],
                           "an attachment; its content is not in the body",
                           scope="attachment")
    return written


def write_manifest(destination, source, message, body, form, attachments,
                   written, options, console, gaps):
    party = parties(message)
    if options.redact:
        console.debug("omitting the parties from the manifest")
        party = {name: "" for name in party}
    manifest = common.manifest_core(PROG, __version__, source, NATIVE, gaps,
                                    BODY)
    manifest.update({
        "message": {
            "subject": message.subject or "",
            "date": str(message.date or ""),
            "message_id": getattr(message, "messageId", "") or "",
            "body_form": form,
            # The file as written, not the text that went into it, so the
            # number means what every other tool's means.  This tree has one
            # markdown file and no unit array, so the body is the unit.
            "characters": common.measure_units(destination,
                                               [{"markdown": BODY}]),
            "thread": quoted_depth(body),
            "parties": party,
            "attachment_count": len(attachments),
        },
        "attachments": written or [
            {"attachment": a["name"], "declared_name": a["declared_name"],
             "nested_message": a["nested_message"], "bytes": a["bytes"],
             "written": False}
            for a in attachments],
    })
    common.write_json(os.path.join(destination, "manifest.json"), manifest)
    return manifest


def extract_one(source, options, console):
    import extract_msg

    if not os.path.isfile(source):
        raise SourceError(f"{source}: no such file")
    console.info(os.path.basename(source))

    try:
        message = extract_msg.openMsg(source)
    except Exception as error:                                # noqa: BLE001
        raise SourceError(f"{source}: {error}", common.EXIT_PARSE)

    try:
        gaps = common.Gaps()
        body, form = body_of(message, console, gaps)
        attachments = read_attachments(message, console)

        # The subject names the tree.  A folder saved out of a mailbox holds
        # messages whose filenames differ only in a timestamp, and the
        # subject is what a reader would look for.
        stem = common.slugify(message.subject or
                              os.path.splitext(os.path.basename(source))[0])
        destination = os.path.join(
            options.output or os.path.dirname(os.path.abspath(source)), stem)

        if options.dry_run:
            console.info(f"  would write {destination}")
            return {"source": source, "destination": destination,
                    "dry_run": True}

        # Later than the other six: this tree is named for the message's
        # subject, so the destination is not known until the message is
        # open.  Opening a .msg is cheap; writing the tree is not.
        current = common.current_tree(source, destination, MARKER, PROG,
                                      __version__, options, console)
        if current is not None:
            return current

        common.prepare_destination(destination, MARKER, PROG, __version__,
                                   options.force, console, BODY)
        written = write_tree(destination, source, message, body, form,
                             attachments, options, console, gaps)
        manifest = write_manifest(destination, source, message, body, form,
                                  attachments, written, options, console,
                                  gaps)
    finally:
        message.close()

    thread = manifest["message"]["thread"]
    console.info("  %d chars (%s body), %d attachment(s), %d quoted line(s)"
                 % (len(body), form, len(attachments), thread["quoted_lines"]))
    if form == "none":
        console.warn("%s: no body in any form" % os.path.basename(source))
    return {
        "source": source,
        "destination": destination,
        "body_form": form,
        # The manifest's number, so the report and the tree agree.
        "characters": manifest["message"]["characters"],
        "attachments": len(written),
        "quoted_lines": thread["quoted_lines"],
        "gaps": len(gaps),
        "sha256": manifest["source"]["sha256"],
    }


def main(argv=None):
    return common.run(PROG, __version__, ENV_PREFIX, __doc__, "<message>",
                      extract_one,
                      requires=(("extract_msg", "extract-msg"),),
                      flags_on=("attachments", "headers"),
                      flags_off=("source",), argv=argv)


if __name__ == "__main__":
    sys.exit(main())
