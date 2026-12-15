"""Local deterministic helpers for Ari's Study Skill."""
from argparse import ArgumentParser
import logging
from pathlib import Path
import sys

import catalog
from documents import pack_pdf
import notes
import preferences


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--verbose", action="store_true", help="show PDF reader warnings")
    command = parser.add_subparsers(dest="action", required=True)
    for name in ("index", "list", "read", "assign", "prefs", "init", "check", "pack", "isbn"):
        p = command.add_parser(name)
        if name == "isbn":
            p.add_argument("value")
            p.add_argument("--online", action="store_true", help="query Open Library by ISBN only")
            continue
        if name == "pack":
            p.add_argument("pdf", type=Path)
            p.add_argument("directory", type=Path)
            p.add_argument("--chunk", type=int, default=0, help="pages per volume")
            continue
        p.add_argument("course", type=Path, help="course output folder")
        if name == "prefs":
            for key, choices in preferences.OPTIONS.items():
                p.add_argument("--"+key, choices=choices)
            selection = p.add_mutually_exclusive_group()
            selection.add_argument("--book", help="user-provided bibliographic information")
            selection.add_argument("--upload", help="indexed TEXTBOOK id")
            selection.add_argument("--no-book", action="store_true")
            p.add_argument("--verified-with", help="verified edition and source")
            p.add_argument("--exercise-source", help="verified question locator")
        if name == "assign":
            p.add_argument("--source", required=True)
            p.add_argument("--pages", required=True)
            p.add_argument("--chapter", required=True)
        if name == "index":
            p.add_argument("inputs", nargs="+", type=Path)
            p.add_argument("--role", choices=["COURSE", "TEXTBOOK", "EXAM", "ERROR"])
            p.add_argument("--refresh", action="store_true")
        if name in ("read", "list"):
            p.add_argument("--source", help="e.g. S001")
        if name == "list":
            p.add_argument("--details", action="store_true")
        if name == "read":
            p.add_argument("--pages", help="physical pages, e.g. 1,4-6")
            p.add_argument("--chapter", help="case-insensitive substring")
            p.add_argument("--raw", action="store_true")
            p.add_argument("--format", choices=["md", "json"], default="md")
            p.add_argument("--limit", type=int, default=6)
            p.add_argument("--skip", type=int, default=0)
        if name in ("init", "check"):
            p.add_argument("--chapters", type=int, required=True)
    a = parser.parse_args()
    if not a.verbose:
        logging.getLogger("pypdf").setLevel(logging.ERROR)
    if a.action == "isbn":
        if a.online:
            print(catalog.encode(notes.lookup(a.value)).decode())
        else:
            print(notes.isbn(a.value), "校验位正确，尚需核对书目和版次")
    elif a.action == "prefs":
        kwargs = {k: v for k, v in vars(a).items() if k not in ("action", "course", "verbose")}
        print(preferences.summary(preferences.update(a.course, **kwargs)))
    elif a.action == "pack":
        pack_pdf(a.pdf, a.directory, a.chunk)
    elif a.action == "index":
        catalog.index(a.course, a.inputs, a.role, a.refresh)
    elif a.action == "list":
        catalog.summary(a.course, a.source, a.details)
    elif a.action == "assign":
        catalog.assign(a.course, a.source, a.pages, a.chapter)
    elif a.action == "read":
        catalog.read(a.course, a.source, a.pages, a.chapter, a.raw, a.format, a.limit, a.skip)
    else:
        getattr(notes, a.action)(a.course, a.chapters)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    try:
        main()
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
