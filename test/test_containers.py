"""The Office readers choose their reader from the bytes, and refuse an
encrypted package.

The bar:

  Encrypted.  A password-protected .xlsx, .docx or .pptx is an OLE2 compound
  file holding an EncryptedPackage stream, under the OOXML extension.  Handed
  to its tool under that extension or under the legacy one (.xls, .doc,
  .ppt), it exits 4, says "encrypted" and names the remedy, and writes no
  tree.  Under the legacy name the bytes used to go to LibreOffice, which
  converted the container's own bytes into a workbook that extracted as a
  clean run with no gaps; a case here would have caught that.

  Not the document it claims.  A compound file holding none of the streams
  the legacy format keeps its content in exits 4 rather than going to the
  converter.

  The bytes win.  A real workbook named .xls is read directly, without a
  converter, and its manifest says it was not converted.  A compound file
  named .xlsx goes to the converter rather than failing as "not a zip".  The
  same for a zip named .doc or .ppt, which reaches the parser and not the
  converter.

The compound files are built here from literal bytes: a header, one FAT
sector, one directory sector and the streams' sectors, and nothing taken
from a real document.  The stream contents are filler.  The tools read the
directory and never a stream, so filler is all a case needs.  That the
tools read these directories at all is shown by the cases themselves: a
directory that did not parse would go to the converter and exit 3, never 4.
"""

import json
import os
import struct

import pytest

import entry

# openpyxl writes the one real workbook below and is pinned in
# test/suite.requirements.txt; imported rather than skipped, by the rule in
# test_xlsx_extract.py.
import openpyxl

SECTOR = 512
FREESECT = 0xFFFFFFFF
ENDOFCHAIN = 0xFFFFFFFE
FATSECT = 0xFFFFFFFD
NOSTREAM = 0xFFFFFFFF
MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

ENCRYPTED = ("EncryptionInfo", "EncryptedPackage")

# Where each tool is pointed, and the stream its legacy format keeps its
# content in.
TOOLS = (
    ("xlsx-extract", ".xlsx", ".xls", "Workbook"),
    ("docx-extract", ".docx", ".doc", "WordDocument"),
    ("pptx-extract", ".pptx", ".ppt", "PowerPoint Document"),
)

# A converter path that does not exist.  A run that reaches for LibreOffice
# exits 3 naming it, so a case can tell "converted" from "read directly"
# without LibreOffice on the host.
NO_SOFFICE = os.path.join(os.sep, "nonexistent", "soffice")


def run(tool, *arguments):
    return entry.invoke(tool, arguments)


def directory_entry(name, kind, child=NOSTREAM, right=NOSTREAM,
                    start=ENDOFCHAIN, size=0):
    encoded = name.encode("utf-16-le") + b"\x00\x00"
    return struct.pack(
        "<64sHBBIII16sI8s8sIQ",
        encoded, len(encoded), kind, 1, NOSTREAM, right, child,
        b"\x00" * 16, 0, b"\x00" * 8, b"\x00" * 8, start, size)


def compound_file(path, streams):
    """A version-3 compound file holding one 4096-byte stream per name.

    4096 bytes is the mini-stream cutoff, so every stream sits in regular
    sectors and the file needs no mini FAT."""
    per_stream = 4096 // SECTOR
    fat = [FATSECT, ENDOFCHAIN]
    entries = [directory_entry("Root Entry", 5,
                               child=1 if streams else NOSTREAM)]
    for number, name in enumerate(streams, start=1):
        first = len(fat)
        fat.extend(range(first + 1, first + per_stream))
        fat.append(ENDOFCHAIN)
        entries.append(directory_entry(
            name, 2, right=number + 1 if number < len(streams) else NOSTREAM,
            start=first, size=4096))
    assert len(fat) <= SECTOR // 4 and len(entries) <= SECTOR // 128
    fat.extend([FREESECT] * (SECTOR // 4 - len(fat)))
    while len(entries) < SECTOR // 128:
        entries.append(b"\x00" * 64 + struct.pack("<HBB", 0, 0, 0)
                       + struct.pack("<III", NOSTREAM, NOSTREAM, NOSTREAM)
                       + b"\x00" * 48)
    header = struct.pack(
        "<8s16sHHHHH6sIIIIIIIII",
        MAGIC, b"\x00" * 16, 0x3E, 3, 0xFFFE, 9, 6, b"\x00" * 6,
        0, 1, 1, 0, 4096, ENDOFCHAIN, 0, ENDOFCHAIN, 0)
    header += struct.pack("<109I", 0, *([FREESECT] * 108))
    filler = bytes((index * 37 + 11) % 256 for index in range(4096))
    with open(path, "wb") as handle:
        handle.write(header)
        handle.write(struct.pack("<%dI" % (SECTOR // 4), *fat))
        handle.write(b"".join(entries))
        handle.write(filler * len(streams))
    return path


def trees(directory):
    return [name for name in os.listdir(directory)
            if os.path.isdir(os.path.join(directory, name))]


@pytest.mark.parametrize("tool,native,legacy,stream", TOOLS)
@pytest.mark.parametrize("named", ("native", "legacy"))
def test_an_encrypted_package_is_refused_under_either_name(
        tmpdir, tool, native, legacy, stream, named):
    if not entry.available(tool):
        pytest.skip(f"{tool} is not available")
    extension = native if named == "native" else legacy
    source = compound_file(os.path.join(str(tmpdir), "locked" + extension),
                           ENCRYPTED)
    code, _, err = run(tool, "--soffice", NO_SOFFICE, source)
    assert code == 4, err
    assert "encrypted" in err
    assert "password" in err
    assert "locked" + extension in err
    assert trees(str(tmpdir)) == []


@pytest.mark.parametrize("tool,native,legacy,stream", TOOLS)
def test_a_compound_file_without_its_content_stream_is_not_converted(
        tmpdir, tool, native, legacy, stream):
    if not entry.available(tool):
        pytest.skip(f"{tool} is not available")
    source = compound_file(os.path.join(str(tmpdir), "hollow" + legacy),
                           ("SummaryInformation",))
    code, _, err = run(tool, "--soffice", NO_SOFFICE, source)
    assert code == 4, err
    assert stream in err
    assert trees(str(tmpdir)) == []


@pytest.mark.parametrize("tool,native,legacy,stream", TOOLS)
def test_a_legacy_binary_under_the_ooxml_name_goes_to_the_converter(
        tmpdir, tool, native, legacy, stream):
    # Before, the OOXML name sent these bytes to the zip reader, which
    # failed with "not a zip file" and exit 4.  Exit 3 naming the missing
    # converter is the converter being reached.
    if not entry.available(tool):
        pytest.skip(f"{tool} is not available")
    source = compound_file(os.path.join(str(tmpdir), "old" + native),
                           (stream,))
    code, _, err = run(tool, "--soffice", NO_SOFFICE, source)
    assert code == 3, err


@pytest.mark.parametrize("tool,native,legacy,stream", TOOLS[1:])
def test_a_zip_under_the_legacy_name_goes_to_the_parser(
        tmpdir, tool, native, legacy, stream):
    # A zip that is no Word or PowerPoint package: the parser refuses it
    # with 4, where the converter would have been missing and exited 3.
    if not entry.available(tool):
        pytest.skip(f"{tool} is not available")
    import zipfile
    source = os.path.join(str(tmpdir), "zipped" + legacy)
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr("readme.txt", "not a package")
    code, _, err = run(tool, "--soffice", NO_SOFFICE, source)
    assert code == 4, err


def test_a_workbook_named_xls_is_read_without_a_converter(tmpdir):
    if not entry.available("xlsx-extract"):
        pytest.skip("xlsx-extract is not available")
    book = openpyxl.Workbook()
    book.active.title = "Master"
    book.active["A1"] = "Application"
    source = os.path.join(str(tmpdir), "renamed.xls")
    book.save(source)
    code, _, err = run("xlsx-extract", "--soffice", NO_SOFFICE, source)
    assert code == 0, err
    with open(os.path.join(str(tmpdir), "renamed", "manifest.json"),
              encoding="utf-8") as handle:
        manifest = json.load(handle)
    assert manifest["source"]["converted"] is False
    assert manifest["source"]["filename"] == "renamed.xls"
