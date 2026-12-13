---
title: 🧠 IDEA → Herding My Coding Agents on Omarchy
subtitle: Intermediate to Advanced AI Engineers | Today's word: Herd · Herde · むれ · עֵדֶר
date: 2026; 12; 11
---

#### *Today, we'll walk through the multi-agent setup I now run on [my Omarchy box](https://marina.nullstar.fun/blog/idea_omarchy_security.html) with **[Herdr](https://herdr.dev)**, another nice terminal workspace manager for coding agents. The source is in [**my Omarchy repo**](https://github.com/future-ai-org/omarchy_stuff/blob/main/stuff/herdr.md).*

<br>

In [**my last report on multi-agent SWE**](https://marina.nullstar.fun/blog/report_multi_agents.html), I argued that isolation is solved and that the bottleneck is now human attention: knowing which agent is working, which one is waiting for you, and which one is done. This post is the sequel on these thoughts. 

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

#### ✨ *Herdr detects Claude Code, Codex, Pi, OpenCode and friends inside panes, tracks whether each is working, blocked, done or idle, and answers in `JSON`. So a serious multi-agent setup doesn't need a framework, just shell scripts that call `herdr agent start`, `herdr agent prompt --wait` and `herdr worktree create`.* ✨

<br>

- Agents hand work to each other through files, never by reading each other's screens, and approvals stay on, so every "blocked" agent turns into a notification for a human.

<br>

| Piece | Key | What it does |
| :--- | :--- | :--- |
| **Hub** | `prefix+a` | a gum menu in a Herdr popup: every action below from one key |
| **Switch** | `prefix+j` | an attention queue: a fuzzy-searchable [fzf](https://github.com/junegunn/fzf) list of all agents, blocked first, with a live preview of each screen |
| **Agent beside me** | `prefix+alt+c/x/p/o` | Claude Code, Codex, Pi or OpenCode in a split, same directory |
| **Review** | `prefix+alt+r` | a second opinion on my uncommitted diff from another model family |
| **Crew** | hub | planner → builder → reviewer in one tab, looping until the reviewer approves |
| **Council** | hub | every agent answers the same question independently, then a judge writes one verdict |
| **Fleet** | hub | one task = one branch = one worktree = one Herdr workspace = one agent |
| **Status** | tab bar | 🙋 blocked · ⚙️ working · ✅ done, refreshed every 3 seconds |

<br>

---

## 🐑 Why Herdr

<br>

- Herdr looks like [tmux](https://singularity.nullstar.fun/tmux-shortcuts-cheatsheet.html) at first glance (workspaces, tabs, panes, a prefix key), and Omarchy's default config even maps tmux's sessions, windows and panes onto it one to one. 

- The difference is that it is built around the agents living in the panes:

- 1️⃣ 👾 **It knows the state of every agent.** The sidebar shows each agent as working, blocked (an approval or a question), done or idle, and with the official hooks installed (`herdr integration install claude`, `codex`, `pi`, `opencode`) those states come straight from the agent instead of being guessed from the screen.
- 2️⃣ 👾 **Everything is a CLI call that returns JSON.** `herdr agent list`, `herdr pane split --direction right --no-focus`, `herdr agent read <name> --source recent-unwrapped`. Agents get stable names (`plan-ab12`), so scripts and other agents can target them.
- 3️⃣ 👾 **`agent prompt --wait` is the whole orchestration primitive.** It types the prompt, presses enter, and returns when the agent settles back to idle, done or blocked. If the agent never starts working, it says so (`agent_prompt_stalled`) instead of hanging.
- 4️⃣ 👾 **Worktrees are first-class.** `herdr worktree create --branch agent/<task>` makes the checkout *and* a workspace for it, and hands back the pane to start an agent in.
- 5️⃣ 👾 **It ships a skill for agents.** `herdr --skill` prints the instructions an agent needs to drive Herdr itself, including the safety rules (never close what you didn't create, never answer a dialog without asking).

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
  🧭  crew: plan → build → review
  🏛️  council: ask every agent, a judge decides
  🌳  fleet: one worktree per task
```

<br>

- The switch (`prefix+j`) is the piece I use the most.
- It's an [fzf](https://github.com/junegunn/fzf) list (fzf is the command-line fuzzy finder) built from `herdr agent list`, sorted as an attention queue: 🙋 blocked first, then ✅ done, ⚙️ working, and 💤 idle.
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

- The planner and the reviewer are Claude Code and the builder is Codex.

- Each step is one call:

```bash
turn "$B" "You are the BUILDER in a three-agent crew. Implement $rel/plan.md in this repo. \
Run the verification commands from the plan. Do not commit. When done, write $rel/build-$round.md ..."
[[ -s $crew/build-$round.md ]] || die "builder finished without writing $rel/build-$round.md"
```

<br>

where `turn` is `herdr agent prompt --wait` plus one extra rule: if the agent comes back **blocked**, ping me and keep waiting until it moves again.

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

- Ask each agent to write a named Markdown file (`.crew/<id>/plan.md`, `review-2.md`).

- The `.crew/` folder goes into `.git/info/exclude`.

- The reviewer's file must start with `VERDICT: APPROVE` or `VERDICT: CHANGES`, which is the whole control flow: `head -n1 | grep -q 'VERDICT: APPROVE'`. 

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

---

## 🐑 The Fleet

<br>

- The fleet is the classic pattern from my last post, now in about 40 lines: for each `slug: what to do`, create a branch and a worktree with `herdr worktree create`, start an agent in the pane it hands back, give it the task, and move on. 

```bash
herdr-fleet "auth-tests: add tests for the login flow" "api-docs: document the v2 endpoints"
herdr-fleet -f TASKS.txt --watch      # stays and pings me as each agent finishes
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

- `herdr config check` validates the file before you reload it, and it's honest about conflicts: bind something to a key that's already taken and it tells you which binding it kept and which one it disabled. 

- The full config, with every binding, is in [**the repo**](https://github.com/future-ai-org/omarchy_stuff/blob/main/stuff/herdr.md).

<br>

---

#### ⬛️
