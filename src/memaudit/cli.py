"""Command line: ``memaudit [check|how] [assistant:]FILE...``."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

from . import __version__
from .checks import HIGH, Audit, audit, profile
from .read import ASK_PROMPT, HOW_TO, read_all

COMMANDS = ("check", "how")


class Style:
    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def _wrap(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.enabled else text

    def bold(self, text: str) -> str:
        return self._wrap("1", text)

    def dim(self, text: str) -> str:
        return self._wrap("2", text)

    def red(self, text: str) -> str:
        return self._wrap("31", text)

    def yellow(self, text: str) -> str:
        return self._wrap("33", text)

    def green(self, text: str) -> str:
        return self._wrap("32", text)


def _style(stream) -> Style:
    if os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb":
        return Style(False)
    return Style(bool(os.environ.get("FORCE_COLOR")) or (hasattr(stream, "isatty") and stream.isatty()))


def _short(text: str, width: int) -> str:
    return text if len(text) <= width else text[: width - 1] + "…"


def _date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"not a date (use YYYY-MM-DD): {value}") from exc


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="memaudit",
        description="Check what ChatGPT, Claude, Gemini and other assistants remember about you: sensitive data, "
        "contradictions, stale facts and duplicates. Name files as assistant:path, e.g. chatgpt:memories.txt.",
    )
    parser.add_argument("--version", action="version", version=f"memaudit {__version__}")
    sub = parser.add_subparsers(dest="command")
    check = sub.add_parser("check", help="audit memory lists (default)")
    check.add_argument("files", nargs="*", help="memory lists: text, Markdown, JSON or CSV, optionally as assistant:path")
    check.add_argument("--today", type=_date, help="date used to judge stale memories (default: today)")
    check.add_argument("--checklist", action="store_true", help="print what to delete in each assistant")
    check.add_argument("--profile", type=Path, metavar="FILE", help="write one clean memory file to paste anywhere")
    check.add_argument("--keep-sensitive", action="store_true", help="keep sensitive memories in --profile")
    check.add_argument("--json", action="store_true", help="print JSON instead of a report")
    sub.add_parser("how", help="how to copy your memories out of each assistant")
    return parser


def _line(style: Style, assistant: str, text: str, reason: str) -> str:
    return f"  {assistant:<9} {_short(text, 62):<62}  {style.dim(reason)}"


def report(result: Audit, style: Style) -> str:
    counts = {}
    for m in result.memories:
        counts[m.assistant] = counts.get(m.assistant, 0) + 1
    out = [
        style.bold("memaudit")
        + style.dim(f" · {len(result.memories)} memories from " + ", ".join(f"{a} ({n})" for a, n in counts.items())),
        "",
    ]
    high = [f for f in result.of("sensitive") if f.severity == HIGH]
    review = [f for f in result.of("sensitive") if f.severity != HIGH]
    sections = [
        (style.red(f"Delete now ({len(high)})"), [(f.memories[0], f.title.replace("mentions ", "")) for f in high]),
        (
            style.yellow(f"Sensitive, decide if it should stay ({len(review)})"),
            [(f.memories[0], f.title.replace("mentions ", "")) for f in review],
        ),
        (style.yellow(f"Probably out of date ({len(result.of('stale'))})"), [(f.memories[0], f.detail) for f in result.of("stale")]),
    ]
    for title, rows in sections:
        if rows:
            out.append(style.bold(title))
            out += [_line(style, m.assistant, m.text, reason) for m, reason in rows]
            out.append("")
    conflicts = result.of("conflict")
    if conflicts:
        out.append(style.bold(style.yellow(f"Assistants disagree about you ({len(conflicts)})")))
        out += [f"  {c.detail}" for c in conflicts]
        out.append("")
    dupes = result.of("duplicate")
    if dupes:
        out.append(style.bold(f"Saved twice ({len(dupes)})"))
        out += [_line(style, d.memories[0].assistant, d.memories[0].text, f"+{len(d.memories) - 1} more like it") for d in dupes]
        out.append("")
    if result.shared:
        out.append(
            style.dim(
                f"{len(result.shared)} facts are remembered by more than one assistant, for example: "
                f'"{_short(result.shared[0][0].text, 50)}".'
            )
        )
    if not result.findings:
        out.append(style.green("Nothing to fix: no sensitive data, contradictions or stale facts found."))
    out.append(style.green("Next: ") + "--checklist for what to delete in each app, --profile me.md for one clean file.")
    return "\n".join(out)


def checklist(result: Audit) -> str:
    out = []
    for assistant, items in result.to_delete().items():
        out.append(f"## {assistant}: {len(items)} to delete or fix")
        out += [f'- [ ] "{m.text}" ({reason})' for m, reason in items]
        out.append("")
    return "\n".join(out) if out else "Nothing to delete."


def to_json(result: Audit) -> str:
    def mem(m):
        return {"assistant": m.assistant, "text": m.text, "file": m.origin, "line": m.line}

    data = {
        "memories": len(result.memories),
        "findings": [
            {"kind": f.kind, "severity": f.severity, "title": f.title, "detail": f.detail, "memories": [mem(m) for m in f.memories]}
            for f in result.findings
        ],
        "shared": [[mem(m) for m in group] for group in result.shared],
        "to_delete": {a: [{**mem(m), "reason": r} for m, r in items] for a, items in result.to_delete().items()},
    }
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def how() -> str:
    lines = ["How to copy your memories out of each assistant:", ""]
    lines += [f"  {name:<8} {text}" for name, text in HOW_TO.items()]
    lines += [
        "",
        "Prompt to paste in a new chat:",
        "",
        f"  {ASK_PROMPT}",
        "",
        "Save each answer as a text file and run:  memaudit chatgpt:chatgpt.txt claude:claude.txt gemini:gemini.txt",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] not in COMMANDS and argv[0] not in ("-h", "--help", "--version"):
        argv.insert(0, "check")
    args = _parser().parse_args(argv)
    if args.command is None:
        _parser().print_help()
        return 0
    if args.command == "how":
        print(how())
        return 0
    if not args.files:
        raise SystemExit("memaudit: give at least one memory list. Run `memaudit how` to see how to get them.")
    try:
        memories = read_all(args.files)
    except (OSError, ValueError) as exc:
        raise SystemExit(f"memaudit: {exc}") from exc
    result = audit(memories, args.today)
    if args.profile:
        args.profile.write_text(profile(result, args.keep_sensitive), encoding="utf-8")
    if args.json:
        sys.stdout.write(to_json(result))
    elif args.checklist:
        print(checklist(result))
    else:
        print(report(result, _style(sys.stdout)))
    if args.profile:
        print(f"Wrote {args.profile}", file=sys.stderr)
    return 1 if any(f.severity == HIGH for f in result.findings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
