---
name: profile-tip-sync
description: After a blog post is published on marina.nullstar.fun (a new public/blog/posts/<slug>.md plus `make blog`), update the monthly `> [!TIP]` post list in her three GitHub profile READMEs (von-steinkirch-github, storyteller-13-github, future-ai-org-github). Use every time a post is published or its title or date changes; no separate request needed.
---

# Profile TIP sync

Every published post must show up in the monthly TIP of these READMEs (sibling repos of `marina/`
under `~/src/OUTREACH/`):

| Repo | File |
|---|---|
| `von-steinkirch-github` | `README.md` |
| `storyteller-13-github` | `profile/README.md` (its TIP also ends with the Matrix story of the month) |
| `future-ai-org-github` | `profile/README.md` |

The TIP line looks like:
`> Check out my posts in December 2026: [Title](https://marina.nullstar.fun/blog/<slug>.html) · …`

## Steps

1. Finish the post in marina first: `make blog`, so `public/blog/posts.json` lists it.
2. From `marina/`, preview, then write:

   ```sh
   python3 .agents/skills/profile-tip-sync/sync_tips.py            # dry run: shows the diff
   python3 .agents/skills/profile-tip-sync/sync_tips.py --write
   ```

   It lists every post of the newest post's month (`--month YYYY-MM` for another), newest first, with the
   title after the `→` and the canonical URL from the slug. It keeps the storyteller-13 Matrix story link
   and warns when that link is for another month: ask Marina for the new story link, never guess it.
   Drafts (`public/blog/drafts/`) are never listed.
3. Check the diff: only the TIP line may change. Don't touch the rest of the READMEs.
4. Stage the README in each repo (`git add`). Then commit as each repo's `AGENTS.md` says, but only
   when Marina asks for a commit or amend:
   - Amend only a HEAD that isn't on `origin` yet (`git branch -r --contains HEAD` prints nothing).
     If it is pushed, make a new commit instead (e.g. `chore: update monthly posts tip`) or ask.
   - Respect the commit hash and message rule (`~/.claude/skills/marina-commit/scripts/vanity_hash.py`
     works in any of these repos).
5. **Never push** any of these repos unless Marina explicitly says so in that request.
6. Report which READMEs changed and which repos are staged, committed, or still need a push.
