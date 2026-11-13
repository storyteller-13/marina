#!/usr/bin/env python3
"""Create a Markdown blog post starter in public/blog/posts/.

With no options it asks for everything interactively. With options it runs without prompts, e.g.:

    python3 scripts/new_blog_post.py --type idea --title "My Idea" \
        --level "Beginner to Advanced AI Scientists and Engineers" --word "Focus" --date 2026-12-11

`--list-levels` prints the levels already used by existing posts (the interactive menu's choices).
"""

from __future__ import annotations

import argparse
import random
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POSTS_DIR = ROOT / "public" / "blog" / "posts"
TYPE_ICONS = {
    "book": "📚",
    "idea": "🧠",
    "paper": "📊",
    "podcast": "📺",
    "report": "🏄‍♀️",
}
POST_TYPES = ["report", "idea", "paper", "podcast", "book"]
EXCLUDED_LEVEL_OPTIONS = {
    "Beginner to Intermediate AI Engineers",
    "Intermediate to Advanced AI Scientists and Engineers",
    "Beginner to Advanced Physicists",
}
HEADING_EMOJIS = (
    "🪷", "🪸", "🪺", "🪹", "🪵", "🪨", "🪶", "🪽", "🪿", "🫎", "🫏", "🫐", "🫚", "🫛", "🫧", "🪬",
    "🪩", "🪙", "🪪", "🪫", "🪭", "🪮", "🪰", "🪱", "🪳", "🪴", "🪥", "🪤", "🪣", "🪢", "🪡", "🧿",
    "🩻", "🩼", "🩺", "🦤", "🦩", "🦣", "🦥", "🦦", "🦚", "🦢", "🦬", "🐚", "🐌", "🦑", "🐡", "🦐",
    "🦭",
)
COLLECTIVE_INTELLIGENCE_FILE_RE = re.compile(r"^paper_intel(?:_(\d+))?$")


def slugify(value: str) -> str:
    """Make an ASCII filename component from a type or title."""
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_value.lower()).strip("-")
    if not slug:
        raise ValueError("Use at least one ASCII letter or digit.")
    return slug


def series_paths(posts_dir: Path) -> list[tuple[int, Path]]:
    paths = []
    for path in posts_dir.glob("paper_intel*.md"):
        match = COLLECTIVE_INTELLIGENCE_FILE_RE.fullmatch(path.stem)
        if match:
            paths.append((int(match.group(1) or "1"), path))
    return sorted(paths)


def next_series_number(posts_dir: Path) -> int:
    return max((number for number, _path in series_paths(posts_dir)), default=0) + 1


def level_options(posts_dir: Path) -> list[str]:
    options = []
    for path in sorted(posts_dir.glob("*.md")):
        content = path.read_text(encoding="utf-8")
        match = re.search(r"^subtitle:\s*(.+)$", content, re.MULTILINE)
        if match:
            subtitle = re.split(r"\s*\|\s*Today's\s+word:", match.group(1), maxsplit=1, flags=re.IGNORECASE)[0]
            level = re.sub(r"^Rating:\s*[^|]+\|\s*", "", subtitle, flags=re.IGNORECASE).strip()
            if (
                re.match(r"^(Beginner|Intermediate|Advanced|All levels)\b", level, re.IGNORECASE)
                and level not in EXCLUDED_LEVEL_OPTIONS
                and level not in options
            ):
                options.append(level)
    return options


def number_emoji(number: int) -> str:
    return "".join(f"{digit}\ufe0f\u20e3" for digit in str(number))


def available_heading_emojis(posts_dir: Path) -> list[str]:
    existing_posts = "\n".join(path.read_text(encoding="utf-8") for path in posts_dir.glob("*.md"))
    return [emoji for emoji in HEADING_EMOJIS if emoji not in existing_posts]


def render_post(
    post_type: str,
    title: str,
    level: str,
    word: str,
    post_date: date,
    series_number: int | None = None,
    title_emoji: str | None = None,
    posts_dir: Path = POSTS_DIR,
) -> str:
    normalized_type = slugify(post_type)
    type_label = normalized_type.replace("-", " ").upper()
    icon = TYPE_ICONS.get(normalized_type, "📝")
    available_emojis = available_heading_emojis(posts_dir)
    if not available_emojis:
        raise ValueError("Not enough unused heading emojis remain; add more choices to HEADING_EMOJIS.")
    heading_emoji = random.choice(available_emojis)
    if series_number is not None:
        icon = title_emoji or icon
        title = f"Collective Intelligence {number_emoji(series_number)} of ♾️: {title}"
    return f"""---
title: {icon} {type_label} → {title}
subtitle: {level} | Today's word: {word}
date: {post_date.year}; {post_date.month:02}; {post_date.day:02}
---

> [🎧](https://www.youtube.com/watch?v=replace-with-music) *"[Add a quote connected to this post.]"* — [Author]

<br>

![Replace with image description](/blog/assets/replace-with-image.webp)

<br>

#### *Hello there, my anon friend!*

#### *Today, we'll explore **{title}**. [Introduce the topic and explain what this post covers.]*

<br>

As I go over the material, below are my highlights — with a moderate attempt at coherence — for my personal inventory (and perhaps as a way to connect with other friendly AI scientists and builders out there who love talking about the same things). As always, please remember our rules:

**🤖 If you see a 👾, it means I found something particularly cool or learned something new.**
**🤖 If you see a ✨, it means things that are so cool that they need a lil glitter around them.**
**🤖 If these notes look cool to you, it's your ✦moral duty✦ to read the original resources.**
**🤖 Just another blog, but not your usual blog: they're living notes that I change as I fancy.**

<br>

---

# {heading_emoji} {title} TL;DR

<br>

#### ✨ *[Write a concise summary of the post's main points and takeaways.]* ✨

<br>

---

## {heading_emoji} Overview

<br>

[Set the context, introduce the key ideas, and explain why they matter.]

<br>

---

## {heading_emoji} Notes and Highlights

<br>

- 👾 [Add a key insight and link to its original source.]

<br>

---

## {heading_emoji} Further References

<br>

- [Add the original resources consulted.]

### ⬛️
"""


def prompt_non_empty(label: str) -> str:
    while True:
        value = input(f"{label} ✨: ").strip()
        if value:
            return value
        print(f"Oops! {label} cannot be empty. 🌱")


def prompt_date() -> date:
    today = date.today()
    while True:
        value = input(f"📅 Date [YYYY-MM-DD, default {today.isoformat()}]: ").strip()
        if not value:
            return today
        try:
            return date.fromisoformat(value)
        except ValueError:
            print("Please enter a valid date in YYYY-MM-DD format. 🌷")


def prompt_yes_no(label: str) -> bool:
    while True:
        value = input(f"{label} [y/N] 💛: ").strip().lower()
        if value in ("y", "yes"):
            return True
        if value in ("", "n", "no"):
            return False
        print("Please enter y or n. 🌼")


def prompt_choice(label: str, options: list[str]) -> str:
    if not options:
        raise ValueError("No options were found in the existing post subtitles.")
    print(f"\n✨ {label} ✨")
    for index, option in enumerate(options, start=1):
        print(f"  🌱 {index}. {option}")
    while True:
        value = input(f"Pick a number (1-{len(options)}) 🐣: ").strip()
        if value.isdigit() and 1 <= int(value) <= len(options):
            return options[int(value) - 1]
        print(f"Choose a number from 1 to {len(options)}. 🌸")


def prompt_emoji() -> str:
    return input("Title emoji [📊] ✨: ").strip() or "📊"


def create_post(
    post_type: str,
    title: str,
    level: str,
    word: str,
    post_date: date,
    posts_dir: Path,
    collective_intelligence: bool = False,
    title_emoji: str | None = None,
) -> Path:
    series_number = next_series_number(posts_dir) if collective_intelligence else None
    if series_number is not None:
        filename = f"paper_intel_{series_number}.md"
    else:
        filename = f"{slugify(post_type)}_{slugify(title)}.md"
    path = posts_dir / filename
    content = render_post(post_type, title, level, word, post_date, series_number, title_emoji, posts_dir)
    posts_dir.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as post_file:
        post_file.write(content)
    return path


def answers_from_prompts() -> tuple[str, str, str, str, date, bool, str | None]:
    print("\n🍣 Let's make a new blog post! 🌸\n")
    post_type = prompt_choice("Post type", POST_TYPES)
    is_paper = post_type.casefold() == "paper"
    is_series = is_paper and prompt_yes_no("Is this part of the Collective Intelligence series?")
    title = prompt_non_empty("Topic after 'Collective Intelligence …:'" if is_series else "Title")
    title_emoji = None
    level = prompt_choice("Level", level_options(POSTS_DIR))
    if is_series:
        title_emoji = prompt_emoji()
    word = prompt_non_empty("Word of the day")
    post_date = prompt_date()
    return post_type, title, level, word, post_date, is_series, title_emoji


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a blog post starter. Run with no options to be asked interactively.",
    )
    parser.add_argument("--type", dest="post_type", choices=POST_TYPES, help="post type")
    parser.add_argument("--title", help="post title (for --series: the topic after 'Collective Intelligence …:')")
    parser.add_argument("--level", help="audience level, e.g. one printed by --list-levels")
    parser.add_argument("--word", help="word of the day")
    parser.add_argument("--date", dest="post_date", type=date.fromisoformat, help="YYYY-MM-DD (default: today)")
    parser.add_argument("--series", action="store_true", help="paper in the Collective Intelligence series")
    parser.add_argument("--emoji", help="title emoji for a --series paper (default: 📊)")
    parser.add_argument("--list-levels", action="store_true", help="print the levels used by existing posts")
    args = parser.parse_args(argv)
    if args.list_levels:
        return args
    missing = [flag for flag, value in (
        ("--type", args.post_type), ("--title", args.title), ("--level", args.level), ("--word", args.word),
    ) if not (value and value.strip())]
    if missing:
        parser.error(f"missing {', '.join(missing)} (or run with no options to be asked)")
    if args.series and args.post_type != "paper":
        parser.error("--series is only for --type paper")
    if args.emoji and not args.series:
        parser.error("--emoji is only for --series")
    return args


def answers_from_args(args: argparse.Namespace) -> tuple[str, str, str, str, date, bool, str | None]:
    title_emoji = (args.emoji or "📊") if args.series else None
    return (
        args.post_type, args.title.strip(), args.level.strip(), args.word.strip(),
        args.post_date or date.today(), args.series, title_emoji,
    )


def main(argv: list[str] | None = None) -> None:
    try:
        if argv:
            args = parse_args(argv)
            if args.list_levels:
                print("\n".join(level_options(POSTS_DIR)))
                return
            answers = answers_from_args(args)
        else:
            answers = answers_from_prompts()
        post_type, title, level, word, post_date, is_series, title_emoji = answers
        path = create_post(post_type, title, level, word, post_date, POSTS_DIR, is_series, title_emoji)
    except FileExistsError:
        print("A post with that type and title already exists; no file was changed.")
        raise SystemExit(1) from None
    except ValueError as error:
        print(f"Cannot create post: {error}")
        raise SystemExit(1) from None
    print(f"🎉 Created {path.relative_to(ROOT)} ✨")


if __name__ == "__main__":
    main(sys.argv[1:])
