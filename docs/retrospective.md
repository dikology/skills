# retrospective — capabilities, destinations, support

Retrospective reviews agent sessions, not notes. It reads the transcripts one agent
runtime already saved, reports cross-session **Insights** with citations, proposes exact
**Retro candidates** for you to approve by number, and files the **Retro notes** you ask
for. It is the Library's one cross-project skill: it needs no
[Consuming vault](../GLOSSARY.md) and no Overlay, and it is the reason the Library's scope
is no longer vault-only.

One skill runs in three agents. The workflow, the inbox, the ledger and the suppression
rules live in a shared core; the parts that touch a runtime — where its transcripts are,
which session you are in, which instruction file a Rule belongs to — live in an
Agent adapter per runtime ([ADR-0003](adr/0003-agent-adapters-not-agent-forks.md)). An
adapter is not an Overlay: an Overlay configures a vault, an adapter configures a runtime.

## Install

**Claude Code** — through the marketplace, which ships all three skills:

```
/plugin marketplace add dikology/skills
/plugin install dikology@dikology-skills
```

**Qwen Code, Kimi Code, or any agent that reads Agent Skills** — the skill is a plain
folder with no installer and no package dependency. Copy `skills/retrospective/` into the
agent's own project skills directory. Another runtime can load the folder the same way, but
only the three below were measured, and any host needs `python3` on PATH for the entrypoint:

| Agent | Where the folder goes | Verified on |
|---|---|---|
| Claude Code | the plugin above, or `~/.claude/skills/retrospective/` | this Library's existing Claude integration |
| Qwen Code | `.qwen/skills/retrospective/` (project) — not `.claude/skills/`, which Qwen does not read | Qwen Code **0.28.3** |
| Kimi Code | `.kimi-code/skills/retrospective/` (project) | Kimi Code **2.7.2** |

Then run `/retrospective`, or say "retro", "what did we learn", "session review".
`/retrospective note <text>` files one note and stops.

Requires Python 3.9+ on PATH: every operation goes through
`python3 skills/retrospective/scripts/retrospective.py`, the skill's single entrypoint.

### Switching a working installation

The Library holds the only canonical retrospective source. An installed folder is a copy of a
release, never a fork to develop: switching means replacing the bytes where they already sit and
moving what was there before somewhere no agent looks for skills, so the rollback stays usable while
nothing independent keeps evolving. #37 did that on 2026-11-30 in the maintainer's vault: Library
0.3.0 at `.agents/skills/retrospective/`, the original Claude-specific skill frozen under
`.agents/skills-archive/`, its `ROLLBACK.md` carrying the restore commands.

That vault keeps one skill source per folder, which is why the copy sits under `.agents/skills/`
rather than `.qwen/skills/`: Qwen Code reads both as project skill folders, so a skill in either one
loads without a second copy. Observed on Qwen 0.29.1 — one release past the 0.28.3 this version
measures — in a session whose project held the skill only under `.agents/skills/retrospective/`,
which registered it once and no other copy of it. `.qwen/skills/retrospective/` stays the documented
path above; which folders a runtime happens to scan is not what this page's support claim is about.

A machine that made the switch has two state locations on it, because the original skill wrote a
different pair of files:

| | Where | Read by |
|---|---|---|
| this skill | `~/.retrospective/` (`RETROSPECTIVE_STATE_DIR`), created on the first write | the Library copy |
| before the switch | `~/.agents/retrospective/` — `inbox.md`, `ledger.md` (`RETRO_HOME`) | the archived copy only |

The Library copy reads nothing out of the second one, so notes filed before a switch do not turn up in
a report. Nothing was converted: a switch has to prove it left real state alone, and turning old
records into new ones is a separate decision for the maintainer.

Claude reaches this skill through the plugin or a `.claude/skills/` folder. That vault's plugin is
still pinned to `v0.2.0`, which ships no retrospective, so #37 added a
`.claude/skills/retrospective` symlink to the installed copy — the vault's own convention for
reaching a Claude session, and not exercised by a live Claude run during the switch. Once the plugin
is at 0.3.0 or later the symlink should go, so that one copy is the source.

## What you get in each runtime

Same on all three: note mode, current-conversation review, multi-session review over a
Retro window (`14d` by default, plus `week`, `today`, `yesterday`, `Nd`, `YYYY-MM-DD`),
`in <project>` filtering, a language modifier, 4–6 cited Insights, at most 7 numbered
Retro candidates, one approval reply (`1 3`, `all`, `none`), then the bookkeeping that
marks the reviewed sessions, records the declines and clears the handled notes.

What differs is everything the runtime owns. `python3 <entrypoint> capabilities
--adapter <name>` is the authority: the table below is one rendering of that answer, and where
the two disagree the answer wins and this page is the bug. Nothing here adds a capability an
adapter does not declare.

One filter is easy to trip over because it reaches further than it looks: a session under a
system-temp project path is held back from the digest *and* from full-session retrieval, so
drilling into a session the digest printed can still return nothing until you pass
`--include-temp`.

| | Claude | Qwen | Kimi |
|---|---|---|---|
| **Destinations** | inbox, **Memory**, Rule, Skill edit, Issue | inbox, Rule, Skill edit, Issue | inbox, Rule, Skill edit, Issue |
| **Memory** | supported, existing project-memory format | **unsupported** | **unsupported** |
| **Rule → this project** | `AGENTS.md`, else `CLAUDE.md` | `QWEN.md` | `.kimi-code/AGENTS.md` |
| **Rule → deliberately cross-tool** | the same file: `scope` is ignored | `AGENTS.md` | `AGENTS.md` |
| **Rule → personal / global** | never | your explicit request only | your explicit request only |
| **Optional signals, beyond Skill attribution** | insights facets, claude-reflect queue | session titles, slash commands | session titles |
| **Current-session identity** | newest transcript by mtime | `QWEN_CODE_SESSION_ID` | `KIMI_CODE_SESSION_ID` + workspace |
| **Parallel sessions told apart** | no | yes | yes |

### Where a Rule lands

A Rule Retro candidate always writes inside the originating project — the project the evidence
came from, never the one where the review happens to run. Which file is the adapter's
answer, not the skill's guess:

- **Qwen** writes `QWEN.md`, the file Qwen loads as shared project instructions.
- **Kimi** writes `.kimi-code/AGENTS.md`, the instruction file Kimi owns, so a rule you
  learned in Kimi does not quietly steer other agents.
- **Claude** keeps its existing selection: `AGENTS.md` when the project has one, else
  `CLAUDE.md`.
- A rule that is genuinely for every agent goes to the generic shared `AGENTS.md` — asked
  for on purpose (`scope: "cross_tool"`), not inferred by a run.
- A personal or global instruction file needs your explicit direction in that session
  (`scope: "global"` plus your own request); `all` never reaches one by itself.

### Why Memory is unsupported on Qwen and Kimi

Qwen keeps memory in generated indexes and a hidden native workflow. Editing those indexes
from outside risks overwriting what Qwen itself maintains, and recall may ignore the entry
anyway; emulating the native flow would mean spawning hidden agent sessions. Kimi has no
documented durable-memory destination in its core at all — and a durable observation is
not an instruction, so converting one into a Rule would change what it is. On both, a
Memory Retro candidate is reported as unsupported and writes nothing. Where you want the
observation kept, the skill offers it as a Rule or an Issue and you decide.

## Supported versions and platform

Compatibility is claimed **only** for the versions measured: Qwen Code 0.28.3, Kimi Code
2.7.2, and the Claude integration preserved through the migration. How firmly each one is
held differs, and [the changelog](../CHANGELOG.md) carries the numbers: Qwen's shape work was
confirmed by a real headless session on these bytes, Kimi's rests on fixtures over
version-matched 2.7.2 storage and event shapes plus the behavior matrix — no live Kimi session
of this release's bytes was spent, so a 2.7.2 install that differs from the shapes recorded
there is the place this skill is least likely to notice. **macOS** is the verified platform;
the code avoids needless platform assumptions, but Linux and Windows support is not claimed.
Neither Qwen nor Kimi publishes a versioned transcript schema, so
both parsers tolerate unknown fields and unknown events rather than rejecting a session
they half-recognise — which buys tolerance, not a guarantee about the next release. Qwen
`current-session` prints the version in `QWEN_CODE_STARTUP_VERSION`, so a run against an
unverified build is visible in the summary rather than assumed. Treat that line as a
disclosure, not proof of the binary: it is the environment's claim, and a session started
inside another Qwen session inherits that one's number.

## Limits that shape a report

**Current session.** Claude has no per-process session identity in a transcript, so it
takes the newest transcript by modification time. Open two Claude sessions in one project
and a note can land on the other one. Qwen and Kimi read a real session id from the
environment their CLI exports (`QWEN_CODE_SESSION_ID`; `KIMI_CODE_SESSION_ID` plus a
workspace id), so they tell parallel sessions apart. Where that environment is missing,
`current-session` reports identity unavailable and your note is filed without one — a
limitation is never a reason to discard what you asked to keep.

**Skill attribution.** All three are partial, and "no skills recorded" is never proof none
was used. Claude reads attribution records, Skill tool calls and recorded slash commands.
Qwen reads slash commands marked as sent to the model, plus Skill tool calls — a custom
slash command can be counted as a Skill, and a headless run that invokes a Skill by name
records neither. Kimi reads native `skill.activated` events and their origins; older or
imported sessions carry none. A report says which of these shaped it.

**Recording and retention.** Sessions exist only where the runtime was saving them. An
empty store is a data-availability warning, not an empty history: recording may have been
off, or Claude's retention window may have passed. Kimi saves persistent print sessions,
so a `-p` run is reviewable. Qwen subagent transcripts under `projects/<slug>/subagents/`
and Kimi subagent wire streams are not sessions and never add to a human-prompt count;
their contents are not an analysis signal in this release.

**One runtime per run.** A Retrospective reads one adapter's history. It does not
aggregate Claude, Qwen and Kimi sessions into a cross-agent review, and there is no such
claim here to read into a report.

**Unknown runtime.** Detect nothing, guess nothing: an unknown runtime reviews only the
conversation visible to it, and never scans another agent's directories. Installed CLIs
and foreign agent folders are not evidence of where you are running.

## State

`~/.retrospective/` holds it: `inbox.jsonl` for notes, `reviewed.txt` and `declined.txt`
for the ledger. `RETROSPECTIVE_STATE_DIR` moves the parent directory. The inbox and the
declines are **shared across agents** — a proposal you declined in Qwen is not resurrected
by a Kimi run — while reviewed sessions are namespaced `<adapter>:<complete session ID>`,
so two agents' ids can't collide. Legacy bare UUIDs stay Claude's, with no forced rewrite
of state you already have. Hand-edited lines are preserved, writes are atomic, and
concurrent runs serialize behind a lock. No ID is truncated.

## Privacy

Transcript scanning is local. Nothing is uploaded, there is no telemetry and no new
external service; transcript content enters only the working context of the agent running
the review. GitHub Issues are never created by analysis: a Retro candidate needs your explicit
numeric approval, a GitHub remote in the originating project, and it gets the repository's
triage label when that label exists. Plugin caches, optional-signal stores and this
skill's own source are never destinations.

## Release evidence (0.3.0)

Recorded in [CHANGELOG](../CHANGELOG.md) and required by
[ADR-0002](adr/0002-tickets-carry-evidence-releases-carry-criteria.md): adapter correctness
evidence and behavioral Gate evidence are separate claims, each with its own denominator,
and no adapter's column supports a claim about another. Reproduce with
`python3 labs/evals/retro_gate.py` (offline, ~1 minute) and, for the real end-to-end
draws, `python3 labs/evals/retro_gate.py --adapter qwen --live` or
`--adapter kimi --live` — which spend live model sessions and need a version-matched CLI
(`RETROSPECTIVE_KIMI_BINARY` when `kimi` on PATH is not 2.7.2). An unspent live check
prints `—`, never a pass.

0.3.0 starts with Stable and Candidate identical, so the copy you install and the copy that was
scored are the same bytes. Every change after it follows the Library's normal cycle: edit the
Candidate under `labs/retrospective/`, score it with `retro_gate.py`, and only then promote it
over `skills/retrospective/`. Promotion for this skill is that Gate plus a maintainer copy, not
`run_evals.py --promote` — there are no scripted vault cases for a skill that reads sessions
([how the harness runs it](../labs/evals/README.md)).
