---
title: 🏄‍♀️ REPORT → A Guide to Multi-Agent SWE Straight Outta SF
subtitle: Beginner to Advanced AI Scientists and Engineers | Today's word: Together · Zusammen · 一緒 (いっしょ) · יַחַד
date: 2026; 12; 13
---

#### *Today, we'll look through my SWE setup here in San Francisco, with **many agents at once**: the patterns, the tools, what breaks, and what a sane setup looks like at the end of 2026. Then we'll look at **[Rex](https://www.superlogical.com/rex)**, the new terminal and multiplexer from Superlogical, which is the most interesting multiplayer piece I've seen this year (I'm also a big fan of Herdr: [here's my setup](https://marina.nullstar.fun/blog/idea_herding.html)).*

<br>

A year ago, "using AI to code" meant one chat, one agent, one diff. Today, it's three, five, ten terminals or cards, each with an agent working on its own branch, and a human in the middle reading diffs, answering questions and merging. The interesting engineering problem moved: it's no longer *"can the model write this function?"*, it's *"how do I run a small team of agents without losing my mind, my context, or my main branch?"*

<br>

The stack we'll be riding through:

1️⃣ **The patterns**: parallel worktrees, subagents and teams, ticket-board orchestration, background agents, software factories
2️⃣ **The tools**: Claude Code, Codex, Grok Build (née Cursor), Conductor, Paradev, Symphony, Ramp Inspect, Factory Missions, Gas Town, and friends
3️⃣ **Rex**: a terminal built for agents to drive, with sessions that survive everything
4️⃣ **A real config**: the `init.lua` and watcher script I run

<br>

As always, please remember the rules:

**🤖 If you see a 👾, it means I found something particularly cool or learned something new.**
**🤖 If you see a ✨, it means things that are so cool that they need a lil glitter around them.**
**🤖 If these notes look cool to you, it's your ✦moral duty✦ to read the original resources.**
**🤖 Just another blog, but not your usual blog: they're living notes that I change as I fancy.**

<br>

:::ps
Tools in this space change every week (one of them changed its *name* two weeks ago). Everything below was checked against the vendors' own docs and announcements in December 2026.
:::

<br>

---

# 🪢 Multi-Agent Engineering TL;DR

<br>

#### ✨ *The unit of work is now a task, not a file: one task gets one branch, one isolated checkout (a git worktree or a cloud sandbox), one agent, and one label you can point at.* ✨

#### ✨ *Isolation is solved, and the bottleneck is human attention.* ✨

#### ✨ *The winning setups spend their effort on visibility (which agent is working, waiting, or done), verification (tests and reviewers that agents run themselves), and durability (sessions that survive a closed laptop).* ✨

#### ✨ *A terminal multiplexer that agents can script, like Rex, turns that into plain commands: run, wait, capture, send.* ✨

<br>

| Layer | The job | What SF engineers use |
| :--- | :--- | :--- |
| **Isolation** | keep agents from stepping on each other | [git worktrees](https://git-scm.com/docs/git-worktree), [`claude --worktree`](https://code.claude.com/docs/en/worktrees), [Codex worktrees](https://developers.openai.com/codex/app/worktrees), [Modal sandboxes](https://modal.com/docs/guide/sandboxes) |
| **Harness** | one agent, plus its helpers | [Claude Code](https://code.claude.com/docs) (subagents, [agent teams](https://code.claude.com/docs/en/agent-teams)), [Codex](https://developers.openai.com/codex) (subagents), [Grok Build](https://x.ai/news/grok-build-cli), [OpenCode](https://opencode.ai), [Pi](https://pi.dev) |
| **Desk** | run and see many agents on one machine | [Conductor](https://www.conductor.build/docs), [Paradev](https://www.ycombinator.com/companies/paradev), [Codex app](https://openai.com/index/introducing-the-codex-app/), [Grok Build's Agents Window](https://unite.ai/spacexsi-unifies-cursor-and-grok-build-around-a-new-agents-window), [Rex](https://www.superlogical.com/rex), [Herdr](https://marina.nullstar.fun/blog/idea_herding.html) |
| **Orchestration** | decide who works on what, and restart the stuck | [Symphony](https://openai.com/index/open-source-codex-orchestration-symphony/) + [Linear](https://linear.app), [Factory Missions](https://factory.ai/product/missions), [Gas Town](https://github.com/gastownhall/gastown), plain shell loops |
| **Background** | agents that run without your laptop | [Ramp Inspect](https://support.ramp.com/inspect-overview), [Codex cloud](https://developers.openai.com/codex/cloud), [Conductor Cloud](https://www.conductor.build/docs/cloud), [Factory Desktop](https://factory.ai/news/factory-desktop) |
| **Session layer** | keep terminals alive, scriptable and observable | [Rex](https://www.superlogical.com/rex) (sessions, [program status](https://www.superlogical.com/rex/docs/build/program-status), resume rules), [tmux](https://github.com/tmux/tmux) before it |
| **Verification** | trust nothing you didn't test | tests in a labeled pane, reviewer agents, CI, humans on the diff |

<br>

> ***"Writing the task clearly at the start, checking the result at the end, and turning every miss into an automatic check. Agents do the work in between."***

<br>

---

## 🪢 Why Everyone Went Multi-Agent at Once

<br>

- Three things happened in 2026:

1️⃣ Once a single agent could reliably work for an hour (or a day) on a well-scoped task, the natural move was to start a second one instead of watching the first.
2️⃣ Git worktrees went from a power-user trick to a built-in button in every serious tool: the [Codex app](https://openai.com/index/introducing-the-codex-app/) shipped with them, Claude Code got a `--worktree` flag, and every "run agents in parallel" startup is, underneath, a very nice UI around `git worktree add`.
3️⃣ You can parallelize the work much faster than you can parallelize your attention and your ability to verify it ([Codacy](https://blog.codacy.com/does-your-engineering-team-have-a-parallelization-strategy-for-ai-coding-agents-2026)).

<br>

- [Factory](https://factory.ai/news/missions-architecture) designed its whole Missions product around exactly that constraint.

<br>

> 💡 *Multi-agent engineering is mostly not about agents talking to each other. It's about one human supervising several independent workers well: having a fast, trustworthy way to check the results.*

<br>

- Every task should include:
  - ➡️ The goal and why it matters
  - ➡️ What "done" means: which tests pass and what behavior you can observe
  - ➡️ Limits, such as "don't change the public API" or "don't touch the migrations"
  - ➡️ A request to run the tests and report what was verified and what wasn't

<br>

### The five patterns

<br>

| Pattern | Shape | When it shines | Example |
| :--- | :--- | :--- | :--- |
| **Parallel worktrees** | N independent agents, one per branch, one human | independent tickets, bug bashes, spikes | Conductor, `claude -w`, Codex app |
| **Subagents** | one lead agent delegates focused jobs and gets summaries back | research, review, keeping the main context clean | Claude Code subagents, Codex subagents |
| **Agent teams** | several full sessions with a shared task list that message each other | big features with real interdependencies | Claude Code agent teams |
| **Ticket-board orchestration** | every open ticket gets an agent; the board is the state machine | steady streams of small work, monorepos | OpenAI Symphony on Linear |
| **Software factory** | a supervisor agent, disposable workers, a merge queue, a ledger | large migrations, multi-day projects | Factory Missions, Gas Town |

<br>

:::info Trunk-based vs GitFlow
- Both answer one question: how long does code stay away from `main` before it's merged?

1️⃣ **GitFlow** (Vincent Driessen, 2010): long-lived `main` and `develop`, plus `feature/*`, `release/*`, and `hotfix/*` branches. Good for planned, versioned releases, but long branches drift into merge hell.
2️⃣ **Trunk-based**: one long-lived `main`, branches that last hours, small PRs merged at least daily, and unfinished work behind feature flags. Tiny conflicts and easy rollbacks, but it needs strong CI and small tasks.

- GitHub Flow (branch, PR, CI, merge, deploy) is trunk-based with PRs, and it's what most teams actually use.
- **When to use which**: trunk-based for services you deploy, and release branches for versioned artifacts like mobile apps, SDKs, and firmware.
- With many agents, trunk-based wins: one small task per short branch, and each agent starts from a fresh `main`.
- A merge queue tests each PR against `main` plus the PRs ahead of it, so parallel agents can't break `main` together.
:::

<br>

---

## 🪢 The Toolbox

<br>

### Claude Code

<br>

- Claude Code gives you three levels of "more than one agent":

- **Subagents** run *inside* one session. The lead agent hands a focused job (search the codebase, review this diff, research that API) to a helper with its own context window, and only the summary comes back. Great for keeping the main context clean; the helpers don't talk to each other.
- **Worktree sessions** are fully separate Claude Code sessions, each in its own checkout. `claude --worktree <name>` (or `-w`) creates the worktree under `.claude/worktrees/<name>/` on its own branch and starts a session there, as described in this [deep dive](https://the-gigi.github.io/gigi-zone/posts/2026/04/cc-deep-dive-14-strength-in-numbers/).
- 👾 **Agent teams** are several full sessions coordinated through a shared task list, where teammates can message each other directly. They're still experimental and off by default ([docs](https://code.claude.com/docs/en/agent-teams)); you turn them on with an environment variable and then just ask for a team in plain language.

<br>

```bash
# two independent sessions, two branches, zero collisions
claude -w auth-refactor     # terminal 1
claude -w flaky-tests       # terminal 2

# agent teams (experimental): enable, then ask for one in natural language
export CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1
claude
> Create a team: one teammate migrates the API client, one updates the tests,
> one reviews both. Share findings and don't touch the same files.
```

<br>

- The trade-off is cost: every teammate is a separate Claude instance, as [Addy Osmani](https://addyosmani.com/blog/claude-code-agent-teams/) points out.
- My rule of thumb: subagents for *reading*, worktrees for *writing*, teams only when the pieces genuinely need to negotiate.

<br>

### Codex

<br>

- OpenAI launched the [Codex app](https://openai.com/index/introducing-the-codex-app/) in February as a command center for agents: threads per project, diffs you can comment on, and built-in worktrees so several agents can share a repo.
- Subagents arrived later, each with its own instructions, model, and tools.
- By October, OpenAI had folded Codex into the ChatGPT desktop app, with subagents on by default ([IntuitionLabs' guide](https://intuitionlabs.ai/pdfs/openai-codex-app-ai-coding-agents-ef7e4de49389f19a.pdf) tracks the timeline).
- The scrappier pattern is to script it: an orchestrator spawns several `codex exec` instances, one per milestone, so no context window ever fills up.
- Then it fans out a handful of reviewer agents over the result ([Codex SF meetup](https://medium.com/@akshitgaur/inside-the-codex-sf-meetup-how-engineers-are-building-with-autonomous-ai-coding-agents-29a9711d9592)).

```bash
# one headless Codex per milestone, each in its own worktree
for m in parser codegen cli; do
  prompt=$(cat "milestones/$m.md")
  git worktree add -b "agent/$m" "../app-$m"
  (cd "../app-$m" && codex exec "Implement this milestone: $prompt") &
done
wait
```

<br>

### Grok Build

<br>

- Cursor is now Grok Build, rebuilt around an **Agents Window** that manages dozens or hundreds of agents in parallel ([WinBuzzer](https://winbuzzer.com/2026/12/01/cursor-becomes-grok-build-with-a-rebuilt-ai-coding-workspace-xcxwbn/), [Unite.AI](https://unite.ai/spacexsi-unifies-cursor-and-grok-build-around-a-new-agents-window)).
- The editor, cloud agents, and third-party models carried over from Cursor.
- Every incoming Linear ticket is automatically handed to an agent that drafts a fix ([Gergely Orosz's visit](https://newsletter.pragmaticengineer.com/p/san-francisco-is-back)).
- A human decides whether to merge it.

<br>

### Conductor

<br>

- [Conductor](https://www.conductor.build/docs) is a Mac app.
- Each task gets its own workspace (a git worktree with its own branch, terminal, diff, and PR flow).
- It drives Claude Code, Codex, Cursor, and OpenCode using your existing logins.
- There's now a [Conductor Cloud](https://www.conductor.build/docs/cloud) as well.

<br>

> 👾 Garry Tan regularly runs 10 to 15 parallel sprints this way ([Escape's SF field notes](https://escape.tech/blog/everything-i-learned-about-harness-engineering-and-ai-factories-in-san-francisco-april-2026/)). That's the ceiling for a very practiced human; most people settle at three to five.

<br>

### Agent Team Startups

<br>

- **[Paradev](https://www.ycombinator.com/companies/paradev)** (formerly Superset): an open-source, terminal-first IDE for running fleets of coding agents in parallel, with agent management, PR review, and remote workspaces built in. It rebranded and raised $11.5M in October.
- **[Agent Relay](https://agentrelay.com)**: shared messaging, session history, and tool access (GitHub, Linear, Slack) so Claude Code, Codex, OpenCode, and custom agents can work as a team.
- **[Linzumi](https://linzumi.com)**: a chat app your engineering team uses to direct dozens of coding agents.

<br>

### OpenAI Symphony

<br>

- ✨ [Symphony](https://openai.com/index/open-source-codex-orchestration-symphony/) is my favourite idea of the year in this space, because it's so un-magical.
- It's an open spec for an orchestrator that turns a project board like Linear into a control plane: every open ticket gets an agent, agents run continuously, stalled agents get restarted, and humans review results.
- Ticket statuses *are* the state machine.
- OpenAI reports some internal teams landing 6x more PRs in the first three weeks.
- The ordering falls out naturally (in their example, agents only started upgrading React once the Vite migration ticket was done).

<br>

### Ramp Inspect

<br>

- Ramp (an SF fintech) built **Inspect**, an internal background coding agent on top of OpenCode and [Modal Sandboxes](https://modal.com/blog/how-ramp-built-a-full-context-background-coding-agent-on-modal).
- Each session gets a full dev environment spun up in seconds from filesystem snapshots, so concurrency is effectively unlimited and nobody's laptop is involved.
- Anyone at the company, not just engineers, can start work from Slack or the web.
- The share of merged PRs it writes went from roughly 40% to half to, per [Linear's customer story](https://linear.app/customers/ramp), about three in four.
- Zach Bruggeman talked about how they built it at the [AI Engineer Code Summit](https://ai.engineer/code/2026) in November.

<br>

### Factory Missions

<br>

- [Factory](https://factory.ai/product/missions) (SF) splits large projects into milestones and runs them as **Missions**:
- An orchestrator plans, workers build in parallel, and validator agents check the work against success criteria, for hours or days, on remote machines so your laptop can be closed.
- Their [architecture post](https://factory.ai/news/missions-architecture) is a great read on why context, not intelligence, drives every design decision.
- Custom droids (Markdown files in `.factory/droids/`) are their subagents.

<br>

### Gas Town

<br>

- [Gas Town](https://github.com/gastownhall/gastown) (v1.0 in April) has a vocabulary all its own:
- You talk to the **Mayor**, a persistent Claude Code coordinator.
- It slings work to **Polecats**, disposable workers in their own git worktrees.
- A **Witness** watches them.
- A **Refinery** runs the merge queue.
- Everything is tracked as **Beads**, git-backed work items that survive any agent's death.
- Every's [review](https://every.to/context-window/inside-the-100-agent-software-factory) summarizes the lesson nicely: one pet you talk to, many cattle that do the work.

<br>

:::info Where the project lives
- Agents have no memory, so the project's state lives in files and git, never in an agent's context.
- All of it is versioned in the repo, next to the code:

```
CLAUDE.md / AGENTS.md   how to work here: build, test, conventions
docs/spec/              what and why: PRD + design doc
docs/adr/               one decision per file
docs/plan/PLAN.md       ordered milestones
docs/plan/tasks.json    machine-readable tasks, with status
docs/plan/PROGRESS.md   append-only handoff log
scripts/verify.sh       one command: is the repo healthy?
```

1️⃣ **PRD**: the product requirements.
2️⃣ **Design doc / RFC**: how you'll build it.
3️⃣ **ADR** (Architecture Decision Record): one decision and its consequences, in a page.
:::

<br>

:::info Writing the spec and the plan
1️⃣ **Spec**: problem and goals, non-goals, users and key flows, architecture, acceptance criteria, risks and open questions, alternatives, and rollout and testing.
2️⃣ **Non-goals**: the most underrated section, because agents expand scope.
3️⃣ **Interfaces first**: pin down the contracts, so agents can work in parallel safely.
4️⃣ **Acceptance criteria**: each one is a command ("p95 < 200ms on `bench/load.sh`", not "fast").
5️⃣ **Plan**: vertical slices (thin end-to-end pieces, not layers), each task sized for one agent session, with an id, dependencies, owned files, a verify command, and a status.
6️⃣ **Parallelism**: tasks with no dependencies between them run at once, each in its own files so agents don't collide.

- If a criterion can't be checked automatically, an agent will eventually claim it's done when it isn't.
- The pattern: an initializer agent writes the feature list, the init script, and the progress file.
- Every later session reads the progress and the git log, takes *one* task, and leaves the repo committed with the notes updated.
:::

<br>

### Or... just shell

<br>

> ***"`git worktree add` is king."***

<br>

:::info Git trees and worktrees
```
commit ──► tree (root)
             ├── blob  README.md
             └── tree  src/
                   └── blob  lib.rs
```

1️⃣ **Commit**: a snapshot of the whole project, plus who, when, why, and a pointer to its parent. Branches are just movable labels on commits.
2️⃣ **Tree**: a directory listing, where each name points to a **blob** (a file's bytes) or another tree (a subfolder).
3️⃣ Everything is named by the hash of its content, so a file that didn't change is shared between snapshots, not copied.
4️⃣ **Worktree**: an extra checkout folder of the same repo. Each folder has its own branch, and they all share one history and one object store.

- Peek inside: `git cat-file -p HEAD`, then `git ls-tree -r HEAD`.
- One agent per task: `git worktree add -b agent/foo ../app-foo`, then `git worktree list` and `git worktree remove ../app-foo`.
- No re-clone, no stash, and two agents never fight over the same files.
:::

<br>

- The most common setup: worktrees, a terminal multiplexer, and a few scripts.

```bash
# new-agent <task> [agent]: one task = one branch = one worktree = one session
new-agent() {
  local task=$1 agent=${2:-claude} root
  root=$(git rev-parse --show-toplevel)
  git -C "$root" worktree add -b "agent/$task" "$root-$task" &&
  tmux new-window -n "$task" -c "$root-$task" "$agent"
}
```

<br>

---

## 🪢 Rex

<br>

- **[Rex](https://www.superlogical.com/rex)** is a terminal and a multiplexer, from Superlogical, the new company co-founded by Mitchell Hashimoto (HashiCorp, Ghostty).
- It's built on [libghostty](https://github.com/ghostty-org/ghostty), and the company describes it as the first step toward "a multiplexer for all work".
- It opened to everyone on December 3 after a two-month public beta.
- It's free, it needs no account, and it collects no telemetry ([announcement coverage](https://emergent.sh/news/superlogical-opens-rex-terminal-coding-agents), [privacy docs](https://www.superlogical.com/rex/docs/security/privacy)).
- The shape is the important part:

1️⃣ **A server** (local or remote) owns your sessions. They keep running when you disconnect, and any device you open picks them up where they were. Native clients exist for macOS, iPhone, iPad, and Windows; servers run on Linux, FreeBSD, and Windows.
2️⃣ Clients connect over **SSH, Unix sockets, or [Tailscale](https://tailscale.com)** (built in), with a protocol designed for low latency.
3️⃣ Inside a session you have **windows** (tabs) and **blocks** (panes): a terminal is a block of flavor `com.superlogical.terminal.shell`.
4️⃣ 👾 **Everything is scriptable**: a CLI, Lua actions and scripts (`rex do`), an event stream, and open protocols so programs can talk to the terminal directly instead of being screen-scraped.

<br>

### Features

<br>

1️⃣ **Program status.** Programs report whether they're `working`, `blocked` (waiting on you, with a kind like `permission` or `question`), `done`, or `error`. Rex shows it on tabs and in the session picker, sorting sessions into *working*, *waiting on you*, and *done*, and flags blocked agents. That's the attention problem, solved at the terminal layer. The [Program Status Protocol](https://www.superlogical.com/rex/docs/build/program-status) is just an escape sequence (`OSC 7501 ; state=blocked:kind=permission:... ST`), so any tool can speak it.

2️⃣ **Automatic restarts.** Programs tell Rex the command that resumes them, and after a server update, crash or reboot, Rex brings them back. Which commands it's *allowed* to run is up to your **resume rules**, with built-in rules for Claude Code, Codex, Copilot, Crush, Gemini, OpenCode, and Pi. (This is a security boundary, and the docs treat it like one.)

3️⃣ **Agents can drive the terminal.** `rex skill setup` installs a skill into Claude Code, Codex, OpenCode, and Pi (plus a session-start hook for Claude Code and Codex), so an agent knows it's in Rex, which session and terminal it's in (`REX_BLOCK`), and how to open tabs, split panes, type into another terminal, and read its screen ([docs](https://www.superlogical.com/rex/docs/automate/agent-skill)). "Run the tests beside you and fix whatever fails" becomes a thing you can just say.

4️⃣ **Labels and plain verbs.** Every block can have a label, and the CLI speaks in verbs: `run`, `wait`, `capture`, `send`, `events`. Agents start, watch, and message other agents on any host with the same five commands you'd use.

<br>

### The Primitives

<br>

- This is the example from Rex's own homepage, and it's the whole idea in three lines:

1️⃣ Start the tests in a labeled pane.
2️⃣ Wait for them.
3️⃣ Read the failures.

<br>

```bash
rex run --label tests --split=below -- make test
rex wait tests; echo $?
rex capture -b tests | grep -- '--- FAIL'
```

<br>

- One worktree and one labeled agent per task.
- Then supervise them from anywhere (including your phone):

```bash
#!/usr/bin/env bash
# fleet.sh <task>...: one branch + worktree + labeled agent window per task
set -euo pipefail
root=$(git rev-parse --show-toplevel)

for task in "$@"; do
  git -C "$root" worktree add -b "agent/$task" "$root-$task"
  rex run --label "$task" -c "$root-$task" -- claude "$(cat "$root/tasks/$task.md")"
done

rex ls                               # sessions and what they're doing
rex capture -b auth-tests | tail -40 # peek at one agent's screen
rex send -b auth-tests --submit "Run the full suite before you say you're done."
rex events -s api --json             # stream title and program-status changes
```

<br>

- Agents can do the same to each other.
- A lead agent in one pane can `rex run` a reviewer, `rex wait` on the tests, `rex capture` the reviewer's verdict, and `rex send` fixes back.
- It works on this machine or on a build box over SSH (`rex -S ssh://me@buildbox ls`).

<br>

### Lua

<br>

- The config file is `init.lua`.
- It *defines* things at load time (key bindings, key sequences, modes, custom actions, settings), and the server reads it.
- Custom actions are Lua functions with typed args that show up in the command palette and in `rex do <action> key=value`.
- Inside them you get `rex.exec`, `rex.exec.session` (run on the session's host), `rex.session.new_window`, layouts (`rex.layout.block`, `horizontal`, `vertical`), `rex.ui.input` and `rex.ui.pick` for little prompts, and `rex.invoke` to call other actions ([actions docs](https://www.superlogical.com/rex/docs/customize/actions), [Lua reference](https://www.superlogical.com/rex/docs/reference/lua)).
- Long-lived logic (event handlers, timers) lives in separate scripts started with `rex do`, using `rex.on(event, fn)`, `rex.wait`, `rex.every`, and friends ([events docs](https://www.superlogical.com/rex/docs/automate/lua-events)).
- A `rex.on` in the config file is ignored with a warning.

<br>

---

## 🪢 My Rex Config

<br>

- My setup: the Rex **server** runs on my Omarchy box (Arch + Hyprland), where the code and the agents live.
- I connect from a Mac, an iPad, or my phone.
- Because the server reads the config, `init.lua` lives on the Omarchy box at `~/.config/rex/init.lua`.
- Design goals:

1️⃣ 👾 **tmux muscle memory**: a `ctrl+b` prefix built from key sequences, with `v`/`s` splits and `hjkl` movement.
2️⃣ **Modes instead of chords**: `ctrl+b r` enters an exclusive *resize* mode; `ctrl+b a` enters a one-shot *agents* mode where a single key starts something.
3️⃣ **The multi-agent moves as actions**: an agent beside me, a Claude/Codex pair on the same problem, one worktree per task, a whole fleet, and a labeled test pane.
4️⃣ ✨ **Safe resumes**: only resume agents that were working inside my code folders, and never bring one back with its permission checks disabled.

<br>

### `~/.config/rex/init.lua`

<br>

```lua
-- ~/.config/rex/init.lua
--
-- Rex config for an Omarchy box that runs the Rex server and a small fleet of coding agents.
-- The *server* reads this file ($XDG_CONFIG_HOME/rex/init.lua, else ~/.config/rex/init.lua,
-- or whatever REX_CONFIG points to in the server's environment). Rex doesn't watch it:
--
--   rex config check     # load without applying: counts bindings/actions/settings, shows errors
--   rex config reload    # apply (run it on the server's machine)
--   rex keymap           # the merged keymap as the running server sees it
--   rex actions          # the custom actions it loaded
--
-- Load-time code only *defines* things (bindings, actions, settings). Anything that touches a live
-- session happens inside an action's run(), or in a separate script started with `rex do`.

------------------------------------------------------------------------------------------------
-- 0. Helpers
------------------------------------------------------------------------------------------------

local SHELL = "com.superlogical.terminal.shell"

-- The agents I actually run. name -> argv
local AGENTS = {
  claude   = { "claude" },
  codex    = { "codex" },
  pi       = { "pi" },
  opencode = { "opencode" },
}

-- Single-quote a string for sh.
local function quote(s)
  return "'" .. (tostring(s):gsub("'", "'\\''")) .. "'"
end

-- A terminal block that runs one shell line.
local function sh(line)
  return rex.layout.block{ flavor = SHELL, options = { command = { "sh", "-c", line } } }
end

-- Append the items of b to a copy of a.
local function concat(a, b)
  local out = {}
  for _, v in ipairs(a) do out[#out + 1] = v end
  for _, v in ipairs(b) do out[#out + 1] = v end
  return out
end

-- Run argv on the session's host, in the focused terminal's directory. Fails the action loudly.
local function on_host(ctx, argv, timeout)
  local r, err = rex.exec.session(argv, { block = ctx.block_id, timeout = timeout or 30 })
  if not r then error(argv[1] .. ": " .. tostring(err), 0) end
  if not r.ok then error(argv[1] .. " failed: " .. (r.output or ""), 0) end
  return ((r.output or ""):gsub("%s+$", ""))
end

-- Working directory of the focused terminal (nil if there is none).
local function here(ctx)
  if not ctx.block_id then return nil end
  local ok, dir = pcall(on_host, ctx, { "pwd" }, 5)
  if ok and dir ~= "" then return dir end
end

-- Actions get their args as a table; rex.ui.input asks for one when it is missing.
local function ask(value, title, placeholder)
  if value and value ~= "" then return value end
  local answer = rex.ui.input{ title = title, placeholder = placeholder }
  if type(answer) == "table" then answer = answer.value end
  if not answer or answer == "" then error("cancelled", 0) end
  return answer
end

local function agent_argv(name)
  return AGENTS[name or "claude"] or error("unknown agent: " .. tostring(name), 0)
end

------------------------------------------------------------------------------------------------
-- 1. Keys: a tmux-style prefix, so muscle memory from ~/.tmux.conf carries over
------------------------------------------------------------------------------------------------

local P = "ctrl+b>"

rex.bind(P .. "c", "client.tab.new")
rex.bind(P .. "n", "client.tab.next")
rex.bind(P .. "p", "client.tab.previous")
rex.bind(P .. "w", "session.switch")
rex.bind(P .. "shift+p", "client.palette.toggle")
rex.bind(P .. "i", "client.key_hints.show")

rex.bind(P .. "v", "pane.split", { direction = "right" }) -- side by side (tmux: |)
rex.bind(P .. "s", "pane.split", { direction = "down" })  -- stacked      (tmux: -)
rex.bind(P .. "z", "pane.zoom")
rex.bind(P .. "x", "pane.close")
rex.bind(P .. "f", "pane.float")

for key, dir in pairs{ h = "left", j = "down", k = "up", l = "right" } do
  rex.bind(P .. key, "pane.focus", { direction = dir })
  rex.bind(P .. "shift+" .. key, "pane.move", { direction = dir })
end

for i = 1, 9 do
  rex.bind(P .. i, "client.tab.goto", { index = i })
end

-- A couple of one-chord shortcuts for the Mac / iPad client.
rex.bind("cmd+d", "pane.split", { direction = "right" })
rex.bind("cmd+shift+d", "pane.split", { direction = "down" })

------------------------------------------------------------------------------------------------
-- 2. Modes
------------------------------------------------------------------------------------------------

-- resize: ctrl+b r, then hjkl (small steps) or HJKL (big steps); Escape or Enter leaves.
rex.bind(P .. "r", "client.mode.enter", { name = "resize" })
for key, dir in pairs{ h = "left", j = "down", k = "up", l = "right" } do
  rex.bind("resize/" .. key, "pane.resize", { direction = dir, amount = 5 })
  rex.bind("resize/shift+" .. key, "pane.resize", { direction = dir, amount = 15 })
end
rex.bind("resize/b", "pane.balance")
rex.bind("resize/z", "pane.zoom")
rex.bind("resize/enter", "client.mode.exit")
rex.mode("resize", { exclusive = true }) -- keys the mode doesn't bind do nothing while inside it

-- agents: ctrl+b a, then ONE key. `once` drops back out after a single shortcut.
rex.bind(P .. "a", "client.mode.enter", { name = "agents", once = true })
rex.bind("agents/c", "agent.split", { agent = "claude" })
rex.bind("agents/x", "agent.split", { agent = "codex" })
rex.bind("agents/o", "agent.split", { agent = "opencode" })
rex.bind("agents/p", "agent.pair")
rex.bind("agents/w", "agent.worktree")
rex.bind("agents/f", "agent.fleet")
rex.bind("agents/t", "dev.tests")
rex.bind("agents/m", "omarchy.monitor")
rex.mode("agents", { exclusive = true })

------------------------------------------------------------------------------------------------
-- 3. Custom actions (command palette, the agents mode above, or `rex do <name> key=value`)
------------------------------------------------------------------------------------------------

-- An agent in a split beside the focused pane, in the same directory, with a label that
-- scripts and other agents can target (`rex capture -b claude`, `rex send -b claude ...`).
rex.action{
  name = "agent.split",
  title = "Agent: open beside me",
  description = "Start a coding agent in a split, in the focused terminal's directory",
  category = "Agents",
  keywords = { "claude", "codex", "opencode", "pi", "split" },
  args = { agent = "string?", label = "string?" },
  run = function(ctx, args)
    local name = args.agent or "claude"
    local argv = { "rex", "split", "-s", ctx.session_id, "-b", ctx.block_id,
                   "--label", args.label or name }
    local dir = here(ctx)
    if dir then argv = concat(argv, { "-c", dir }) end
    on_host(ctx, concat(concat(argv, { "--" }), agent_argv(name)))
    return { agent = name, dir = dir }
  end,
}

-- Two different agents on the same problem, side by side: useful for comparing plans.
rex.action{
  name = "agent.pair",
  title = "Agent: Claude Code | Codex pair",
  description = "New window with Claude Code on the left and Codex on the right, same directory",
  category = "Agents",
  args = { dir = "string?", ratio = "number?" },
  run = function(ctx, args)
    local dir = args.dir or here(ctx)
    local cd = dir and ("cd " .. quote(dir) .. " && exec ") or "cd && exec "
    local w, err = rex.session.new_window{
      layout = rex.layout.horizontal(args.ratio or 0.5, sh(cd .. "claude"), sh(cd .. "codex")),
    }
    if not w then error(tostring(err), 0) end
    return { window_id = w.window_id }
  end,
}

-- The core multi-agent move: one task = one branch = one worktree = one labeled agent window.
rex.action{
  name = "agent.worktree",
  title = "Agent: new worktree + agent",
  description = "git worktree add -b agent/<task> next to the repo, then start an agent in it",
  category = "Agents",
  keywords = { "worktree", "branch", "parallel" },
  args = { task = "string?", agent = "string?", base = "string?" },
  run = function(ctx, args)
    local task = ask(args.task, "Task (becomes branch agent/<task>)", "fix-login-redirect")
    if not task:match("^[%w][%w%-_]*$") then error("task must be letters, digits, - or _", 0) end

    local root = on_host(ctx, { "git", "rev-parse", "--show-toplevel" })
    local tree = root .. "-" .. task
    local add = { "git", "-C", root, "worktree", "add", "-b", "agent/" .. task, tree }
    if args.base then add[#add + 1] = args.base end
    on_host(ctx, add, 120)

    local name = args.agent or "claude"
    on_host(ctx, concat({ "rex", "run", "-s", ctx.session_id, "--label", task, "-c", tree, "--" },
                        agent_argv(name)))
    return { task = task, branch = "agent/" .. task, worktree = tree, agent = name }
  end,
}

-- Several of the above at once: `rex do agent.fleet tasks=auth-tests,api-docs,flaky-ci`
rex.action{
  name = "agent.fleet",
  title = "Agent: fleet (one worktree per task)",
  description = "Comma-separated tasks; each gets its own branch, worktree and agent window",
  category = "Agents",
  args = { tasks = "string?", agent = "string?" },
  run = function(ctx, args)
    local list = ask(args.tasks, "Tasks, comma-separated", "auth-tests, api-docs, flaky-ci")
    local started = {}
    for task in list:gmatch("[^,%s]+") do
      started[#started + 1] = rex.invoke("agent.worktree", { task = task, agent = args.agent })
    end
    return { started = started }
  end,
}

-- Tests in a labeled split below, so I (or an agent) can `rex wait tests` and `rex capture -b tests`.
rex.action{
  name = "dev.tests",
  title = "Dev: run tests below",
  description = "Run the test command in a split labeled 'tests'",
  category = "Dev",
  args = { cmd = "string?" },
  run = function(ctx, args)
    local argv = { "rex", "run", "-s", ctx.session_id, "-b", ctx.block_id,
                   "--label", "tests", "--split=below", "--keep-open" }
    local dir = here(ctx)
    if dir then argv = concat(argv, { "-c", dir }) end
    on_host(ctx, concat(argv, { "--", "sh", "-c", args.cmd or "make test" }))
    return { label = "tests" }
  end,
}

-- The Omarchy box itself: warnings from the journal next to btop.
rex.action{
  name = "omarchy.monitor",
  title = "Omarchy: journal + btop",
  description = "New window: journalctl warnings (left) and btop (right)",
  category = "Omarchy",
  run = function(ctx, args)
    local w, err = rex.session.new_window{
      layout = rex.layout.horizontal(0.6,
        sh("journalctl -f -p warning --no-hostname -o short-iso"),
        sh("exec btop")),
    }
    if not w then error(tostring(err), 0) end
    return { window_id = w.window_id }
  end,
}

------------------------------------------------------------------------------------------------
-- 4. Resume rules: what Rex may restart on its own after a crash, reboot or server upgrade
------------------------------------------------------------------------------------------------

-- Built-in rules already trust claude, codex, copilot, crush, gemini, opencode and pi.
-- Tighten them: only resume agents that were working inside my code folders...
local CODE = { "~/src", "~/Projects", "~/Work" }
rex.set("resume.trust.claude.dir", CODE)
rex.set("resume.trust.codex.dir", CODE)

-- ...and never bring an agent back with its guard rails off: the flag is dropped on resume.
rex.set("resume.trust.claude.flags.--dangerously-skip-permissions", "drop")
rex.set("resume.trust.codex.flags.--dangerously-bypass-approvals-and-sandbox", "drop")

-- ssh doesn't report a resume command, so let Rex detect `ssh <host>` (and nothing more).
rex.set("resume.trust.ssh", {
  command = { "ssh", rex.match.any },
  detect = true,
})

-- Neovim sessions, but only session files from one directory (needs Neovim to report its
-- session command to Rex; see the Resume Rules docs).
rex.set("resume.trust.nvim", {
  command = { "nvim", "-S", rex.match.under("~/.local/state/nvim/sessions") },
})
```

<br>

### How the pieces work

<br>

- **Key sequences.** `rex.bind("ctrl+b>v", ...)` binds a two-key sequence; Escape cancels one halfway. A key either runs an action or starts a sequence, never both, so the prefix hides the client's own `ctrl+b` shortcut, which is what I want.
- **Modes.** A mode exists as soon as a key is bound in it (`"resize/h"`). `exclusive = true` means keys the mode doesn't bind do nothing, so a stray `q` in resize mode doesn't get typed into an agent's prompt. `once = true` on `client.mode.enter` leaves the mode after one shortcut: `ctrl+b a c` is "agents → Claude" and you're back to normal.
- **`here(ctx)`.** Actions get a `ctx` with the session, block, and client ids. Running `pwd` through `rex.exec.session` with `block = ctx.block_id` gives the focused terminal's directory on the session's host, which is how a new agent lands in the right repo even when the server is remote.
- **`agent.worktree` and `agent.fleet`.** `git worktree add -b agent/<task>` next to the repo, then `rex run --label <task> -c <worktree> -- claude`. The label is the API: `rex capture -b <task>`, `rex wait <task>`, `rex send -b <task>`. `agent.fleet` just calls `rex.invoke("agent.worktree", ...)` per task, so `rex do agent.fleet tasks=auth-tests,api-docs,flaky-ci` starts three agents from one command (or one prompt, if you leave `tasks` out).
- **`dev.tests`.** The homepage example as an action, with `--keep-open` so the output stays around after the process exits, for me or an agent to read.
- **Resume rules.** `resume.trust.claude.dir` limits where Claude Code sessions may be resumed. `resume.trust.<name>.flags.<flag> = "drop"` resumes the session *without* that flag (`"refuse"` would refuse to resume it at all). The `ssh` rule uses `detect = true` and `rex.match.any`, because ssh can't report its own resume command; with no `flags` listed, only `ssh <host>` with nothing after it is trusted. The `nvim` rule trusts `nvim -S` only for session files under one directory, so a resume can't be used to run arbitrary files.
- **Errors are local.** A bad `rex.*` call is skipped and the rest loads; a Lua syntax error fails the whole load, but on reload the server keeps the previous working config. Always `rex config check` first.

<br>

### The watcher

<br>

- The watcher is a separate long-lived script, because event handlers can't live in `init.lua`.
- On Omarchy, `notify-send` lands in mako.
- That means a blocked agent pops up on my desktop even if the Rex window is buried under six workspaces.

```lua
-- ~/.config/rex/scripts/agents-watch.lua
--
-- Desktop notifications (mako, on Omarchy) when an agent is blocked on me, finishes or errors,
-- and a red label on any terminal whose command exits non-zero.
--
--   rex do ~/.config/rex/scripts/agents-watch.lua --all
--
-- Event handlers can't live in init.lua (Rex ignores rex.on there), so this runs as its own
-- long-lived script. Check the exact payloads on your version with `rex events --all --json`.

local function notify(title, body, urgency)
  rex.exec({ "notify-send", "-a", "Rex", "-u", urgency or "normal", title, body or "" })
end

local function where(ctx)
  return (ctx.session_id or "?") .. (ctx.block_id and (" · " .. ctx.block_id) or "")
end

-- Programs that speak the Program Status Protocol (OSC 7501) report working/blocked/done/error.
rex.on("terminal.program_status_changed", function(ctx, ev)
  local state = ev.state
  if state == "blocked" then
    notify("🙋 An agent needs you", where(ctx), "critical")
  elseif state == "error" then
    notify("💥 An agent hit an error", where(ctx), "critical")
  elseif state == "done" then
    notify("✅ An agent is done", where(ctx))
  end
end)

rex.on("terminal.child_exited", function(ctx, ev)
  if ctx.block_id and ev.exit_code and ev.exit_code ~= 0 then
    rex.session.set_block_label{ block_id = ctx.block_id, label = "❌ exit " .. ev.exit_code }
    notify("Command failed (exit " .. ev.exit_code .. ")", where(ctx))
  end
end)

rex.on("terminal.bell", function(ctx)
  notify("🔔 Bell", where(ctx), "low")
end)
```

<br>

- Run it once, or keep it alive with a systemd user unit:

```ini
# ~/.config/systemd/user/rex-agents-watch.service
[Unit]
Description=Rex: notify when agents need me
After=graphical-session.target

[Service]
ExecStart=/usr/bin/env rex do %h/.config/rex/scripts/agents-watch.lua --all
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
```

```bash
systemctl --user daemon-reload
systemctl --user enable --now rex-agents-watch
```

<br>

### Installing it on Omarchy

<br>

```bash
# 1. the Rex package (on Omarchy the script skips the full system upgrade)
curl -fsSL https://pkgs.superlogical.com/rex/install.sh | sh

# 2. a personal server that starts at boot and survives logout (no sudo)
rex server install
rex server status

# 3. the config, then check and apply it
mkdir -p ~/.config/rex/scripts
$EDITOR ~/.config/rex/init.lua ~/.config/rex/scripts/agents-watch.lua
rex config check
rex config reload

# 4. teach the agents on this machine about Rex (skill + session-start hook)
rex skill setup --dry-run
rex skill setup

# 5. from the Mac / iPad: Add Remote Host… → ssh://me@spaceship
#    or, from any machine with the CLI:
rex -S ssh://me@spaceship ls
```

- I'd read the install script before piping it to a shell (old habits from my [Omarchy security journey](https://marina.nullstar.fun/blog/idea_omarchy_security.html)).
- I'd also read the [remote access docs](https://www.superlogical.com/rex/docs/linux/remote-access) before turning on Tailscale, because a connection to a Rex server can do anything that server can, including starting programs as your account.
- SSH is what the docs recommend: it uses the keys you already have, and nothing listens on the network but `sshd`.
- Built-in Tailscale (`rex server start --tailscale`) doesn't need Tailscale installed on the machine: Rex joins your tailnet as its own device, `rex` by default (`https://rex.<tailnet>.ts.net`), and your tailnet needs MagicDNS and HTTPS certificates turned on.
- By default, only the Tailscale user who owns the machine can connect. `--tailscale-allow-tailnet-members` opens it to anyone your ACLs allow, so leave it off unless you mean it.
- If you use Tailscale Serve instead, listen on `tailnet-serve://`, never `unix://`: with `unix://` the server starts without complaint but treats every tailnet caller as the account running `tailscaled`, usually root.

<br>

---

## 🪢 What I'd Tell a Friend Starting Tomorrow

<br>

- **Start with two agents, not ten.** Every practitioner I trust says the same: learn the rhythm with two or three, then grow. The ceiling is your review bandwidth, not the tool.
- **One task, one branch, one worktree, one label.** Never let two agents share a working directory. Name everything, because names are how you (and other agents) address work.
- ✨ **Make "done" mean "tested".** The agent should run the tests itself, in a pane you can read (`rex wait tests`), before it tells you it's finished. Reviewer agents are cheap; use them before you spend your own attention.

<br>

:::info Who writes ADRs?
- Usually whoever drives the decision, not a dedicated architect: the engineer proposing "bring in Kafka" or "split the service" drafts it.
- It's reviewed like code: opened as a PR, discussed in comments, and merging it means the decision is accepted.
- The tech lead or architect owns the practice (makes sure ADRs get written, often approves them) but doesn't write them all.
- The usual format is Michael Nygard's (2011): Title, Status, Context, Decision, and Consequences.
- Status goes from proposed to accepted, and later to superseded or deprecated.
- Old ADRs are never edited: a newer one replaces them, so the history of *why* stays intact.
- An agent can draft one (context, options, and tradeoffs), but a human makes and accepts the decision.
- Agents can write the documents, but the decisions belong to people.
:::

<br>

- **Invest in visibility.** A dashboard that tells you which agent is blocked on a permission prompt saves more time than a smarter agent. Program status, notifications and a session picker sorted by "waiting on you" are underrated.
- **Treat resume as a security boundary.** Anything that restarts commands on your behalf is one. Keep resume rules narrow, and never auto-resume with permission checks disabled.
- **Tickets are a great orchestrator.** If your team already lives in Linear, the Symphony pattern (ticket state as the state machine) gets you most of the way with very little new machinery.
- **Watch the bill.** Ten agents means ten agents' worth of tokens. Subagents for reading and summarizing, full sessions only for writing.

<br>

:::info When the plan is wrong
- A classic interview question: "Tell me about a time a plan was wrong. What did you do?"
- Answer it with STAR: Situation, Task, Action, and Result.
- **Situation and task**: about 20 tasks run in parallel, and a third of the way in, two "independent" slices both need the same data model, so agents keep undoing each other's work.
- **Action**:

1️⃣ **Pause**: stop the parallel work instead of pushing on.
2️⃣ **Decide**: write a short ADR that fixes the shared model, as one task that blocks the others.
3️⃣ **Re-split**: give each remaining task its own files.
4️⃣ **Enforce**: add a CI check that flags changes outside a task's declared files.

- **Result**: the conflicts stop, and the rest runs mostly hands-off.
- **Lesson**: pin down shared contracts before you parallelize, and revise the plan instead of defending it.
- Interviewers check that you noticed early, owned it without blame, changed the system instead of patching the symptom, and learned something general.
- Use a true story, because "what exactly did you change?" breaks invented details.
:::

<br>

---

## 🪢 Open Questions

<br>

- Do agents need to talk to each other at all, or is a shared task list plus good isolation enough for 90% of the work?
- Where should merge conflicts between agents get resolved: by a refinery agent, by the orchestrator re-planning, or by a human?
- How should resume and permission rules be shared across a team, when the same agent runs on laptops, build boxes, and cloud sandboxes?
- When the session layer (Rex), the desk (Conductor, the Codex app, Grok Build), and the orchestrator (Symphony, Missions) all start doing each other's jobs, which one becomes the place we actually live?
- How should an agent tell the world it's blocked? Today there are three channels, and none of them covers everything:

1️⃣ **Escape sequence** ([OSC 7501](https://www.superlogical.com/rex/docs/build/program-status)): in-band on the PTY, with no dependencies and harness-agnostic, but only the terminal emulator sees it, and it only exists while the program owns a TTY.
2️⃣ **[MCP](https://modelcontextprotocol.io/specification/latest)**: JSON-RPC between a host and its servers. [Elicitation](https://modelcontextprotocol.io/specification/latest/client/elicitation) lets a server pause a tool call and ask the user for structured input, which models "blocked on a question" well, but the signal stays inside the host; a multiplexer or a phone never sees it unless the host relays it.
3️⃣ **[Hooks](https://code.claude.com/docs/en/hooks)**: out-of-band commands the harness runs on lifecycle events. In Claude Code, `Notification` fires with types like `permission_prompt`, `idle_prompt`, and `agent_needs_input`, and `Stop` fires when a turn ends. Hooks are trivial to wire to `notify-send`, but event names and payloads differ per harness.

<br>

- Claude Code hooks run without a controlling terminal, and their `terminalSequence` output only allows OSC `0`/`1`/`2`/`9`/`99`/`777` and BEL, so a hook can't emit OSC 7501 itself.
- Today the terminal has to learn the state from the harness, or the harness has to speak the terminal's protocol natively.

<br>

:::info Reading OSC 7501, byte by byte
```
ESC ] 7501 ; state=blocked:kind=permission ESC \
```

1️⃣ **`ESC ]`** opens an *Operating System Command* (OSC), the same family terminals use for window titles (OSC 0/2), the working directory (OSC 7), hyperlinks (OSC 8), and notifications (OSC 9/777).
2️⃣ **`7501`** picks the handler; a terminal that doesn't know the number drops the sequence, so emitting it blindly is harmless.
3️⃣ **`state=blocked:kind=permission`** is a flat list of `key=value` pairs joined by `:`: "I'm blocked, and it's a permission prompt."
4️⃣ **`ESC \`** is the *String Terminator* (ST); many terminals also accept BEL.

- Feature detection: the program sends `OSC 7501 ; ? ST`, a supporting terminal answers on stdin (like a color query), and silence after a short timeout means no support.
- In shell, it's one line: `printf '\e]7501;state=blocked:kind=permission\e\\'`.
- The upside is that it rides the program's own output: no socket, side file, or dependency, and any agent can speak it to any terminal.
- The catch is that only the terminal emulator sees it, and multiplexers like tmux swallow unknown OSCs unless passthrough is on.
- It needs a live TTY, so headless runs, piped output, CI, and cloud agents have nowhere to send it.
- It's an event, not stored state: a terminal that attaches later missed it unless the program re-emits it.
- That's why it pairs well with an out-of-band channel (hooks, a state file, or a socket) for anything outside the terminal.
:::

<br>

---

#### ⬛️
