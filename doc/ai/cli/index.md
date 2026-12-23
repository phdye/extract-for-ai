# The command line

Read when: you are about to run one of the seven tools, or you have just run
one and want to know what it told you.

Seven programs, one interface. Learning one teaches all seven, and the
pages here describe the shared part once rather than seven times. The
per-tool pages under `tool/` carry only what is not shared.

## Route

<!-- route-table:begin -->
| Read when | Page |
|---|---|
| a run stopped short of the whole document, or you are pointing a tool at something large and want to know what it will do. | [ceiling.md](ceiling.md) |
| a tool is using a setting you did not pass, you want a setting to hold for every run, or you are deciding what a project directory should carry. | [config.md](config.md) |
| you are setting defaults for a batch, or a tool is behaving as though you passed an option you did not. | [environment.md](environment.md) |
| a run exited non-zero and you have to decide what to do about it. | [exit-code.md](exit-code.md) |
| you need the shape of a command, or you are running a batch. | [invoke.md](invoke.md) |
| you need to know what an option does, or whether a tool has it. | [option.md](option.md) |
| you are parsing the tool's output, or deciding between `--json` and the tree. | [report.md](report.md) |
| you know what you want and not which options say it. | [task.md](task.md) |
| you know which of the seven tools you are running and need what it alone does, or you are running one of the two commands above them. | [tool/index.md](tool/index.md) |
<!-- route-table:end -->

## The shortest useful summary

    <name>-extract [options] <document>...

One tree per document, written beside the document unless `--output` names
a parent directory. Exit 0 on success. A tool never merges into an existing
tree; it replaces its own and refuses one it did not write.

    docx-extract report.docx           # writes report/
    pdf-extract --strict *.pdf         # exit 5 if anything was unreadable
    msg-extract --json mail/*.msg      # machine-readable run report
