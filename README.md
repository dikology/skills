# skills

Agent skills for people who think in an Obsidian vault, for reviewing the agent sessions
themselves (since 0.3.0), and for auditing the agent context a repository ships. MIT licensed,
versioned, and installable as a Claude Code plugin marketplace.

| Skill | What it does |
|---|---|
| [`companion`](skills/companion/SKILL.md) | A challenger-style thinking partner. It reads your notes before it speaks, takes a position, quotes your own past writing where it contradicts you, and ends every session with a next-move menu. |
| [`improve`](skills/improve/SKILL.md) | A structural review of one note. It reads the note and the notes that link to it, replies with a diagnosis ending in numbered proposed moves, changes no file until you approve moves by number, then applies only those, keeps your prose verbatim, and logs what it did. |
| [`retrospective`](skills/retrospective/SKILL.md) | A retro over your agent sessions. It reads the transcripts one agent runtime already saved — Claude, Qwen or Kimi — reports 4–6 cross-session Insights with citations to the projects and sessions behind them, then proposes at most 7 exact writes (Rule, Skill edit, GitHub Issue, and Memory on Claude) that it applies only after you reply with numbers. Needs no vault and no Overlay. [Capabilities, destinations, supported versions and limits](docs/retrospective.md). |
| [`reviewing-agent-context`](skills/reviewing-agent-context/SKILL.md) | An audit of a repository's agent context. A deterministic validator walks the tree and reports what each instruction file, rule, skill, doc and generated artifact costs to load, beside the machine-decidable rubric lines it breaks: broken and over-deep links, orphaned bundles, oversized bodies, time-sensitive claims, duplicated passages, the always-tier token budget. Then you decide what to keep, merge, move or delete against the rubric. It also executes any skill's `evals/cases.json` and prints one verdict per case. Needs no vault; its scripts need Python 3.9+. |

Status: **0.1.1, 0.2.0 and 0.3.0 are released** — tag `v0.3.0` is pushed, so 0.3.0 can be
pinned at the tag. `retrospective` joins the plugin with its Stable and Candidate copies
byte-identical, and the tag's annotation names what was measured on those bytes and what was
not. **0.3.1 is open as a pull request**: both manifests read `0.3.1` and list four skills, and
`reviewing-agent-context` joins the plugin in that release — until this PR merges and `v0.3.1` is
cut, pinning `v0.3.0` does not give it to you. [The changelog](CHANGELOG.md) says what this copy
rests on and what it does not. This stays 0.x until about ten real-vault sessions need no
workaround, so the Overlay contract may still change.
See [CHANGELOG](CHANGELOG.md).

[中文版 README](README.zh.md)

## Install

**Claude Code**

```
/plugin marketplace add dikology/skills
/plugin install dikology@dikology-skills
```

To pin a version, add the marketplace at a release tag instead, so the skills
don't change under you until you move the tag:

```
/plugin marketplace add https://github.com/dikology/skills.git#v0.3.0
/plugin install dikology@dikology-skills
```

Open your vault and run `/companion`, or say "challenge me on <topic>". To review
one note, run `/improve [[note]]`, or say "improve this" about the note you're in.
Run `/retrospective` anywhere — it reviews agent sessions, not notes — or
`/retrospective note <text>` to file one line for a later review.

**Cursor, Codex or any agent that reads Agent Skills.** Each skill folder under `skills/`
is a plain skill. Copy `skills/companion/`, `skills/improve/`, `skills/retrospective/` and
`skills/reviewing-agent-context/` into your agent's skills directory — for qwen that is
`.qwen/skills/<name>/`, not `.claude/skills/`, which qwen does not read; for Kimi it is
`.kimi-code/skills/<name>/`.

**retrospective and reviewing-agent-context need Python 3.9+** as well: every retrospective
session, note, destination and state operation goes through
`python3 skills/retrospective/scripts/retrospective.py`, its one entrypoint; the context
audit goes through `python3 skills/reviewing-agent-context/scripts/audit_context.py <repo>`,
with `run_skill_evals.py` beside it for a skill's cases. Standard library only — no package
to install, no installer, no telemetry. retrospective reads the transcripts your agent
already saved, on the machine they were saved on.

## The pattern: generic skill + Overlay

A skill you use every day ends up full of your own specifics: your index page, your
log format, your folder names, examples from your own life. Publishing a "clean" fork
gives you two copies. You keep using the private one, and the public one rots.

This Library takes a different route ([ADR-0001](docs/adr/0001-overlay-not-fork.md)):

- **The skill is generic.** It assumes an Obsidian vault and nothing else.
- **Your vault holds an Overlay for each skill**: a short section named after it
  (`## Companion`, `## Improve`) in its `CLAUDE.md` or `AGENTS.md`, telling that skill
  where your things are. Install two skills and you have two Overlays; one may point
  at another in prose ("index, log, skip list: as in `## Companion`").
- **Every Overlay field has a fallback**, and the skill says out loud when it uses
  one. A vault with no Overlay still gets a working session.

The skill lists what it expects from your vault in one place, its
`Requires from the consuming vault` section. An Overlay looks like this:

```markdown
## Companion

- index: [[home]]
- log: `journal/thinking-log.md`
- filing target: `## Lines I said`
- skip list: the `clippings/` folder
- soft topics: `health/`, #grief
- lang: zh

Also: when I mention a book, check `reading/` first.

## Improve

- index, log, skip list: as in `## Companion`
- schema: `meta/note-types.md`, the type is the `type:` property
- maturity: `status` — seed, growing, solid, stable; joins the index at solid
```

Here `lang: zh` pins replies to 中文, which turns thinking sessions into language
practice. Leave it out and companion replies in whatever language you write in.
Quotes from your notes always stay in their original language.

Every field is optional. When one is missing, the skill names it once and says which
fallback it uses.

**companion** reads `## Companion`:

| Field | What it tells companion | Fallback when absent |
|---|---|---|
| `index` | The page orient starts from | Search the vault for the topic |
| `log` | A file that takes one line per session; an unpicked Close menu is logged as `menu unpicked` and named once next session | Write nothing |
| `filing target` | The heading under which `[a]` files your own line, verbatim and dated, on the note the session was about | Hand the line back in chat for you to place |
| `skip list` | Notes, folders or callouts that are never your voice, so never quoted | Only folded `> [!quote]- AI capture` callouts and the log, which are skipped in every vault |
| `soft topics` | Folders or tags where the challenger posture is off: no positions, no devil's advocate | Only saying "this is raw" mid-session softens it |
| `lang` | A reply-language pin | Reply in the language you write in |

**improve** reads `## Improve`:

| Field | What it tells improve | Fallback when absent |
|---|---|---|
| `index` | The catalogue a promoted note joins | Skip the index step, and drop the INDEX line |
| `log` | A file that takes one line per note per session, and optionally its op vocabulary (default ops `improve`, `promote`, `split`) | Write nothing |
| `schema` | Where the expected sections per note type live, and the frontmatter property naming the type | Infer the structure from the note and its siblings, and say so |
| `maturity` | The frontmatter property, its ladder, and the level at which a note joins the index | No MATURITY section and no promotion moves, not even a deferred one |
| `verification marker` | How an unsourced claim is flagged | An HTML comment, `<!-- NEEDS VERIFICATION: <reason> -->` |
| `skip list` | Text that is never your voice, so never reworded, flagged or linked inside | Folded `> [!quote]- AI capture` callouts only |

With no `## Companion` Overlay at all, companion's first session says so, asks for
every field in one message, shows the section it would write, and writes it only after
you approve. Decline and the session runs anyway on the fallbacks. A vault with no
notes gets a chat-only session: no quotes, no contradictions.

With no `## Improve` Overlay, improve names all six fallbacks once in the diagnosis
header and goes on: it still reads the note, still proposes numbered moves, still
writes nothing until you approve. It never writes an Overlay for you. Either way the
hard rules are in the skill, not the Overlay: your prose stays verbatim unless you ask
for a rewrite, the diagnosis turn changes no file, and an unapproved move is declined.

Anything after the fields is your own instruction. The skill follows it but never
depends on it, so the same skill works in a vault that has none.

Every vault skill in this Library follows the same rule, so you can borrow the pattern for
your own skills: keep the skill generic, declare what it needs from the vault with a
fallback for each item, and let each vault say the rest.

## Retrospective: the skill that is not about your vault

`retrospective` reads agent transcripts, not notes, so there is no vault for an Overlay to
configure and the pattern above does not apply to it ([ADR-0003](docs/adr/0003-agent-adapters-not-agent-forks.md)).
What replaces it is an **Agent adapter**: one shared core owns the workflow, the inbox, the
ledger and the suppression rules, and one adapter per runtime owns transcript discovery,
current-session identity, capability claims and write destinations. The skill never calls an
adapter directly — it goes through one entrypoint, and the adapter's `capabilities` answer
is the only machine-readable list of what is supported. A capability an adapter does not
declare is disclosed as unsupported, never quietly replaced with Claude-shaped behavior.

The short version of what that means for you:

| | Claude | Qwen | Kimi |
|---|---|---|---|
| Memory Retro candidate | written, existing format | **unsupported** | **unsupported** |
| Rule → this project | `AGENTS.md`, else `CLAUDE.md` | `QWEN.md` | `.kimi-code/AGENTS.md` |
| Rule → deliberately cross-tool | the same file: `scope` is ignored | `AGENTS.md` | `AGENTS.md` |
| Rule → personal / global | never | your explicit request only | your explicit request only |
| Skill edit, Issue, shared inbox, declines | yes | yes | yes |

Measured on **macOS**, against **Qwen Code 0.28.3** and **Kimi Code 2.7.2**, plus the preserved
Claude integration; no other version, no Linux or Windows, and no cross-agent aggregation of
Claude + Qwen + Kimi sessions into one review is claimed. The two version claims are not equally
heavy: Qwen's shapes were confirmed by a real headless session of the shipping copy, while
Kimi's rest on fixtures over version-matched 2.7.2 storage and event shapes plus the behavior
matrix — no live Kimi session of these bytes was spent, and [the changelog](CHANGELOG.md) says
so rather than rounding it up. One run reads one adapter's history,
Claude's current-session identity is the newest transcript (so parallel Claude sessions can be
mistaken for each other), skill attribution is partial in all three runtimes, and an empty
transcript store is a data-availability warning rather than proof you did nothing.
[docs/retrospective.md](docs/retrospective.md) is the full capability and destination matrix,
with every limit spelled out.

## Repo map

- `skills/` holds the stable skills, the ones the plugin ships. It is the plugin root:
  an install copies this folder and nothing else. Its `.claude-plugin/` holds the
  plugin manifest.
- `labs/companion/`, `labs/improve/`, `labs/retrospective/` and `labs/reviewing-agent-context/`
  are the Candidates: the working copies, one per skill, scored against the stable copy
  before either may replace it.
  Tests and fixtures live in `labs/evals/`, never inside a shipped runtime package. The one
  thing that does ship is a skill's own `evals/cases.json` — that is data the skill runs, not a
  test of the harness, and R7.1 demands it sit beside the skill it describes.
- `labs/evals/` is the eval harness: synthetic Fixture vaults, scripted sessions,
  graders. It runs any skill by name (`run_evals.py improve`), taking that skill's
  cases from `labs/evals/cases/<skill>.json`. `retro_gate.py` scores the retrospective
  behavior matrix one column per Agent adapter. `test_audit_context.py` and
  `test_run_skill_evals.py` are the context validator's own suites — deterministic, no
  model, and collected by the same `unittest discover` run as everything else here.
- `.claude-plugin/` at the repo root holds the marketplace manifest.
- `GLOSSARY.md` is the glossary: Overlay, Agent adapter, Corpus, Consuming vault, Fixture
  vault, Stable/Candidate, Retrospective, Retro note, Retro candidate.
- `docs/retrospective.md` is retrospective's capability, destination and support matrix.
- `docs/adr/` holds the decisions and the reasons behind them.

## License

[MIT](LICENSE)
