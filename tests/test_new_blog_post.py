"""Tests for scripts/new_blog_post.py."""

from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "new_blog_post.py"


def _load_mod():
    spec = importlib.util.spec_from_file_location("new_blog_post", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_create_post_writes_metadata_and_common_starter(tmp_path: Path) -> None:
    mod = _load_mod()

    path = mod.create_post("report", "AI Harness Engineering", "Beginner to Advanced AI Scientists", "Action", date(2026, 10, 30), tmp_path)

    assert path.name == "report_ai-harness-engineering.md"
    content = path.read_text(encoding="utf-8")
    assert "title: 🏄‍♀️ REPORT → AI Harness Engineering" in content
    assert "subtitle: Beginner to Advanced AI Scientists | Today's word: Action" in content
    assert "date: 2026; 10; 30" in content
    assert '[🎧](https://www.youtube.com/watch?v=replace-with-music) *"[Add a quote connected to this post.]"* — [Author]' in content
    assert "![Replace with image description](/blog/assets/replace-with-image.webp)" in content
    assert "#### ✨ *[Write a concise summary" in content
    assert "moral duty" in content
    assert "living notes" in content
    assert "Further References" in content


def test_body_heading_emojis_are_randomized_but_title_and_rules_stay_fixed(monkeypatch) -> None:
    mod = _load_mod()
    heading_emojis = iter(["🪷", "🪸"])
    monkeypatch.setattr(mod.random, "choice", lambda _options: next(heading_emojis))

    first = mod.render_post("report", "A Title", "Beginner", "Curiosity", date(2026, 1, 2))
    second = mod.render_post("report", "A Title", "Beginner", "Curiosity", date(2026, 1, 2))

    assert "# 🪷 A Title TL;DR" in first
    assert "#### ✨ *[Write a concise summary" in first
    assert "## 🪷 Overview" in first
    assert "## 🪷 Notes and Highlights" in first
    assert "## 🪷 Further References" in first
    assert "# 🪸 A Title TL;DR" in second
    assert "## 🪸 Overview" in second
    assert "## 🪸 Notes and Highlights" in second
    assert "## 🪸 Further References" in second
    assert "title: 🏄‍♀️ REPORT → A Title" in first
    assert "**🤖 If you see a 👾," in first
    assert "**🤖 If you see a ✨," in first


def test_available_heading_emojis_excludes_existing_posts(tmp_path: Path) -> None:
    mod = _load_mod()
    previously_used = mod.HEADING_EMOJIS[:2]
    (tmp_path / "existing.md").write_text(f"# {previously_used[0]} Heading\n## {previously_used[1]} Heading\n", encoding="utf-8")

    available = mod.available_heading_emojis(tmp_path)

    assert all(emoji not in available for emoji in previously_used)
    assert len(available) == len(mod.HEADING_EMOJIS) - 2


def test_heading_emoji_is_shared_within_post_and_never_reused_across_posts(tmp_path: Path, monkeypatch) -> None:
    mod = _load_mod()
    monkeypatch.setattr(mod.random, "choice", lambda options: options[0])

    first = mod.create_post("report", "First", "Beginner", "Word", date(2026, 1, 2), tmp_path)
    second = mod.create_post("report", "Second", "Beginner", "Word", date(2026, 1, 3), tmp_path)
    first_content = first.read_text(encoding="utf-8")
    second_content = second.read_text(encoding="utf-8")
    first_heading = next(line for line in first_content.splitlines() if line.startswith("# "))
    second_heading = next(line for line in second_content.splitlines() if line.startswith("# "))
    first_emoji = first_heading.split()[1]
    second_emoji = second_heading.split()[1]

    assert first_emoji != second_emoji
    assert first_content.count(f"## {first_emoji}") == 3
    assert second_content.count(f"## {second_emoji}") == 3


def test_render_post_errors_when_not_enough_unused_heading_emojis(tmp_path: Path, monkeypatch) -> None:
    mod = _load_mod()
    monkeypatch.setattr(mod, "HEADING_EMOJIS", ("🪷",))
    (tmp_path / "existing.md").write_text("# 🪷 Used already\n", encoding="utf-8")

    try:
        mod.render_post("report", "A Title", "Beginner", "Curiosity", date(2026, 1, 2), posts_dir=tmp_path)
    except ValueError as error:
        assert "Not enough unused heading emojis" in str(error)
    else:
        raise AssertionError("Expected too few available emojis to be rejected")


def test_create_post_does_not_overwrite_existing_file(tmp_path: Path) -> None:
    mod = _load_mod()
    existing = tmp_path / "idea_new-idea.md"
    existing.write_text("keep this\n", encoding="utf-8")

    try:
        mod.create_post("idea", "New Idea", "Beginner", "Curiosity", date(2026, 1, 2), tmp_path)
    except FileExistsError:
        pass
    else:
        raise AssertionError("Expected an existing post to be preserved")

    assert existing.read_text(encoding="utf-8") == "keep this\n"


def test_collective_intelligence_series_metadata_and_numbering(tmp_path: Path) -> None:
    mod = _load_mod()
    series = [
        ("paper_intel.md", "Intermediate to Advanced AI Scientists and Engineers | Today's Word: Solace"),
        ("paper_intel_2.md", "Intermediate to Advanced AI Scientists | Today's word: Infinite"),
        ("paper_intel_3.md", "Intermediate to Advanced AI Scientists and Engineers | Today's word: Home"),
        ("paper_intel_4.md", "Beginner to Advanced AI Scientists and Engineers | Today's word: Sunrise"),
    ]
    for filename, subtitle in series:
        (tmp_path / filename).write_text(f"---\nsubtitle: {subtitle}\n---\n", encoding="utf-8")
    (tmp_path / "paper_intel_draft.md").write_text("---\nsubtitle: Ignore\n---\n", encoding="utf-8")
    (tmp_path / "paper_intel_04.md").write_text("---\nsubtitle: | Today's word: Empty\n---\n", encoding="utf-8")
    (tmp_path / "paper_intel_004.md").write_text("No subtitle metadata\n", encoding="utf-8")

    assert mod.next_series_number(tmp_path) == 5
    assert mod.level_options(tmp_path) == [
        "Intermediate to Advanced AI Scientists",
        "Beginner to Advanced AI Scientists and Engineers",
    ]
    assert mod.number_emoji(5) == "5️⃣"
    assert mod.number_emoji(10) == "1️⃣0️⃣"

    path = mod.create_post(
        "paper", "Harness RSI", "Beginner to Advanced AI Scientists and Engineers", "Flourish",
        date(2026, 12, 4), tmp_path, True, "❓",
    )
    content = path.read_text(encoding="utf-8")
    assert path.name == "paper_intel_5.md"
    assert "title: ❓ PAPER → Collective Intelligence 5️⃣ of ♾️: Harness RSI" in content
    assert "subtitle: Beginner to Advanced AI Scientists and Engineers | Today's word: Flourish" in content
    assert content.rstrip().endswith("#### ⬛️")
    assert "Collective Intelligence 5️⃣ of ♾️: Harness RSI TL;DR" in content


def test_level_options_collect_levels_and_ignore_words_and_non_levels(tmp_path: Path) -> None:
    mod = _load_mod()
    (tmp_path / "a.md").write_text(
        "---\nsubtitle: Rating: 10/10 | Beginner to Advanced AI Scientists | Today's word: Hope\n---\n",
        encoding="utf-8",
    )
    (tmp_path / "b.md").write_text(
        "---\nsubtitle: Beginner to Advanced AI Scientists | Today's word: Action\n---\n",
        encoding="utf-8",
    )
    (tmp_path / "c.md").write_text("---\nsubtitle: In which we learn something.\n---\n", encoding="utf-8")
    (tmp_path / "d.md").write_text("---\nsubtitle: All levels | Today's Word: Curiosity\n---\n", encoding="utf-8")
    (tmp_path / "e.md").write_text("---\nsubtitle: Beginner to Intermediate AI Engineers\n---\n", encoding="utf-8")
    (tmp_path / "f.md").write_text(
        "---\nsubtitle: Intermediate to Advanced AI Scientists and Engineers\n---\n", encoding="utf-8"
    )
    (tmp_path / "g.md").write_text("---\nsubtitle: Beginner to Advanced Physicists\n---\n", encoding="utf-8")

    assert mod.level_options(tmp_path) == [
        "Beginner to Advanced AI Scientists",
        "All levels",
    ]


def test_collective_intelligence_starts_at_one_and_uses_default_emoji(tmp_path: Path) -> None:
    mod = _load_mod()

    path = mod.create_post("paper", "Topic", "Level", "Word", date(2026, 1, 2), tmp_path, True)

    assert path.name == "paper_intel_1.md"
    assert "title: 📊 PAPER → Collective Intelligence 1️⃣ of ♾️: Topic" in path.read_text(encoding="utf-8")


def test_slugify_and_unknown_type_icon() -> None:
    mod = _load_mod()
    assert mod.slugify("Café & AI") == "cafe-ai"
    assert mod.render_post("field note", "A Title", "All levels", "Wonder", date(2026, 1, 2)).startswith(
        "---\ntitle: 📝 FIELD NOTE → A Title\n"
    )
    try:
        mod.slugify("東京")
    except ValueError as error:
        assert str(error) == "Use at least one ASCII letter or digit."
    else:
        raise AssertionError("Expected an empty filename component to be rejected")


def test_prompts_retry_empty_values_and_invalid_dates(monkeypatch) -> None:
    mod = _load_mod()
    answers = iter(["  ", "report", "not-a-date", "2026-10-30"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))

    assert mod.prompt_non_empty("Type") == "report"
    assert mod.prompt_date() == date(2026, 10, 30)


def test_prompt_date_uses_today_when_blank(monkeypatch) -> None:
    mod = _load_mod()
    monkeypatch.setattr("builtins.input", lambda _prompt: "")

    assert mod.prompt_date() == date.today()


def test_prompt_series_choices_retry_and_emoji_defaults(monkeypatch, capsys) -> None:
    mod = _load_mod()
    answers = iter(["invalid", "0", "2", ""])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))

    assert mod.prompt_choice("Subtitle", ["Level 1", "Level 2"]) == "Level 2"
    assert mod.prompt_emoji() == "📊"
    assert "Choose a number" in capsys.readouterr().out


def test_post_type_is_a_numbered_choice(monkeypatch, capsys) -> None:
    mod = _load_mod()
    monkeypatch.setattr("builtins.input", lambda _prompt: "2")

    assert mod.prompt_choice("Post type", mod.POST_TYPES) == "idea"
    output = capsys.readouterr().out
    assert "✨ Post type ✨" in output
    assert "1. report" in output
    assert "2. idea" in output
    assert "3. paper" in output
    assert "4. podcast" in output
    assert "5. book" in output


def test_prompt_series_emoji_and_yes_no(monkeypatch, capsys) -> None:
    mod = _load_mod()
    answers = iter(["?", "y", "", ""])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))

    assert mod.prompt_yes_no("Series?") is True
    assert mod.prompt_yes_no("Series?") is False
    assert mod.prompt_emoji() == "📊"
    assert "Please enter y or n." in capsys.readouterr().out


def test_prompt_choice_rejects_empty_options() -> None:
    mod = _load_mod()
    try:
        mod.prompt_choice("Subtitle", [])
    except ValueError as error:
        assert "No options" in str(error)
    else:
        raise AssertionError("Expected missing options to be rejected")


def test_main_creates_post_and_reports_existing_file(tmp_path: Path, monkeypatch, capsys) -> None:
    mod = _load_mod()
    monkeypatch.setattr(mod, "POSTS_DIR", tmp_path)
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    (tmp_path / "level.md").write_text("---\nsubtitle: Beginner to Advanced AI Scientists\n---\n", encoding="utf-8")
    answers = iter(["2", "New Idea", "1", "Curiosity", "2026-01-02"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))

    mod.main()

    assert "Created" in capsys.readouterr().out
    existing = tmp_path / "idea_new-idea.md"
    assert existing.is_file()

    answers = iter(["2", "New Idea", "1", "Curiosity", "2026-01-02"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))
    try:
        mod.main()
    except SystemExit as error:
        assert error.code == 1
    else:
        raise AssertionError("Expected an existing post to produce a nonzero exit")
    assert "already exists" in capsys.readouterr().out


def test_main_reports_unusable_title(tmp_path: Path, monkeypatch, capsys) -> None:
    mod = _load_mod()
    monkeypatch.setattr(mod, "POSTS_DIR", tmp_path)
    (tmp_path / "level.md").write_text("---\nsubtitle: Beginner to Advanced AI Scientists\n---\n", encoding="utf-8")
    answers = iter(["2", "東京", "1", "Curiosity", "2026-01-02"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))

    try:
        mod.main()
    except SystemExit as error:
        assert error.code == 1
    else:
        raise AssertionError("Expected an unusable filename to produce a nonzero exit")

    assert "Cannot create post:" in capsys.readouterr().out


def test_main_creates_numbered_collective_intelligence_paper(tmp_path: Path, monkeypatch) -> None:
    mod = _load_mod()
    monkeypatch.setattr(mod, "POSTS_DIR", tmp_path)
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    (tmp_path / "paper_intel.md").write_text(
        "---\nsubtitle: Intermediate to Advanced AI Scientists | Today's word: Solace\n---\n",
        encoding="utf-8",
    )
    answers = iter(["3", "yes", "Harness RSI", "1", "❓", "Flourish", "2026-12-04"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))

    mod.main()

    content = (tmp_path / "paper_intel_2.md").read_text(encoding="utf-8")
    assert "title: ❓ PAPER → Collective Intelligence 2️⃣ of ♾️: Harness RSI" in content
    assert content.rstrip().endswith("#### ⬛️")


def test_main_reports_missing_series_subtitles(tmp_path: Path, monkeypatch, capsys) -> None:
    mod = _load_mod()
    monkeypatch.setattr(mod, "POSTS_DIR", tmp_path)
    answers = iter(["3", "y", "Harness RSI"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))

    try:
        mod.main()
    except SystemExit as error:
        assert error.code == 1
    else:
        raise AssertionError("Expected missing subtitle options to exit with an error")

    assert "No options" in capsys.readouterr().out


def test_script_entrypoint_handles_invalid_title(monkeypatch, capsys) -> None:
    spec = importlib.util.spec_from_file_location("__main__", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    answers = iter(["2", "東京", "1", "Curiosity", "2026-01-02"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))
    monkeypatch.setattr("sys.argv", ["new_blog_post.py"])

    try:
        spec.loader.exec_module(mod)
    except SystemExit as error:
        assert error.code == 1
    else:
        raise AssertionError("Expected an unusable filename to exit with an error")

    assert "Cannot create post:" in capsys.readouterr().out


def _posts_dir_with_level(tmp_path: Path, monkeypatch, mod) -> None:
    monkeypatch.setattr(mod, "POSTS_DIR", tmp_path)
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    (tmp_path / "level.md").write_text("---\nsubtitle: Beginner to Advanced AI Scientists\n---\n", encoding="utf-8")


def _no_prompts(monkeypatch) -> None:
    def fail(_prompt):
        raise AssertionError("options mode must not prompt")

    monkeypatch.setattr("builtins.input", fail)


def test_main_with_options_creates_post_without_prompting(tmp_path: Path, monkeypatch, capsys) -> None:
    mod = _load_mod()
    _posts_dir_with_level(tmp_path, monkeypatch, mod)
    _no_prompts(monkeypatch)

    mod.main(["--type", "idea", "--title", " New Idea ", "--level", "Beginner to Advanced AI Scientists",
              "--word", "Curiosity", "--date", "2026-01-02"])

    assert "Created" in capsys.readouterr().out
    content = (tmp_path / "idea_new-idea.md").read_text(encoding="utf-8")
    assert "title: 🧠 IDEA → New Idea" in content
    assert "subtitle: Beginner to Advanced AI Scientists | Today's word: Curiosity" in content
    assert "date: 2026; 01; 02" in content


def test_main_with_options_defaults_to_today(tmp_path: Path, monkeypatch) -> None:
    mod = _load_mod()
    _posts_dir_with_level(tmp_path, monkeypatch, mod)
    _no_prompts(monkeypatch)

    mod.main(["--type", "book", "--title", "Some Book", "--level", "All levels", "--word", "Joy"])

    today = date.today()
    content = (tmp_path / "book_some-book.md").read_text(encoding="utf-8")
    assert f"date: {today.year}; {today.month:02}; {today.day:02}" in content


def test_main_with_options_creates_series_paper(tmp_path: Path, monkeypatch) -> None:
    mod = _load_mod()
    _posts_dir_with_level(tmp_path, monkeypatch, mod)
    _no_prompts(monkeypatch)

    mod.main(["--type", "paper", "--series", "--title", "Harness RSI", "--level", "All levels", "--word", "Flourish"])
    mod.main(["--type", "paper", "--series", "--emoji", "❓", "--title", "More", "--level", "All levels",
              "--word", "Flourish", "--date", "2026-12-04"])

    assert "title: 📊 PAPER → Collective Intelligence 1️⃣ of ♾️: Harness RSI" in (
        tmp_path / "paper_intel_1.md").read_text(encoding="utf-8")
    assert "title: ❓ PAPER → Collective Intelligence 2️⃣ of ♾️: More" in (
        tmp_path / "paper_intel_2.md").read_text(encoding="utf-8")


def test_main_with_options_reports_existing_file(tmp_path: Path, monkeypatch, capsys) -> None:
    mod = _load_mod()
    _posts_dir_with_level(tmp_path, monkeypatch, mod)
    argv = ["--type", "idea", "--title", "Twice", "--level", "All levels", "--word", "Again"]
    mod.main(argv)
    try:
        mod.main(argv)
    except SystemExit as error:
        assert error.code == 1
    else:
        raise AssertionError("Expected an existing post to produce a nonzero exit")
    assert "already exists" in capsys.readouterr().out


def test_list_levels_prints_existing_levels(tmp_path: Path, monkeypatch, capsys) -> None:
    mod = _load_mod()
    _posts_dir_with_level(tmp_path, monkeypatch, mod)

    mod.main(["--list-levels"])

    assert capsys.readouterr().out.strip() == "Beginner to Advanced AI Scientists"
    assert list(tmp_path.glob("*.md")) == [tmp_path / "level.md"]


def test_options_are_validated(tmp_path: Path, monkeypatch, capsys) -> None:
    mod = _load_mod()
    _posts_dir_with_level(tmp_path, monkeypatch, mod)
    full = ["--title", "T", "--level", "All levels", "--word", "W"]
    cases = [
        (["--type", "idea", "--title", "  "], "missing --title, --level, --word"),
        (["--type", "idea", "--series", *full], "--series is only for --type paper"),
        (["--type", "paper", "--emoji", "❓", *full], "--emoji is only for --series"),
        (["--type", "idea", "--date", "tomorrow", *full], "invalid fromisoformat value"),
        (["--type", "poem", *full], "invalid choice"),
    ]
    for argv, message in cases:
        try:
            mod.main(argv)
        except SystemExit as error:
            assert error.code == 2
        else:
            raise AssertionError(f"Expected {argv} to be rejected")
        assert message in capsys.readouterr().err
    assert list(tmp_path.glob("*.md")) == [tmp_path / "level.md"]
