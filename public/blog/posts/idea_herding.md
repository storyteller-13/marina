---
title: 🧠 IDEA → Herding My Coding Agents on Omarchy
subtitle: Intermediate to Advanced AI Engineers | Today's word: Herd · Herde · むれ · עֵדֶר
date: 2026; 12; 11
---

#### *Today, we'll walk through the multi-agent setup I now run on [my Omarchy box](https://marina.nullstar.fun/blog/idea_omarchy_security.html) with **[Herdr](https://herdr.dev)**, another nice terminal workspace manager for coding agents. The source is in [**my Omarchy repo**](https://github.com/future-ai-org/omarchy_stuff/blob/main/stuff/herdr.md).*

<br>

In [**my last report on multi-agent SWE**](https://marina.nullstar.fun/blog/report_multi_agents.html), I argued that isolation is solved and that the bottleneck is now human attention: knowing which agent is working, which one is waiting for you, and which one is done. This post is the sequel to those thoughts.

<br>

As always, please remember our rules:

**🤖 If you see a 👾, it means I found something particularly cool or learned something new.**
**🤖 If you see a ✨, it means things that are so cool that they need a lil glitter around them.**
**🤖 If these notes look cool to you, it's your ✦moral duty✦ to read the original resources.**
**🤖 Just another blog, but not your usual blog: they're living notes that I change as I fancy.**

<br>

:::ps
Everything below was checked against Herdr 0.9.5 (`herdr --help`, `herdr api schema --json` and `herdr config check`) in December 2026. Herdr moves fast, so check the field names on your version before trusting my [`jq`](https://jqlang.org/) paths.
:::

<br>

---

# 🐑 Herding TL;DR

<br>

#### ✨ *Herdr detects Claude Code, Codex, Pi, OpenCode, and friends inside panes, tracks whether each is working, blocked, done, or idle, and answers in `JSON`.* ✨

#### ✨ *So a serious multi-agent setup doesn't need a framework, just shell scripts that call `herdr agent start`, `herdr agent prompt --wait`, and `herdr worktree create`.* ✨

<br>

- Agents hand work to each other through files, never by reading each other's screens, and approvals stay on, so every "blocked" agent turns into a notification for a human.

<br>

| Piece | Key | What it does |
| :--- | :--- | :--- |
| **Hub** | `prefix+a` | a gum menu in a Herdr popup: every action below from one key |
| **Switch** | `prefix+j` | an attention queue: a fuzzy-searchable [fzf](https://github.com/junegunn/fzf) list of all agents, blocked first, with a live preview of each screen |
| **Agent beside me** | `prefix+alt+c/x/p/o` | Claude Code, Codex, Pi or OpenCode in a split, same directory |
| **Review** | `prefix+alt+r` | a second opinion on my uncommitted diff from another model family |
| **Plan** | hub | a task planner turns a rough goal into one crew task or a list of fleet tasks, then launches it |
| **Crew** | hub | planner → builder → reviewer in one tab, looping until the reviewer approves |
| **Council** | hub | every agent answers the same question independently, then a judge writes one verdict |
| **Fleet** | hub | one task = one branch = one worktree = one Herdr workspace = one agent |
| **Focus** | `prefix+alt+1..9` | jump to agent 1 to 9, in the sidebar's order |
| **Status** | tab bar | 🙋 blocked · ⚙️ working · ✅ done, refreshed every 3 seconds |

<br>

- The hub is only a menu, not a pattern.
- Crew, council, and fleet are the three shapes of multi-agent work, and they differ in how the agents share the job:

| | Agents | Work | What I get back |
| :--- | :--- | :--- | :--- |
| **Crew** | three, one after another | one task, planned, built, and reviewed in rounds | an uncommitted diff the reviewer approved, mine to commit |
| **Council** | every installed agent at once, then a judge | one question, answered independently | one answer per agent plus a `verdict.md`, and no code changes |
| **Fleet** | one per task, all at once | many independent tasks, each in its own worktree | one committed branch per task (`agent/<slug>`) |

<br>

- In short, the crew is several agents on one thing in sequence and gives me code.
- The council is several agents on one question in parallel and gives me a decision.
- The fleet gives each agent its own task in parallel and gives me branches.

<br>

---

## 🐑 Why Herdr

<br>

- Herdr looks like [tmux](https://singularity.nullstar.fun/tmux-shortcuts-cheatsheet.html) at first glance (workspaces, tabs, panes, a prefix key), and Omarchy's default config even maps tmux's sessions, windows and panes onto it one to one.
- The difference is that it is built around the agents living in the panes:

1️⃣ 👾 **It knows the state of every agent.** The sidebar shows each agent as working, blocked (an approval or a question), done or idle, and with the official hooks installed (`herdr integration install claude`, `codex`, `pi`, `opencode`) those states come straight from the agent instead of being guessed from the screen.
2️⃣ 👾 **Everything is a CLI call that returns JSON.** `herdr agent list`, `herdr pane split --direction right --no-focus`, `herdr agent read <name> --source recent-unwrapped`. Agents get stable names (`plan-ab12`), so scripts and other agents can target them.
3️⃣ 👾 **`agent prompt --wait` is the whole orchestration primitive.** It types the prompt, presses enter, and returns when the agent settles back to idle, done or blocked. If the agent never starts working, it says so (`agent_prompt_stalled`) instead of hanging.
4️⃣ 👾 **Worktrees are first-class.** `herdr worktree create --branch agent/<task>` makes the checkout *and* a workspace for it, and hands back the pane to start an agent in.
5️⃣ 👾 **It ships a skill for agents.** `herdr --skill` prints the instructions an agent needs to drive Herdr itself, including the safety rules (never close what you didn't create, never answer a dialog without asking).

<br>

---

## 🐑 The Hub and the Switch

<br>

- Herdr's `[[keys.command]]` can open a command as a popup over the current layout, so `prefix+a` opens a small [gum](https://github.com/charmbracelet/gum) menu:

```
🐑 herdr · omarchy
> 🔀  jump to an agent
  🤖  agent beside me
  🔍  review my diff (second opinion)
  📝  tplan: plan a goal into crew or fleet tasks
  🧭  crew: plan → build → review
  🏛️  council: ask every agent, a judge decides
  🌳  fleet: one worktree per task
```

<br>

- The menu is titled with the folder I'm in, and arrows plus `enter` pick.
- Jump, agent beside me, and review run right away.
- Tplan, crew, council, and fleet first open an editor for the goal, task, or question (`ctrl+d` sends, `esc` cancels).
- Crew, council, and fleet pre-fill that editor with their template (`task.md`, `question.md`, `TASKS.txt`), and sending a template unchanged cancels.
- Then the job runs in a new `🎼 conductor` pane under the one I was in, and the popup closes so I can watch the agents work.

<br>

- The switch (`prefix+j`) is the piece I use the most.
- It's an fzf list built from `herdr agent list`, sorted as an attention queue: 🙋 blocked first, then ✅ done, ⚙️ working, and 💤 idle.
- The preview pane shows the last 60 lines of the selected agent's screen (`herdr agent read`).
- `enter` jumps to it, and `ctrl-p` sends it a prompt without leaving the list:

```bash
herdr agent list | jq -r '
  def rank: {"blocked":0,"done":1,"working":2,"unknown":3,"idle":4}[.agent_status] // 5;
  .result.agents | sort_by(rank) | .[]
  | [(.name // .pane_id), .agent_status, .agent, .pane_id] | @tsv'
```

<br>

---

## 🐑 The Crew

<br>

- The crew is the centerpiece:

```
┌──────────────┬──────────────┐
│              │ builder      │      1. planner   reads task.md         → writes plan.md   (no code edits)
│ planner      ├──────────────┤      2. builder   implements plan.md    → writes build-N.md (no commit)
│              │ reviewer     │      3. reviewer  reads the git diff    → writes review-N.md
└──────────────┴──────────────┘         VERDICT: APPROVE → done, the diff is mine to commit
                                        VERDICT: CHANGES → back to 2 with the review (3 rounds max)
```

<br>

- The planner and the reviewer are Claude Code, and the builder is Codex.
- Each step is one call:

```bash
turn "$B" "You are the BUILDER in a three-agent crew. Implement $rel/plan.md in this repo. \
Run the verification commands from the plan. Do not commit. When done, write $rel/build-$round.md ..."
[[ -s $crew/build-$round.md ]] || die "builder finished without writing $rel/build-$round.md"
```

<br>

- `turn` is `herdr agent prompt --wait` plus one extra rule: if the agent comes back **blocked**, ping me and keep waiting until it moves again.

```bash
turn() {
  local name=$1 prompt=$2 status
  herdr agent prompt "$name" "$prompt" --wait --timeout 2700000 >/dev/null || true
  while :; do
    status=$(herdr agent get "$name" | jq -r '.result.agent.agent_status')
    case $status in
      idle|done) return 0 ;;
      blocked)   herdr notification show "🙋 $name is waiting for you" --sound request
                 herdr agent wait "$name" --until idle --until done --until working ;;
      *)         herdr agent wait "$name" ;;
    esac
  done
}
```

<br>

- Each agent writes a named Markdown file (`.crew/<id>/plan.md`, `review-2.md`).
- The reviewer's file must start with `VERDICT: APPROVE` or `VERDICT: CHANGES`, which is the whole control flow: `head -n1 | grep -q 'VERDICT: APPROVE'`.

<br>

- The script is the conductor, so I can read its log while the three agents work in their tab.
- After every step, it checks that the file it asked for exists and isn't empty.
- An agent that "finishes" without writing its file stops the crew, instead of handing the next agent nothing.
- 👾 The planner may explore the whole repo but may only write `plan.md`: the goal, the files to change, numbered steps, the exact commands to verify, and the risks.
- The builder follows the plan literally, so the plan is where the thinking goes.
- The builder never commits.
- The reviewer never edits code, and style nits alone are no reason to block.
- When the crew approves, the diff sits uncommitted in my tree, and committing it is my call.
- After three rounds without approval, it pings me and hands over the last review.
- The roles are env vars: `CREW_PLANNER`, `CREW_BUILDER`, `CREW_REVIEWER`, and `CREW_ROUNDS`.
- The first time an agent starts in a new repo, it often stops at a trust or login dialog.
- `herdr agent start` then fails with `agent_not_ready`, so the script pings me and waits until I answer it.

<br>

:::info Inside .crew/
```
.crew/a3f9/
├── task.md       ← me
├── plan.md       ← planner
├── build-1.md    ← builder, round 1
├── review-1.md   ← reviewer: VERDICT: CHANGES
├── build-2.md    ← builder, round 2
└── review-2.md   ← reviewer: VERDICT: APPROVE
```

1️⃣ **`task.md`**: my task, copied as is from the hub editor, a `-f` file, or the task planner.
2️⃣ **`plan.md`**: the planner's plan, which the builder follows literally, so it's the first file to read when a crew goes wrong.
3️⃣ **`build-N.md`**: what the builder changed, ran, and couldn't do in round N, while the real work is the uncommitted diff.
4️⃣ **`review-N.md`**: the verdict on the first line, then findings as `file:line`, what's wrong, and what to do.

- Each run gets a random 4-character id, which also names its tab (`crew:a3f9`) and its agents (`plan-a3f9`, `build-a3f9`, `review-a3f9`).
- The first run in a repo adds `.crew/` to `.git/info/exclude`, a local `.gitignore` that is never committed.
- When it's done, `git diff` shows the work, and `git add -p` keeps it, or `git restore .` throws it away.
- Nothing cleans up the notes, so `rm -rf .crew/a3f9` is mine to run.
- The agents stay open in the crew tab for follow-ups, like `herdr agent prompt review-a3f9 "why line 42?"`.
- `.council/<id>/` and `.tplan/<id>/` work the same way.
:::

<br>

---

## 🐑 The Council

<br>

- The parallel part is bash.
- Every `turn` goes to the background and `wait` collects them.

```bash
for i in "${!kinds[@]}"; do
  turn "${names[i]}" "Answer the question in $rel/question.md ... Write your answer to $rel/${kinds[i]}.md ..." &
done
wait
```

<br>

- Every member gets its own column and answers at the same time.
- Members may read files and run read-only commands, but they may not change anything.
- 👾 Each one is told that the others are answering too and that it won't see them, so the answers stay independent.
- Each answer ends with what would change the agent's mind.
- Then the judge checks the claims that matter against the code and writes `verdict.md`:

1️⃣ **Best answer**: the answer in a few lines.
2️⃣ **Agreement**: where the agents agree.
3️⃣ **Disagreement**: where they disagree and who is right, with evidence.
4️⃣ **Blind spots**: what all of them missed.

<br>

- By default, the council is every installed agent (up to four), with Claude as the judge (`COUNCIL` and `COUNCIL_JUDGE` override both).

<br>

---

## 🐑 The Fleet

<br>

- The fleet is the classic pattern from my last post, now in about 40 lines: for each `slug: what to do`, create a branch and a worktree with `herdr worktree create`, start an agent in the pane it hands back, give it the task, and move on.

```bash
herdr-fleet "auth-tests: add tests for the login flow" "api-docs: document the v2 endpoints"
herdr-fleet -f TASKS.txt --watch
```

<br>

- With `--watch`, the script stays and pings me as each agent finishes.
- The slug becomes the branch (`agent/<slug>`), the workspace label, and the agent's name.
- Each agent works only in its worktree, runs the tests, and commits on its branch.
- It replies with three lines: what changed, how it was verified, and what is left.
- Worktrees keep the agents apart while they work, not when I merge, which is why the tasks must touch different files.
- `FLEET_AGENT` picks the agent and `FLEET_BASE` picks the base branch.

<br>

---

## 🐑 The Task Planner

<br>

- Most of the work is picking the right shape for a task:

| The task | Pattern |
| :--- | :--- |
| a rough goal I haven't split yet | **tplan**, which picks crew or fleet |
| one change that has to be right | **crew** |
| a question: a design choice, a bug hunt, "why is this slow" | **council** |
| many small changes that don't touch the same files | **fleet** |
| a diff I already wrote | **review** |

<br>

- `herdr-tplan` puts a planner beside me (Claude, or whatever `TPLAN_AGENT` says).
- It reads `.tplan/<id>/goal.md` and the code, and it may write nothing outside `.tplan/<id>/`.
- It writes exactly one of two files:

1️⃣ **`task.md`**: from the crew template (task, context with the real file paths, done when), when it is one change or the parts depend on each other.
2️⃣ **`TASKS.txt`**: from the fleet template, when the goal splits into 2 to 8 independent tasks, one self-contained `slug: what to do` per line, with no two tasks touching the same file.

<br>

- 👾 Each fleet line has to be self-contained, because each fleet agent sees only its own line.
- Then it pings me, shows the file, and asks: 🚀 launch it, ✏️ edit it first in `$EDITOR`, or 🛑 stop here (the planner stays open for questions).

```bash
herdr-tplan "make the blog build faster and add tests for the RSS feed"
TPLAN_AGENT=codex herdr-tplan -f goal.md
```

<br>

---

## 🐑 The Config

<br>

- On top of Omarchy's tmux-style config (prefix `ctrl+space`), the additions that turn the sidebar into an attention queue and send notifications through mako:

```toml
[ui]
agent_panel_sort = "priority"
status_indicators = "symbols"
show_agent_labels_on_pane_borders = true
tab_bar_right = [
  { type = "zoom" },
  { type = "command", command = "~/.local/bin/herdr-status", interval_seconds = 3, timeout_seconds = 2 },
  { type = "hostname" },
]

[ui.toast]
delivery = "system"

[session]
resume_agents_on_restore = true

[[keys.command]]
key = "prefix+a"
type = "popup"
command = "~/.local/bin/herdr-hub"
description = "Agents: hub"
width = "70%"
height = "60%"
```

<br>

- My own prefix is `alt+space`, and everything else from Omarchy's config stays as it is.
- The rest of my additions: focus agents by their place in the sidebar, two rows per agent in the sidebar, sounds on, and worktrees in one folder:

```toml
[keys]
focus_agent = "prefix+alt+1..9"

[ui.sidebar.agents]
rows = [["state_icon", "agent", "workspace"], ["terminal_title_stripped"]]

[ui.sound]
enabled = true

[worktrees]
directory = "~/.herdr/worktrees"
```

<br>

- Reload with `prefix+q` or `herdr server reload-config`.
- `herdr config check` validates the file before you reload it, and it's honest about conflicts: bind something to a key that's already taken and it tells you which binding it kept and which one it disabled.
- The full config, with every binding, is in [**the repo**](https://github.com/future-ai-org/omarchy_stuff/blob/main/stuff/herdr.md).

<br>

---

## 🐑 Install

<br>

```bash
sudo pacman -S --needed jq fzf gum
bash ~/src/SCIENCE/omarchy/scripts/herdr/install.sh
herdr integration install claude
herdr integration install codex
herdr integration install pi
herdr integration install opencode
herdr integration status
```

<br>

1️⃣ **Dependencies**: `jq`, `fzf`, and `gum` (Omarchy already ships them; this is just in case).
2️⃣ **Scripts**: `install.sh` links them into `~/.local/bin`, with no root and nothing else touched.
3️⃣ **Hooks**: the official integrations, so Herdr gets exact working, blocked, and done states instead of guessing from the screen.

<br>

- Then merge the config above into `~/.config/herdr/config.toml` and reload.

<br>

---

## 🐑 The Herdr App

<br>

- The scripts above drive the Herdr TUI.
- They don't run from a desktop app pane, which doesn't set `HERDR_ENV`, and the `herdr` CLI they call talks to the TUI's server anyway.
- To use them from the app, I run `herdr` in a free app pane, from inside the project folder, and then use `prefix+a` or the scripts inside it.
- The Herdr desktop app (`herdr-app`) is a different thing: it redraws its whole window from files in `~/.config/herdr-app/`.
- On every start, it writes an `AGENTS.md` there that explains all of those files, and it tells any agent to read `AGENTS.local.md` too.
- 👾 So my rules for changing the window live in that local file, every agent gets the same ones, and my repos don't carry a 95 KB guide around:

| File | What it does |
| :--- | :--- |
| `~/.config/herdr-app/AGENTS.local.md` | the shared rules: my setup, how to change things safely, taste and ideas, and a log every agent appends to (Herdr never overwrites it) |
| `~/.codex/AGENTS.md`, `~/.config/opencode/AGENTS.md`, `~/.pi/agent/AGENTS.md` | one line pointing each agent to `~/.config/herdr-app` when I ask for a change to the window |

<br>

- I also wrote two mods for the app.
- Both read local files only, through a small `scan.py` with a cache in `~/.cache/`: no network, and never `auth.json` or credentials.

| Mod | What it does |
| :--- | :--- |
| **usage-strip** | a 24px bar at the bottom of the window with token use for Claude (current 5h block, today, and 7 days) and the last rate-limit reading for Codex, refreshed every 60 seconds |
| **session-history** | a **History** button beside **Files** and **Changes** that opens a panel of past Claude Code and Codex sessions, searchable, and resumes one in a new tab in its folder |

<br>

:::info JSONL and JSONL trees
```
{"uuid":"a1","parentUuid":null,"type":"user"}
{"uuid":"b2","parentUuid":"a1","type":"assistant"}
{"uuid":"c3","parentUuid":"b2","type":"user"}
{"uuid":"c4","parentUuid":"b2","type":"user"}
```

1️⃣ **JSONL**: one JSON object per line, so a new record is one appended line and the file is never rewritten.
2️⃣ **Crash-safe and streamable**: a crash loses at most the last line, and `tail -f`, `grep`, `wc -l`, and `jq -c` work line by line on files of any size.
3️⃣ **Tree**: each line points to its parent (`uuid` and `parentUuid` in Claude Code), so the flat log holds a tree of conversations.
4️⃣ **Branches**: an edit, retry, or rewind appends new lines under an earlier parent (`c3` and `c4` above), and no branch is ever deleted.

- To show one conversation, index the lines by `uuid`, pick a leaf, and walk the parents back to the root.
- Reading the file top to bottom interleaves the branches, which is the usual surprise when parsing session logs.
:::

<br>

- Claude Code keeps no quota percentage locally, so the Claude numbers are estimates from `~/.claude/projects/**/*.jsonl`, marked with `~`.
- The Codex numbers are what the server last logged in `~/.codex/sessions`: % used, reset time, how old the reading is, and the plan.
- Session history resumes with `claude --resume <id>` or `codex --no-daemon resume <id>`, and it marks running Claude sessions so they aren't resumed twice.
- To install, copy both folders into `~/.config/herdr-app/mods/`, check them, and clone the `main` layout (never edit `main` itself):

```bash
cp -r herdr-app/mods/usage-strip herdr-app/mods/session-history ~/.config/herdr-app/mods/
herdr-app check ~/.config/herdr-app/mods/usage-strip
herdr-app check ~/.config/herdr-app/mods/session-history
herdr-app do layout.clone '{"name":"main","as":"main-sessions"}'
```

<br>

- Then add the two blocks to the clone: the strip replaces the empty 8px `work-bottom` spacer in the work column, and the history panel is the last child of the `sheet` row:

```json
{ "id": "usage", "type": "block", "content": { "mod": "usage-strip" }, "size": { "px": 24 } }

{ "id": "history", "type": "block", "content": { "mod": "session-history" },
  "size": { "px": 360 }, "min": 260, "max": 640, "hidden": true }
```

<br>

- And bind a key to the panel in `~/.config/herdr-app/keys.json`, under `global`:

```json
"ctrl-shift-h": "layout.toggle:history"
```

<br>

- The mod code is in [**the repo**](https://github.com/future-ai-org/omarchy_stuff/tree/main/herdr-app/mods).

<br>

---

## 🐑 The Scripts

<br>

- Here is the full code of every script, as it is in [**the repo**](https://github.com/future-ai-org/omarchy_stuff/tree/main/scripts/herdr).
- They refuse to run outside Herdr (no `HERDR_ENV` or `HERDR_SOCKET_PATH`), the same rule as `herdr --skill`.
- No `--dangerously-*` flags anywhere: approvals stay on.

<br>

- `lib.sh`: shared helpers, sourced by every other script and never run on its own (`start`, `turn`, `split`, `new_tab`, and `ignore_locally` live here).

```bash
# shellcheck shell=bash
# lib.sh: shared helpers for the herdr-* scripts. Sourced, never run.
#
# Every script works from two places:
#   - a normal herdr pane (HERDR_ENV=1, HERDR_PANE_ID is the calling pane)
#   - a [[keys.command]] popup (HERDR_ACTIVE_PANE_ID / HERDR_ACTIVE_PANE_CWD point at the pane under it)

set -euo pipefail

die()  { printf '\033[31m✗ %s\033[0m\n' "$*" >&2; exit 1; }
say()  { printf '\033[35m▸\033[0m %s\n' "$*" >&2; }
ok()   { printf '\033[32m✓\033[0m %s\n' "$*" >&2; }

need() { for c in "$@"; do command -v "$c" >/dev/null || die "missing: $c"; done; }
need herdr jq

# Refuse to drive a herdr session from outside it (same rule as `herdr --skill`).
if [[ "${HERDR_ENV:-}" != 1 && -z "${HERDR_SOCKET_PATH:-}" ]]; then
  die "not inside herdr: run me from a herdr pane or a herdr key binding"
fi

# The pane we act next to, and its directory.
ANCHOR="${HERDR_ACTIVE_PANE_ID:-${HERDR_PANE_ID:-}}"
HERE="${HERDR_ACTIVE_PANE_CWD:-$PWD}"

# Agent kinds I actually have installed, in order of preference.
installed_kinds() {
  local k
  for k in claude codex pi opencode gemini copilot; do
    command -v "$k" >/dev/null && printf '%s\n' "$k"
  done
  return 0
}

# Short random id, so names from two runs never collide (agent names: [a-z][a-z0-9_-]{0,31}).
short_id() { printf '%04x' "$(( (RANDOM << 15 | RANDOM) % 65536 ))"; }

# Turn free text into a branch/agent-safe slug.
slugify() {
  printf '%s' "$1" | tr '[:upper:]' '[:lower:]' | tr -cs 'a-z0-9' '-' | sed 's/^-*//; s/-*$//' | cut -c1-24
}

# herdr returns JSON on stdout; errors are JSON on stderr with exit 1.
h() { herdr "$@"; }

# split <pane> <right|down> <cwd> -> prints the new pane id
split() {
  h pane split "$1" --direction "$2" --cwd "$3" --no-focus | jq -r '.result.pane.pane_id'
}

# new_tab <label> <cwd> -> prints the root pane id of a new, focused tab
new_tab() {
  h tab create --cwd "$2" --label "$1" --focus | jq -r '.result.root_pane.pane_id'
}

# start <name> <kind> <pane> [agent args...]: start an agent and wait until it takes input
start() {
  local name=$1 kind=$2 pane=$3; shift 3
  say "starting $kind as '$name' in $pane"
  if ! h agent start "$name" --kind "$kind" --pane "$pane" --timeout 60000 -- "$@" >/dev/null; then
    # agent_not_ready: usually a trust/login dialog on first run. Hand it to me and wait.
    h notification show "🙋 $name needs you to start" --body "answer its startup dialog" --sound request >/dev/null || true
    h agent wait "$name" --until idle --until done >/dev/null
  fi
}

# turn <name> <prompt>: one full agent turn. If the agent stops at an approval or question,
# ping me and keep waiting until it is idle/done again, then return.
turn() {
  local name=$1 prompt=$2 status
  h agent prompt "$name" "$prompt" --wait --timeout "${TURN_TIMEOUT_MS:-2700000}" >/dev/null || true
  while :; do
    status=$(h agent get "$name" | jq -r '.result.agent.agent_status')
    case $status in
      idle|done) return 0 ;;
      blocked)
        h notification show "🙋 $name is waiting for you" --body "approval or question in its pane" --sound request >/dev/null || true
        h agent wait "$name" --until idle --until done --until working >/dev/null || true ;;
      *) h agent wait "$name" >/dev/null || true ;;
    esac
  done
}

# Keep the handoff folder out of git without touching tracked files.
ignore_locally() {
  local dir=$1 exclude
  exclude=$(git -C "$HERE" rev-parse --git-path info/exclude 2>/dev/null) || return 0
  [[ $exclude = /* ]] || exclude="$HERE/$exclude"
  grep -qxF "$dir/" "$exclude" 2>/dev/null || printf '%s/\n' "$dir" >>"$exclude"
}

notify() { h notification show "$1" --body "${2:-}" --sound "${3:-done}" >/dev/null || true; }
```

<br>

- `herdr-hub`: the gum menu behind `prefix+a`.

```bash
#!/usr/bin/env bash
# herdr-hub: one key (prefix+a) for the whole multi-agent setup: a gum menu in a herdr popup.
# Quick things run right here; long ones (crew, council, fleet) get their own conductor pane
# below the pane I was in, so the popup closes and I can watch them work.
#
# Usage: herdr-hub      (bound to a popup in config.toml)
source "$(dirname "$(readlink -f "$0")")/lib.sh"
need gum
bin=$(dirname "$(readlink -f "$0")")

# Run a long command in a new pane under the current one, in the same directory.
conduct() {
  local pane
  pane=$(split "$ANCHOR" down "$HERE")
  h pane rename "$pane" "🎼 conductor" >/dev/null || true
  h pane run "$pane" "$(printf '%q ' "$@")" >/dev/null
}

# Ask for multi-line text and save it to a file the scripts read (no quoting games).
# An optional template from templates/ pre-fills the editor; sending it unchanged cancels.
ask_file() {
  local f value=""
  [[ -n ${3:-} && -f $bin/templates/$3 ]] && value=$(<"$bin/templates/$3")
  f=$(mktemp --suffix .md "${TMPDIR:-/tmp}/herdr-XXXX")
  gum write --width 80 --height 14 --header "$1" --placeholder "$2 (ctrl+d to send, esc to cancel)" \
    --value "$value" >"$f" || exit 0
  [[ -s $f && $(<"$f") != "$value" ]] || exit 0
  printf '%s' "$f"
}

pick=$(gum choose --header "🐑 herdr · $(basename "$HERE")" \
  "🔀  jump to an agent" \
  "🤖  agent beside me" \
  "🔍  review my diff (second opinion)" \
  "📝  tplan: plan a goal into crew or fleet tasks" \
  "🧭  crew: plan → build → review" \
  "🏛️  council: ask every agent, a judge decides" \
  "🌳  fleet: one worktree per task") || exit 0

case $pick in
  *jump*)    exec "$bin/herdr-switch" ;;
  *beside*)  kind=$(installed_kinds | gum choose --header "which agent?") || exit 0
             exec "$bin/herdr-agent" "$kind" ;;
  *review*)  exec "$bin/herdr-review" ;;
  *tplan*)   f=$(ask_file "📝 tplan goal" "what do you want done? the planner splits it")
             conduct "$bin/herdr-tplan" -f "$f" ;;
  *crew*)    f=$(ask_file "🧭 crew task" "what should the crew build?" task.md)
             conduct "$bin/herdr-crew" -f "$f" ;;
  *council*) f=$(ask_file "🏛️ council question" "what should the council answer?" question.md)
             conduct "$bin/herdr-council" -f "$f" ;;
  *fleet*)   f=$(ask_file "🌳 fleet tasks" "one per line: slug: what to do" TASKS.txt)
             conduct "$bin/herdr-fleet" -f "$f" --watch ;;
esac
```

<br>

- `herdr-switch`: the fzf attention queue behind `prefix+j`.

```bash
#!/usr/bin/env bash
# herdr-switch: an attention queue of every agent in the session, in fzf.
# Blocked agents first, then done, working, idle. The preview shows the agent's screen.
#   enter   jump to it
#   ctrl-p  send it a prompt (asks with gum)
#   ctrl-r  refresh the list
#
# Usage: herdr-switch      (bound to a popup in config.toml)
source "$(dirname "$(readlink -f "$0")")/lib.sh"
need fzf

list() {
  herdr agent list | jq -r '
    def rank: {"blocked":0,"done":1,"working":2,"unknown":3,"idle":4}[.agent_status] // 5;
    def icon: {"blocked":"🙋","done":"✅","working":"⚙️","idle":"💤","unknown":"❔"}[.agent_status] // "·";
    .result.agents | sort_by(rank) | .[]
    | [(.name // .pane_id), icon, .agent_status, (.agent // "?"), .pane_id,
       ((.title // .terminal_title_stripped // "") | .[0:50])] | @tsv' \
  | column -t -s $'\t'
}
export -f list

choice=$(list | SHELL=$BASH fzf --reverse --no-sort --header 'enter: jump · ctrl-p: prompt · ctrl-r: refresh' \
  --prompt '🐑 agents › ' \
  --preview 'herdr agent read {1} --source recent-unwrapped --lines 60 | jq -r .result.read.text | tail -n "$FZF_PREVIEW_LINES"' \
  --preview-window 'right,60%' \
  --expect ctrl-p \
  --bind 'ctrl-r:reload(list)') || exit 0

key=$(sed -n 1p <<<"$choice")
target=$(sed -n 2p <<<"$choice" | awk '{print $1}')
[[ -n $target ]] || exit 0

if [[ $key == ctrl-p ]]; then
  need gum
  text=$(gum write --placeholder "prompt for $target (ctrl+d to send)") || exit 0
  [[ -n $text ]] && h agent prompt "$target" "$text" >/dev/null
else
  h agent focus "$target" >/dev/null
fi
```

<br>

- `herdr-agent`: an agent beside the focused pane, split right when the pane is wide and down when it is tall.

```bash
#!/usr/bin/env bash
# herdr-agent: start a coding agent in a split beside the focused pane, same directory.
# Splits right when the pane is wide, down when it is tall. The agent gets a name
# (claude, claude-2, ...) so scripts and other agents can target it.
#
# Usage: herdr-agent [kind] [name]      kind: claude (default), codex, pi, opencode, ...
source "$(dirname "$(readlink -f "$0")")/lib.sh"

kind=${1:-claude}
[[ -n $ANCHOR ]] || die "no pane to split"

name=${2:-}
if [[ -z $name ]]; then
  taken=$(h agent list | jq -r '.result.agents[].name // empty')
  name=$kind n=1
  while grep -qx "$name" <<<"$taken"; do n=$((n + 1)); name="$kind-$n"; done
fi

# Terminal cells are ~2x taller than wide: split right when the pane is "landscape".
read -r w hgt < <(h pane layout --pane "$ANCHOR" \
  | jq -r --arg p "$ANCHOR" '.result.layout.panes[] | select(.pane_id == $p) | "\(.rect.width) \(.rect.height)"')
dir=down
(( ${w:-0} > 2 * ${hgt:-0} )) && dir=right

pane=$(split "$ANCHOR" "$dir" "$HERE")
start "$name" "$kind" "$pane"
ok "$name ($kind) is up in $pane"
```

<br>

- `herdr-review`: a second opinion on the uncommitted diff, from Codex by default.

```bash
#!/usr/bin/env bash
# herdr-review: a second-opinion reviewer beside me, on the current uncommitted diff.
# Uses a different model family from the one that probably wrote the code (codex by default).
#
# Usage: herdr-review [kind]
source "$(dirname "$(readlink -f "$0")")/lib.sh"

kind=${1:-codex}
git -C "$HERE" rev-parse --git-dir >/dev/null 2>&1 || die "$HERE is not a git repo"
[[ -n $(git -C "$HERE" status --porcelain) ]] || die "nothing to review: the tree is clean"

name="review-$(short_id)"
pane=$(split "$ANCHOR" right "$HERE")
start "$name" "$kind" "$pane"
h agent prompt "$name" "Review the uncommitted changes in this repo (git diff HEAD, plus untracked files). \
Do not edit anything. Report only actionable findings, most severe first: file:line, what breaks, and a concrete \
failure scenario. Say plainly if you find nothing worth fixing." >/dev/null
ok "$name is reviewing in $pane"
```

<br>

- `herdr-tplan`: the task planner.

```bash
#!/usr/bin/env bash
# herdr-tplan: turn a rough goal into tasks, then hand them to a crew or a fleet.
# A planner agent beside me reads the goal and the code, decides whether it is one change
# (a crew task.md) or several independent ones (a fleet TASKS.txt, one "slug: task" per line),
# and writes exactly one of the two from the templates in templates/. Then I pick: launch,
# edit it first, or stop. It writes nothing but .tplan/<id>/, which stays out of git.
#
# Usage: herdr-tplan "goal"
#        herdr-tplan -f goal.md
# Env:   TPLAN_AGENT=claude
source "$(dirname "$(readlink -f "$0")")/lib.sh"
bin=$(dirname "$(readlink -f "$0")")
templates="$bin/templates"

if [[ ${1:-} == -f ]]; then goal=$(<"${2:?usage: herdr-tplan -f FILE}"); else goal=${1:-}; fi
[[ -n $goal ]] || die 'usage: herdr-tplan "goal" | herdr-tplan -f FILE'
[[ -n $ANCHOR ]] || die "no pane to split"

kind=${TPLAN_AGENT:-claude}
id=$(short_id)
dir="$HERE/.tplan/$id" rel=".tplan/$id"
mkdir -p "$dir"
ignore_locally .tplan
printf '%s\n' "$goal" >"$dir/goal.md"
cp "$templates/task.md" "$dir/task.template.md"
cp "$templates/TASKS.txt" "$dir/TASKS.template.txt"
say "tplan $id in $HERE (handoff: $rel/)"

name="tplan-$id"
pane=$(split "$ANCHOR" right "$HERE")
start "$name" "$kind" "$pane"

say "planning…"
turn "$name" "You are the TASK PLANNER. Read $rel/goal.md, then explore this repo enough to split the goal well. \
Do not edit any file outside $rel/. Decide: is it ONE change that has to be right (crew) or SEVERAL independent \
changes that touch different files (fleet)? Then write exactly one file: \
for a crew, $rel/task.md following $rel/task.template.md (task, context with the real file paths, done when); \
for a fleet, $rel/TASKS.txt following $rel/TASKS.template.txt: one 'slug: what to do' per line, lowercase slugs, \
each task self-contained (its agent sees only that line), no two tasks touching the same file, 2 to 8 tasks. \
If the parts depend on each other, choose the crew. Reply with one line: crew or fleet, and why."

if [[ -s $dir/TASKS.txt ]] && grep -qv '^\s*\(#\|$\)' "$dir/TASKS.txt"; then
  mode=fleet file="$dir/TASKS.txt"
elif [[ -s $dir/task.md ]]; then
  mode=crew file="$dir/task.md"
else
  die "the planner wrote neither $rel/task.md nor $rel/TASKS.txt"
fi
ok "planned as a $mode: ${file#"$HERE"/}"
notify "📝 tplan $id: $mode ready" "${file#"$HERE"/}"

while :; do
  command -v glow >/dev/null && glow "$file" || cat "$file"
  if ! command -v gum >/dev/null; then
    say "launch it with: herdr-$mode -f ${file#"$HERE"/}$([[ $mode == fleet ]] && printf ' --watch')"
    exit 0
  fi
  pick=$(gum choose --header "📝 tplan $id: $mode" "🚀  launch the $mode" "✏️  edit it first" "🛑  stop here") || exit 0
  case $pick in
    *launch*) if [[ $mode == crew ]]; then exec "$bin/herdr-crew" -f "$file"
              else exec "$bin/herdr-fleet" -f "$file" --watch; fi ;;
    *edit*)   "${EDITOR:-nvim}" "$file" ;;
    *)        say "kept: ${file#"$HERE"/} (the planner $name is still open for questions)"; exit 0 ;;
  esac
done
```

<br>

- `herdr-crew`: planner, builder, and reviewer.

```bash
#!/usr/bin/env bash
# herdr-crew: one task, three agents, one tab: a planner, a builder and a reviewer that loop
# until the reviewer approves (or the rounds run out). They hand work to each other through
# files in .crew/<id>/ (plan.md, build-N.md, review-N.md), never by reading each other's screens.
#
#   ┌──────────────┬──────────────┐
#   │              │ builder      │
#   │ planner      ├──────────────┤
#   │              │ reviewer     │
#   └──────────────┴──────────────┘
#
# The script itself is the conductor: run it in a pane and watch it log, or let the
# herdr-hub key binding open a conductor pane for you. Approvals stay ON: when an agent
# stops for a permission or a question, herdr pings me and the crew waits.
#
# Usage: herdr-crew "task description"
#        herdr-crew -f task.md
# Env:   CREW_PLANNER=claude CREW_BUILDER=codex CREW_REVIEWER=claude CREW_ROUNDS=3
source "$(dirname "$(readlink -f "$0")")/lib.sh"

if [[ ${1:-} == -f ]]; then task=$(<"${2:?usage: herdr-crew -f FILE}"); else task=${1:-}; fi
[[ -n $task ]] || die 'usage: herdr-crew "task" | herdr-crew -f FILE'

planner_kind=${CREW_PLANNER:-claude}
builder_kind=${CREW_BUILDER:-codex}
reviewer_kind=${CREW_REVIEWER:-claude}
rounds=${CREW_ROUNDS:-3}

id=$(short_id)
crew="$HERE/.crew/$id"
mkdir -p "$crew"
ignore_locally .crew
printf '%s\n' "$task" >"$crew/task.md"
say "crew $id in $HERE (handoff: .crew/$id/)"

# Layout: a new tab, planner on the left, builder and reviewer stacked on the right.
plan_pane=$(new_tab "crew:$id" "$HERE")
build_pane=$(split "$plan_pane" right "$HERE")
review_pane=$(split "$build_pane" down "$HERE")

P="plan-$id" B="build-$id" R="review-$id"
start "$P" "$planner_kind" "$plan_pane"
start "$B" "$builder_kind" "$build_pane"
start "$R" "$reviewer_kind" "$review_pane"

rel=".crew/$id"

# 1. Plan
say "planning…"
turn "$P" "You are the PLANNER in a three-agent crew (planner, builder, reviewer). Read $rel/task.md. \
Explore the code you need, but do not edit any file except $rel/plan.md. Write a short, concrete plan there: \
the goal, the files to change, numbered steps, how to verify (exact test or run commands), and risks. \
The builder will follow it literally, so be specific. Reply with one line when the file is written."
[[ -s $crew/plan.md ]] || die "planner finished without writing $rel/plan.md"
ok "plan ready: $rel/plan.md"

# 2. Build → review, until approved
round=1
feedback=""
while (( round <= rounds )); do
  say "round $round: building…"
  turn "$B" "You are the BUILDER in a three-agent crew. Implement $rel/plan.md in this repo.$feedback \
Run the verification commands from the plan. Do not commit. When done, write $rel/build-$round.md: what you \
changed (files), what you ran and its result, anything you could not do. Reply with one line when it is written."
  [[ -s $crew/build-$round.md ]] || die "builder finished without writing $rel/build-$round.md"

  say "round $round: reviewing…"
  turn "$R" "You are the REVIEWER in a three-agent crew. Compare the uncommitted changes (git diff, plus \
untracked files) against $rel/task.md and $rel/plan.md, and read $rel/build-$round.md. Do not edit code. \
Run the tests if that helps you judge. Write $rel/review-$round.md whose FIRST line is exactly \
'VERDICT: APPROVE' or 'VERDICT: CHANGES', followed by actionable findings only (file:line, what is wrong, \
what to do), most severe first. Approve when the task is done and nothing important is broken; style nits \
alone are not a reason to block. Reply with one line when it is written."
  review="$crew/review-$round.md"
  [[ -s $review ]] || die "reviewer finished without writing $rel/review-$round.md"

  if head -n1 "$review" | grep -q 'VERDICT: APPROVE'; then
    ok "approved in round $round"
    notify "✅ crew $id: approved" "round $round · see $rel/review-$round.md"
    say "the diff is waiting for you: git diff · commit when you are happy"
    exit 0
  fi
  say "changes requested: $rel/review-$round.md"
  feedback=" The reviewer sent round $round back: first read $rel/review-$round.md and fix every finding in it."
  round=$((round + 1))
done

notify "⚠️ crew $id: not approved after $rounds rounds" "last review: $rel/review-$rounds.md" request
die "no approval after $rounds rounds; read $rel/review-$rounds.md and take it from here"
```

<br>

- `herdr-council`: every agent answers, and a judge decides.

```bash
#!/usr/bin/env bash
# herdr-council: ask the same question to every agent I have installed, side by side in a new
# tab, then let a judge read all the answers and write one verdict that keeps the disagreements.
# Read-only by design: council members may read the code but not change it.
#
# Usage: herdr-council "question"
#        herdr-council -f question.md
# Env:   COUNCIL="claude codex pi"   (default: every installed kind, up to 4)
#        COUNCIL_JUDGE=claude
source "$(dirname "$(readlink -f "$0")")/lib.sh"

if [[ ${1:-} == -f ]]; then question=$(<"${2:?usage: herdr-council -f FILE}"); else question=${1:-}; fi
[[ -n $question ]] || die 'usage: herdr-council "question" | herdr-council -f FILE'

read -r -a kinds <<<"${COUNCIL:-$(installed_kinds | head -n4 | tr '\n' ' ')}"
(( ${#kinds[@]} >= 2 )) || die "a council needs at least two agent kinds (have: ${kinds[*]:-none})"
judge_kind=${COUNCIL_JUDGE:-claude}

id=$(short_id)
dir="$HERE/.council/$id" rel=".council/$id"
mkdir -p "$dir"
ignore_locally .council
printf '%s\n' "$question" >"$dir/question.md"
say "council $id: ${kinds[*]} (judge: $judge_kind)"

# One column per member; the judge gets a strip along the bottom of the first column.
panes=("$(new_tab "council:$id" "$HERE")")
for ((i = 1; i < ${#kinds[@]}; i++)); do
  panes+=("$(split "${panes[i - 1]}" right "$HERE")")
done
judge_pane=$(split "${panes[0]}" down "$HERE")

names=()
for i in "${!kinds[@]}"; do
  names+=("${kinds[i]}-$id")
  start "${names[i]}" "${kinds[i]}" "${panes[i]}"
done

# Everyone answers at once; each `turn` runs in the background and we wait for all of them.
for i in "${!kinds[@]}"; do
  turn "${names[i]}" "Answer the question in $rel/question.md, about this repo. You may read files and run \
read-only commands, but do not change anything. Think independently: other agents are answering too and you \
will not see them. Write your answer to $rel/${kinds[i]}.md: a direct answer first, then your reasoning and the \
evidence (files, lines, commands), then what would change your mind. Reply with one line when it is written." &
done
wait
for k in "${kinds[@]}"; do [[ -s $dir/$k.md ]] || say "⚠ $k wrote no answer; the judge goes without it"; done

start "judge-$id" "$judge_kind" "$judge_pane"
turn "judge-$id" "You are the JUDGE of a council of coding agents. Read $rel/question.md and every other \
.md file in $rel/ (one answer per agent, named after it). Verify the claims that matter against the code. \
Write $rel/verdict.md: the best answer in a few lines; where the agents agree; where they disagree and who \
is right, with evidence; anything all of them missed. Do not change any other file. Reply with one line when it is written."

[[ -s $dir/verdict.md ]] || die "the judge did not write $rel/verdict.md"
notify "🏛️ council $id has a verdict" "$rel/verdict.md"
ok "verdict: $rel/verdict.md"
command -v glow >/dev/null && glow "$dir/verdict.md" || cat "$dir/verdict.md"
```

<br>

- `herdr-fleet`: one worktree per task.

```bash
#!/usr/bin/env bash
# herdr-fleet: one task = one branch = one git worktree = one herdr workspace = one agent.
# Starts them all, hands each its task and returns; the herdr sidebar shows who is working,
# blocked or done. With --watch it stays and pings me as each one finishes.
#
# Tasks are "slug: what to do" (or just "slug"), one per argument or one per line in a file.
#
# Usage: herdr-fleet "auth-tests: add tests for the login flow" "api-docs: document /v2"
#        herdr-fleet -f TASKS.txt [--watch]
# Env:   FLEET_AGENT=claude  FLEET_BASE=main
source "$(dirname "$(readlink -f "$0")")/lib.sh"

watch=0 tasks=()
while (( $# )); do
  case $1 in
    -f) mapfile -t -O "${#tasks[@]}" tasks < <(grep -v '^\s*\(#\|$\)' "${2:?usage: -f FILE}"); shift 2 ;;
    --watch) watch=1; shift ;;
    *) tasks+=("$1"); shift ;;
  esac
done
(( ${#tasks[@]} )) || die 'usage: herdr-fleet "slug: task" ... | herdr-fleet -f FILE [--watch]'
git -C "$HERE" rev-parse --git-dir >/dev/null 2>&1 || die "$HERE is not a git repo"

kind=${FLEET_AGENT:-claude}
started=()
for line in "${tasks[@]}"; do
  slug=$(slugify "${line%%:*}")
  what=${line#*:}; [[ $what == "$line" ]] && what=$slug
  what=${what# }
  [[ $slug =~ ^[a-z] ]] || slug="t-$slug"

  say "worktree agent/$slug"
  args=(worktree create --cwd "$HERE" --branch "agent/$slug" --label "$slug" --no-focus)
  [[ -n ${FLEET_BASE:-} ]] && args+=(--base "$FLEET_BASE")
  pane=$(h "${args[@]}" | jq -r '.result.root_pane.pane_id')

  start "$slug" "$kind" "$pane"
  prompt="Your task, on branch agent/$slug in this worktree: $what. \
Work only in this worktree. Run the relevant tests. When you are done, commit on this branch with a short \
conventional message and reply with a 3-line summary: what changed, how you verified it, what is left."
  if (( watch )); then
    ( turn "$slug" "$prompt"; notify "🌳 $slug is done" "branch agent/$slug" ) &
  else
    h agent prompt "$slug" "$prompt" >/dev/null
  fi
  started+=("$slug")
done
ok "fleet up: ${started[*]}  (prefix+a to jump between them)"

if (( watch )); then
  wait
  notify "🌳 fleet done" "${started[*]}"
fi
```

<br>

- `herdr-status`: the agent counts in the tab bar.

```bash
#!/usr/bin/env bash
# herdr-status: one line for the herdr tab bar: how many agents are blocked / working / done.
# Prints nothing when no agent is in those states (herdr then hides the entry).
#
# Usage: herdr-status      (a { type = "command" } entry in [ui] tab_bar_right)
set -euo pipefail
herdr agent list 2>/dev/null | jq -r '
  .result.agents | group_by(.agent_status) | map({key: .[0].agent_status, value: length}) | from_entries
  | [ (if .blocked then "🙋 \(.blocked)" else empty end),
      (if .working then "⚙️ \(.working)" else empty end),
      (if .done    then "✅ \(.done)"    else empty end) ]
  | join("  ")'
```

<br>

- `install.sh`: links every `herdr-*` script into `~/.local/bin`.

```bash
#!/usr/bin/env bash
# install.sh: link the herdr-* scripts into ~/.local/bin (no root, nothing else is touched).
# The config.toml additions and the agent integrations are manual steps: see stuff/herdr.md.
#
# Usage: bash scripts/herdr/install.sh
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$HOME/.local/bin"
for f in "$src"/herdr-*; do
  ln -sfn "$f" "$HOME/.local/bin/$(basename "$f")"
  echo "linked ~/.local/bin/$(basename "$f")"
done
for c in jq fzf gum; do command -v "$c" >/dev/null || echo "⚠ install $c: sudo pacman -S $c"; done
```

<br>

- `templates/task.md`: the crew template.

```markdown
# Task
<!-- one change, in a sentence or two: what should be true when it is done -->

# Context
<!-- files, links, error messages, constraints the planner should know -->

# Done when
<!-- how to check it: a test that passes, a command that works, something I can see -->
```

<br>

- `templates/question.md`: the council template.

```markdown
# Question
<!-- one question about this repo -->

# What a good answer covers
<!-- the options to compare, the files to look at, what I will decide with it -->
```

<br>

- `templates/TASKS.txt`: the fleet template.

```
# One task per line: slug: what to do   (a bare slug is its own task)
# Blank lines and # comments are skipped. Tasks must not touch the same files.
# auth-tests: add tests for the login flow
# api-docs: document the v2 endpoints
```

<br>

---

#### ⬛️
