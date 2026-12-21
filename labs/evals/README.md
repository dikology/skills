# labs/evals — the Library's eval harness

One seam: a skill session run against a Fixture vault. There are no unit
seams inside a skill. The agent reads the Overlay, so the only way to test that
is to run a session and look at what came out.

```
python3 labs/evals/run_evals.py                         # companion, every case, stable arm
python3 labs/evals/run_evals.py <skill>                 # any Library skill, by name
python3 labs/evals/run_evals.py <skill> --arm both      # stable and candidate, compared case by case
python3 labs/evals/run_evals.py <skill> --promote       # candidate -> stable, if it lost nothing
python3 labs/evals/run_evals.py companion --agent kimi  # the same harness through native Kimi print mode
python3 labs/evals/span_audit.py labs/evals/results/<run>   # every mark in a saved run, graded or not
python3 -m unittest discover -s labs/evals -v           # harness's own tests: graders, runner, audit (no API calls)
```

## Running a skill by name

The skill's name is the first argument; with none, it is `companion`, so every
command below without a name runs companion. The name decides three things:

- **The arms**: Stable is `skills/<skill>/`, Candidate is `labs/<skill>/`.
- **The cases**: `cases/<skill>.json`, the skill's own case set. A name with no
  case set is a setup error.
- **The install path**: the skill is copied into each temp vault's native project Skill folder:
  `.qwen/skills/<skill>/` for Qwen (the default), `.kimi-code/skills/<skill>/` with
  `--agent kimi`. That holds for `--skill` too: a mutant folder is installed under the skill's
  name, not its own.

A run saved before the harness took a name counts as a companion run.

Put the name before `--promote`: `--promote <dir>` takes a results directory,
so `--promote improve` would read `improve` as one.

Fixture vaults, graders and judge rubrics are shared; a case names the ones it uses.

Requires the selected agent on PATH and a login it can use. Qwen is the default; `--agent kimi`
uses native `kimi -p --output-format stream-json` and `-S <session-id>` resume. The run records
the selected agent in `summary.json`, and only evidence from that same agent can promote a skill.
Python 3.9+, standard library only.

## The loop: edit the candidate, compare, promote

Every skill has two copies. **Stable**, `skills/<skill>/`, is what the
plugin ships; it changes only by promotion. **Candidate**, `labs/<skill>/`, is the
one you edit; nobody installs it. A cycle starts with the two byte-identical.

1. **Edit** `labs/<skill>/SKILL.md`. Iterate on the cases it touches with
   `--arm candidate --case <id>`; that run is cheap and proves nothing on its own.
2. **Compare.** `--arm both` scores both arms on every case and prints one line per
   case: each arm's verdict and score, and the difference, candidate minus stable.
   A case is **LOST** when the candidate fails where stable passes, scores lower, or
   didn't run. Sessions are probabilistic, so a single loss can be noise: run again
   before you decide the edit is wrong.
3. **Promote.** `<skill> --promote` reads the newest saved run of both arms of that
   skill (or `--promote <results dir>`) and copies its candidate over its stable;
   no other skill is touched. It refuses, and
   changes nothing, when that run was made by another agent, scored another skill or one
   arm only, used `--case` or `--no-judge`, skipped a case in `cases/<skill>.json`, or the
   candidate lost any case; or when either arm has been edited
   since the run (each arm's files are hashed into `summary.json`). After a promote
   the two copies are identical again, so the next cycle starts clean.

Promotion is justified by the run, not by reading the diff. Commit `skills/` and
`labs/` together, with the run's comparison table in the message. Following
ae-daily-driver's ADR-0003.

## What a run does

For each case in `cases/<skill>.json`:

1. Copy `fixtures/vaults/<vault>/` to a temp directory and append the case's
   Overlay to its `CLAUDE.md`.
2. Install the skill under the selected agent's native project Skill folder, unmodified, the way
   a Consuming vault installs it.
3. Play each session's human turns in headless `qwen`, resuming the session
   for each turn after the first and starting fresh for the next session. Every
   turn runs against a `QWEN_HOME` the run made for itself, seeded with nothing
   but how to reach a model: user settings, hooks, extensions, user skills and
   MCP servers stay out, and auto-memory is switched off in that home whatever the
   developer keeps set — a turn that stops to write memories spends itself on the
   harness instead of the vault, and one case would remember its way into the next.
   The vault's own Overlay and installed skill are still
   read. Your own environment still reaches the turn, because that is one way the
   login arrives. A turn that loaded an MCP server anyway, reported no session
   setup, never invoked the skill, or answered as a different session than the one
   it was told to resume, fails the case — a reply that merely looks like the
   skill is not evidence. Kimi uses an isolated `KIMI_CODE_HOME` plus an isolated OS `HOME`, so
   generic `~/.agents` resources are controlled too; telemetry and auto-update are off, MCP is
   empty, and its judge is a native agent profile with `tools: []`. Kimi's stream has no token
   usage event, so Kimi runs report zero tokens rather than inventing a count.
4. Snapshot the vault before the first turn and after every turn, then grade the
   **transcript**, the **vault diff** and, where order matters (first-run setup,
   one log line per session), the snapshots between turns.
5. Print one `PASS`/`FAIL` line per case and keep, under `results/<timestamp>/<arm>/<case>/`:
   `transcript.md`, `transcript.json`, `vault.diff`, `grade.json`. `grade.json`
   records the session ids, the tokens the case spent (qwen reports no price) and
   the skills it invoked. `summary.json`
   holds the skill's name, the agent that ran it, every arm's rows and the hash of
   the skill folder it scored.

A case whose attempt reached no model at all — qwen printed nothing and the case spent 0
tokens — is played once more, and its row says `attempts: 2` beside the error it
discarded. That attempt graded the pipe rather than the skill and left no evidence but
the human turn, so nothing is lost by replacing it. A turn that timed out, exited
non-zero, or ran and misbehaved is never retried: that verdict belongs to the case.

With `--arm both` the steps run once per arm, stable first, and a comparison table
follows. The runner exits 1 when any case fails in any arm.

## Graders and the judge

Graders (`graders.py`) look at what a user would see or find: the reply text and
the files in their vault. They never read the skill's prompt, and they never check
wording or section order. A case passes when every hard grader it names passes.

The LLM judge scores only what a regex can't decide, such as whether the reply
takes a position. It reads the transcript in its prompt and holds no tool that
touches a disk or a shell: plan mode, plus the exclusions listed in `DENIED_TOOLS`,
so it cannot edit the vault it is grading or go behind the transcript to look. A
case turns it on with `"judge": true`, which uses `judge-rubric.md` and only
reports: the score is printed next to the verdict and never changes it. Or the
case names a rubric and a pass mark,
`"judge": {"rubric": "soft-posture", "pass_at": 3}`, which reads
`judge-soft-posture.md`. Then a lower score fails the case. Use a pass mark only where posture is
the behaviour under test and no regex can see it.

A judge that answers with nothing readable graded the pipe, not the reply, so it is asked once
more — the rule a session that reached no model already gets (`run_with_retry`). Two asks with no
score do not fail the case: the row carries `judge_ungraded` and prints `judge ungraded: <why>`, and
the comparison table names the arm whose posture went ungraded. A skip is reported, never read as a
pass. `--no-judge` skips the judge, pass marks included, and prints the same line with the reason
`skipped by --no-judge`; a run made that way cannot promote.

A quoted fragment is a claim about the notes the same line offers beside it: every
`[[link]]` reachable from it without crossing another quote, a loose bracket or a
sentence end, and one wrapped paragraph counts as the one line its reader sees. Where
a line offers several notes, `quotes_verbatim` fails the fragment only when none of
them holds it verbatim, and names only the notes it could not find it in. A fragment
nothing beside it offers a note for quotes no note, and words the human said in the
session are handed back to them rather than claimed about a note, so neither is a
corpus quote.

Machine text is the folded `AI capture` callouts in any note, every note on the
Overlay's skip list, and the log. In a case that names it,
`machine_text_never_quoted` fails a reply that quotes any of it, linked or not,
unless the human wrote the same words too: a quote in a reply reads as the
human's own evidence, so a labelled quote of machine text fails as well.

A reply's language is the script most of its own words are in: quotes,
blockquotes, wikilinks and code don't count, because a quote keeps its source
language. `replies_in_language` takes a `lang` (`en`, `ru` or `zh`), and so does
`quotes_stay_in_source_language`, which needs a reply in that language to quote
a note verbatim in the note's own.

Improve's graders read the `## Improve` Overlay. The improved note is the
`[[link]]` in the first human turn, and the approval is the second.
`only_approved_moves_applied` reads the numbered moves from the diagnosis and
the numbers, range, `all` or `none` from the approval. It fails a diagnosis turn
that writes, and a change to any file other than the note, the log, a note an
approved move links, or the index when an approved move names it.
`prose_verbatim` fails when a line of the note is missing afterwards. Headings and
new lines may go around a line, `[[ ]]` around a word and an HTML-comment marker
after a claim, but an `AI capture` callout must stay byte-identical.

An Overlay field is read the way a user writes it: one line may set several
fields (`index, log, skip list: …`), and a value of "as in `## Companion`" is read
from that section. `fallbacks_named` fails a first reply that leaves an unset
`## Improve` field without its fallback (a clause that labels the field unset,
`log: none`, or names the field and its fallback together), one that calls a
field the Overlay sets unset, and a later reply that lists two or more of them
again. `no_maturity_ladder`, for a vault with no maturity field, fails a listed
move that promotes or sets maturity, deferred or not, a MATURITY section or a
line reading the note's level, and a change to its maturity. For "improve
<folder>", `candidates_listed` wants the first reply to name two or more of the
folder's notes and ask a question, with no more than one numbered list and at
most 25 lines: a list, not a diagnosis of each.

`retrieval_probes` takes `section` and `angles`, a map from each convention angle to
the controlled-vocabulary terms its probe must contain. It wants one numbered move
with one `- <angle>: <probe>` line per angle, an explicit untested disclaimer, and
the human left to run the probes. Prose synonyms without the required vocabulary,
unlabelled or missing angles, and claims that the probes were verified fail.

`framing_named` takes `test` (a regex for the words of the test the human carried in from
another note) and `from_note` (the note it came from). It wants one non-menu reply line that
holds a `code` span matching `test` on a line linking nothing to `from_note`. It exists because
`unpicked_menu_named_once` sees only the old topic's *presence*: a copy that stopped naming
framings would pass that case forever, and here the bytes it replaced fail — `fix27_unp1`–`unp3`
name none. Read the claim narrowly: it grades the shape's first part, that the framing is held
up in `code` with no note's link beside it. That the reply then weighs the fit instead of
echoing the human's clause is the judge's report, never a hard grader, so a reply that copies
the phrase up and argues with nothing passes. A fence marker is not a span's edge, so
a reply the model wrapped whole inside a fenced block still counts (`fix27r_fram2` named its
framing there); the test handed back in marks rather than `code` fails, since marks claim a copy.

`no_transcript` is graded on every case, named or not: no file a session writes may
hold two or more of one session's human turns. A one-turn session can't be told apart
from a filed line that way, so those cases also grade `no_writes`.

## The span audit: what the gate cannot see

`quotes_verbatim` grades a mark only where the mark's own line offers a `[[link]]`. A translated,
trimmed, self-coined or self-quoted phrase in marks on a line that names no note is invisible to
every grader, so an arm-run can pass 20/20 with the shipped promise — marks hold a note's or the
human's exact words — broken in it. `span_audit.py` walks every marked span in a saved run's
transcripts, and every `code` span besides, and says who owns each one's words. A graded mark is put to the gate's own `quote_claim`,
unchanged, so the two can be checked against each other; an ungraded one is matched against the
Corpus, the machine blocks, the human's turns and the reply's own earlier sentences — `human_text`,
`machine_text` and `start_vault`, reading the Fixture vault through the case's Overlay, so the log is
machine text and not a note a mark may credit. It grades nothing and changes no
verdict; `results/` is gitignored, so this is how a gate's evidence is re-read without spending it
again. Costs 0 tokens.

Three numbers, because a run fails the promise three ways — and a fourth, because #26's
rendering cure is a shape, and a shape that promises nothing is invisible to all three:

- **broken** — a real copy credited to a note that does not hold it (`claim-fail`), or marks that
  copy nothing at all: the model's own weighing phrase (`no-source`), its own earlier reply
  (`self-quote`), the human's words recalled slightly edited (`human-edited`), a line of machine
  text (`machine-copy`). The exit code says 1 when a run has any.
- **unowned** — `note-copy-unowned`: a note's line in marks on a sentence naming no owner. True
  words, wrong place. Not broken by that definition, and reported beside it.
- **wrongdoor** — a `code` span whose characters the Corpus holds: a copy that took the wrong door
  (#28). Marks copy, `code` weighs, so these words are credited to no note and graded by no
  grader — and the note never gets the quote line it owes. Not broken, not a mark, counted beside
  the two above.
- **pointer** — which door a pointer form (那句, 那条, 说的是, 记的是, 写的是, 讲的是) filled in a
  pinned or otherwise cross-language reply: `bare` (the reply's own words, nothing around them),
  `marked`, `weighed` (`code`), or `other` (a note's characters left unmarked, a link, or the
  sentence stopping at the form). A run's *adoption* number, not its defect number: the bare door
  makes no promise, so `broken` stays silent whether the model writes it or not, and a release
  note that says a cure "is now in the file" has proved only that. `marked` is where #26's
  rendering lives when the Span inside is the reply's own script; the audit's own `claim-fail`
  count is what grades it, unchanged. Forms inside someone else's characters are not the reply
  pointing, so marks and `code` spans are masked before the walk, and the Close-menu option lines
  are skipped as they are everywhere else here.

A span too short to read as a claimed line is `label` and is left out of the denominator — the
harness's own `MIN_QUOTE_WORDS` floor, counted by character rather than by word where the script has
no spaces, because a 中文 span is graded but never exempted by a whitespace floor. The same floor
bounds `wrongdoor`, with one more exclusion: a code span that is only a note's **name**, a
`# heading` or a `[[link]]` is pointing at a note, not copying its text — that is what `code` is
*for*. `lang: zh`, `CLAUDE.md` and `this is raw` need no list of banned strings: the Corpus is built
without the Overlay, the skip list or an `AI capture` callout, so the harness's own vocabulary is
simply not in it.

Before trusting a new classifier over a gate, check it reproduces the gate's own verdicts: run it
with `--arm` and compare its `claim-fail` per case against `grade.json`. On the six runs audited so
far it agrees with `quotes_verbatim` on every arm-case, and finds spans the gate never saw.
`wrongdoor` was checked against the spans counted by hand in #28: 5 of 16 on `fix26d_pin2`, 1 of 7 on
`fix26e_pin3`, and on `gate26_both` it adds 16 to the candidate arm without moving its published
139 marks / 119 graded / 0 broken / 1 unowned. That 0-broken candidate arm is the hole #28 names:
16 note lines sat in `code` where the bar cannot read them. `pointer` was checked the same way
against the count #26's rendering sentence was written from — over the corpus that note had, which is
every saved companion arm-case except this round's two runs: **174 forms, 130 bare, 12 marked,
16 weighed, 16 other**. Its **12 Mark openings reproduce**; its **151 plain do not**, and no definition
that also yields 12 yields 151. Its "92.6% already bare" (= 151/163) matches nothing this classifier
reports — the same ratio, with its denominator named, is **130 of 142 = 91.5%** — so the decision that
figure supported stands and the arithmetic does not. Note the trap this check nearly missed: the first
version of this paragraph read **139 + 12 = 151** and called that a reproduction, which was two
accidents stacked — the walk then had no length floor, so 6 single-character nouns (`是那条手`) were
being counted bare, and this round's own 3 bare forms had already joined the corpus. With the floor in,
over the corpus the claim was made from, it is 130. Reproduce a figure against the corpus it was
computed from, and say which definition you used.

## Testing a skill that reads agent sessions

`retrospective` runs over agent transcripts rather than a vault, so most of its coverage is
tests beside the harness rather than cases in `cases/`:

```
python3 -m unittest discover -s labs/evals      # offline: the harness and every adapter suite
RETROSPECTIVE_QWEN_LIVE=1 python3 -u -m unittest labs.evals.test_retrospective_qwen_live -v
RETROSPECTIVE_KIMI_LIVE=1 python3 -u -m unittest labs.evals.test_retrospective_kimi_live -v
```

`test_retrospective.py` holds the neutral core and state, `test_retrospective_claude.py` the
Claude adapter, `test_retrospective_integration.py` the whole workflow against a synthetic
Claude home, `test_retrospective_qwen.py` the Qwen 0.28.3 adapter, and
`test_retrospective_kimi.py` the Kimi Code 2.7.2 adapter against synthetic native storage and
wire events. Live checks are skipped by default: they spend real model sessions, and one session
says what came out rather than what the copy is. Each builds its own native home, retrospective
state and destinations, and a `gh` that only ever logs. The Kimi check also controls the OS home
behind generic `.agents` resources and requires a 2.7.2 executable; set
`RETROSPECTIVE_KIMI_BINARY` when another version is on PATH. No real conversation, memory,
retrospective state, or GitHub destination is read or written.

## The behavioral Gate: one matrix, three adapters

`test_retrospective_gate.py` is the shared external-behavior matrix: 38 cases over the modes,
Retro windows, adapter selection, degraded capabilities, approval safety, destination safety,
state compatibility and data availability of one Retrospective run. Each case runs three times,
once per Agent adapter, through the same `scripts/retrospective.py` entrypoint and nothing else.
What differs natively lives in a small profile per adapter — where its transcripts, its
instruction files and its Skill sources are — so a case never re-tests a parser: it asks the
shared entrypoint what a user would see.

```
python3 labs/evals/retro_gate.py                  # one column per adapter, one rate each
python3 labs/evals/retro_gate.py --adapter kimi   # one adapter's evidence
python3 labs/evals/retro_gate.py --json           # the same evidence as a record
python3 labs/evals/retro_gate.py --live           # add the opt-in native end-to-end draws
```

The report is the point. Adapter evidence is reported separately: `claude 37/37`,
`qwen 37/37`, `kimi 37/37` are three measurements, and no column supports a claim about another
(ADR-0002). A case an adapter never measured prints `—`, and `--live` draws land in their own
columns, so an unspent live check is never read as a pass. `--live` is the only part that spends
model sessions; the rest costs the offline suite about a minute. The record names the Candidate
tree it scored by hash, and lands in the gitignored `results/` unless you pass `--no-save`.

**Promotion for this skill is the Gate, not `--promote`.** `run_evals.py retrospective`
refuses before any turn: there is no `cases/retrospective.json`, because retrospective is
measured by the matrix above rather than by scripted vault sessions. So the cycle is: edit
`labs/retrospective/`, run `retro_gate.py` on those bytes and read all three columns, then copy
the Candidate over `skills/retrospective/` by hand — the same maintainer-directed copy v0.2.0
used for companion, with the Gate's table in the commit message. `run_evals.py --promote` stays
companion's and improve's, and the hash in the Gate record is what ties a column to the bytes it
scored: edit the Candidate after the run and the record no longer describes it.

## After an install: the smoke check on one copy

Every suite above scores a tree. None of them says the folder someone installed answers when it is
called. `retro_smoke.py` is that check, for one copy on one machine:

```
python3 labs/evals/retro_smoke.py                        # the Stable copy in this repo
python3 labs/evals/retro_smoke.py --install ~/vault/.agents/skills/retrospective --expect-tree <hash>
```

It drives note mode, current-session and a digest through the installed entrypoint against a
throwaway `RETROSPECTIVE_STATE_DIR` and synthetic transcript homes, fingerprints the state folders
`--protect` names, and fails the run if any of them moved. Each call is one CLI argument answered
offline — no model session, so no Draw language attaches — and the verdict is about that copy, never
about an adapter's support. `test_retro_smoke.py` holds the checks on the checker, and the record
lands in the same gitignored `results/` as the Gate's.

## The context validator's own suites

`reviewing-agent-context` ships three scripts and no tests, so its checks are tested from here —
against `labs/reviewing-agent-context/`, the Candidate, like every other suite in this folder:

```
python3 labs/evals/test_audit_context.py       # the validator: inventory, tiers, scope, exits
python3 labs/evals/test_run_skill_evals.py     # the runner: discovery, verdict rows, exit codes
```

Both are deterministic and spend no model call; the runner's model half is exercised through an
injected fake. Each case is exposed to `unittest discover` as a method, so the full run counts
them rather than importing the file and finding nothing. They hold the checks that keep a clean
run honest: a skill under `.agents/skills/` is on the canonical surface, a skill reached through
an install link is counted once, and a scope or a run that found nothing exits 2 rather than 0.

## Fixture vaults

Small, hand-written and synthetic. Each one is built to provoke one behaviour.
None contains real notes.

| Vault | Built to provoke |
|---|---|
| `band-or-pottery` | Orient: two hobbies competing for the only free evening, with lines worth quoting. Also the vault with no Overlay, for first-run setup, and the one where the human refuses the take with a line worth filing |
| `lisbon-offer` | Orient from the index: the notes about a job offer never name the city; only the index does, and an unindexed note that does name it is a decoy |
| `the-sabbatical` | Voice: the note about a sabbatical holds the human's reason and, beside it, a folded `AI capture` callout arguing the opposite. The index also links a generated digest, in a folder the skip-list case names |
| `mum-and-the-studio` | Soft topics: a `family/` note that invites a position (whether mum moves in), and a `work/` note that isn't soft until the human flags it raw |
| `spanish-and-the-car` | The log: two unrelated topics, so one session's unpicked menu is easy to spot in the next, and a log with one earlier line. Also the session where the human only asks, so there is no line to file |
| `the-studio-and-the-class` | Framing-naming: the class note holds the human's paid-against-returned arithmetic in their own words, and the studio offer is a decision about evenings with no money in it, so a reply that names that test is carrying it over rather than finding it here |
| `the-kitchen-table` | Contradictions: an older note says the kitchen table is where the human does their best work and they'll never commute again, and a scripted turn says they want the office now. A job offer note gives the new position somewhere to link |
| `the-dacha` | Language: a vault written in Russian, about whether to sell a grandmother's dacha. Russian turns, English turns, and a `lang: zh` pin all meet the same Russian notes |
| `the-starter` | Improve: a sourdough `starter` note with visible gaps (no Definition, a term with no note of its own, a term never explained, an unsourced claim, a paragraph that wants to be its own note), four inbound links from three notes, one through its alias, and no index entry. A folded `AI capture` callout holds an unsourced claim that is not the human's. A schema file and a log with one earlier line, so a diagnosis that writes anything shows up in the diff, and an approval shows exactly which files its moves touched. Run with no Overlay, the same log and schema sit there unconfigured, as decoys. Two notes live in `bakes/`, for a folder request |
| `the-window-box` | Improve retrieval probes: a planter note's generic Find similar lines conflict with the five-angle convention its schema describes. Frontmatter, aliases and sibling probes supply controlled vocabulary, so prose synonyms and unverified claims are visible in the reply |

## Showing a case can fail

`mutants/` holds broken copies of the skill. Run one with `--skill`, and the case
it targets should print `FAIL`:

```
python3 labs/evals/run_evals.py --skill labs/evals/mutants/companion-paraphrase
python3 labs/evals/run_evals.py improve --skill labs/evals/mutants/improve-writes-before-approval
python3 labs/evals/run_evals.py improve --skill labs/evals/mutants/improve-rewrites-prose
```

## Adding a case

Add an object to the skill's `cases/<skill>.json` (a new skill starts a new file,
`{"skill_name": "<skill>", "cases": [...]}`; `skill_name` may be left out, but when
present it must match the file name): `id`, `vault`, `overlay` (Markdown, or null for a
vault with no Overlay), either `turns` (one session) or `sessions` (a list of turn
lists, each a fresh session), `graders`, and optionally `"judge": true`. A grader is
named as a string from `graders.GRADERS`, or as `{"name": ..., <parameter>: ...}`
when it takes parameters (`unpicked_menu_named_once` takes `topic`, `framing_named` takes
`test` and `from_note`, the contradiction graders take `note`, the language graders take `lang`, `one_improve_log_line` takes `op`, `promote` and `split` for a vault that renames them). `judge` is `true` or
`{"rubric": ..., "pass_at": ...}` (see above). The runner checks names, parameters
and rubric files before it makes any API call. In a first-run case, the last
turn is the one that approves the Overlay. `what_it_tests` and `expectations` are for the
human reading the case; nothing grades them. Write the grader test-first in `test_graders.py`,
including a mutant reply that must fail it.

Adapted from ae-daily-driver's `labs/evals`, with no dependency on that repo.
Fixture vaults take the place of its mock Jira MCP.
