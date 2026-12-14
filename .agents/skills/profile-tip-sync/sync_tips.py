#!/usr/bin/env python3
"""Sync the monthly `> [!TIP]` line in Marina's GitHub profile READMEs with her published posts.

Reads public/blog/posts.json (run `make blog` first), lists every post of the month (default: the
month of the newest post), newest first, and rewrites the "Check out my posts in <Month YYYY>: ..."
line under `> [!TIP]` in each profile README. A Matrix story link at the end of a TIP line is kept.

Dry run by default (prints a diff); pass --write to save the files.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

MARINA = Path(__file__).resolve().parents[3]
OUTREACH = MARINA.parent
SITE = "https://marina.nullstar.fun/blog"
READMES = [
    OUTREACH / "von-steinkirch-github" / "README.md",
    OUTREACH / "storyteller-13-github" / "profile" / "README.md",
    OUTREACH / "future-ai-org-github" / "profile" / "README.md",
]
MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
TIP_LINE = re.compile(r"^> Check out my posts in [A-Z][a-z]+ \d{4}: .*$", re.MULTILINE)
MATRIX_LINK = re.compile(r" · (\[[^\]]+\]\(https://matrix\.nullstar\.fun/[^)]*\))\s*$")


def parse_date(raw: str) -> tuple[int, int, int]:
    y, m, d = (int(x) for x in raw.split(";"))
    return y, m, d


def tip_line(posts: list[dict], year: int, month: int) -> str:
    chosen = [p for p in posts if parse_date(p["date"])[:2] == (year, month)]
    if not chosen:
        sys.exit(f"no published posts in {MONTHS[month - 1]} {year}")
    chosen.sort(key=lambda p: parse_date(p["date"]), reverse=True)
    links = []
    for p in chosen:
        title = p["title"].split("→", 1)[-1].strip()
        links.append(f"[{title}]({SITE}/{p['slug']}.html)")
    return f"> Check out my posts in {MONTHS[month - 1]} {year}: " + " · ".join(links)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--month", help="YYYY-MM (default: month of the newest post)")
    ap.add_argument("--write", action="store_true", help="save the READMEs (default: dry run)")
    args = ap.parse_args()

    posts = json.loads((MARINA / "public" / "blog" / "posts.json").read_text())
    if args.month:
        year, month = (int(x) for x in args.month.split("-"))
    else:
        year, month, _ = max(parse_date(p["date"]) for p in posts)
    new_line = tip_line(posts, year, month)

    status = 0
    for readme in READMES:
        if not readme.exists():
            print(f"!! missing {readme}", file=sys.stderr)
            status = 1
            continue
        text = readme.read_text()
        found = TIP_LINE.findall(text)
        if len(found) != 1:
            print(f"!! {readme}: expected one TIP posts line, found {len(found)}", file=sys.stderr)
            status = 1
            continue
        line = new_line
        story = MATRIX_LINK.search(found[0])
        if story:
            line += " · " + story.group(1)
            if f"{MONTHS[month - 1].lower()}-{year}" not in story.group(1):
                print(f"!! {readme}: Matrix story link is not for {MONTHS[month - 1]} {year}; "
                      "kept as is, ask Marina for the new one", file=sys.stderr)
        updated = TIP_LINE.sub(lambda _m, line=line: line, text)
        if updated == text:
            print(f"== {readme} already up to date")
            continue
        sys.stdout.writelines(difflib.unified_diff(
            text.splitlines(True), updated.splitlines(True), str(readme), str(readme)))
        if args.write:
            readme.write_text(updated)
            print(f"-> wrote {readme}")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
