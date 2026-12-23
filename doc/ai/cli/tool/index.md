# One tool's own page

Read when: you know which of the seven tools you are running and need what it
alone does, or you are running one of the two commands above them.

The shared interface -- options, environment, configuration files, exit
codes, the run report -- is one level up and holds for every tool. A page
here carries only what its tool adds: what it reads, its own options, the
programs or libraries it needs, and the gaps it records.

Two of the pages here are not extractors: `extract-for-ai`, which hands each
file to the tool that reads it, and `extract-for-ai-map`, which writes the
map above the trees. They keep the shared option set and write no tree of
their own.

<!-- route-table:begin -->
| Read when | Page |
|---|---|
| you are running accdb-extract on an Access database, or want what it alone does: tables, saved queries, the ODBC driver. | [accdb.md](accdb.md) |
| you have a folder of mixed documents rather than one file, or want the map that sits above the trees. | [dispatch.md](dispatch.md) |
| you are running docx-extract on a Word document, or want what it alone does: sections, tracked changes, legacy .doc conversion. | [docx.md](docx.md) |
| you want the map above a set of trees, or are checking that a committed one is current. | [map.md](map.md) |
| you are running msg-extract on an Outlook message, or want what it alone does: headers, bodies, attachments. | [msg.md](msg.md) |
| you are running pdf-extract, or want what it alone does: rendered drawings as PNG and SVG, OCR of scanned pages, page geometry. | [pdf.md](pdf.md) |
| you are running pptx-extract on a deck, or want what it alone does: slides, notes, legacy .ppt conversion. | [pptx.md](pptx.md) |
| you are running screencast-extract on a screen recording, or want what it alone does: OCR of screens, transcription, speakers, rebuilt documents. | [screencast.md](screencast.md) |
| you are running xlsx-extract on a workbook, or want what it alone does: sheets as CSV, formulas, the cell ceiling, the sampling of a large sheet. | [xlsx.md](xlsx.md) |
<!-- route-table:end -->
