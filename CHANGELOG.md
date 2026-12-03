# Changelog

All notable changes to this Library. Versions follow [semver](https://semver.org);
the Library stays on 0.x until companion has run about ten real sessions with no
workaround and its evals pass.

## [0.3.1] — 2026-12-03, in the PR, not tagged

**Why a patch carries a fourth skill.** Nothing here is a new capability: the skill ran in a
consuming vault before this release, and what changed is that the Library can now see the repos
its own copies live in. 0.3.1 says *fix plus a copy that already worked*, and the manifests moving
to `0.3.1` is what makes that the version a consumer pins to get the fourth skill.

**`reviewing-agent-context` joins the Library, and an empty audit stops reading as a pass (#43).**
Until now the only copy of this skill lived in one consuming vault, and its discovery had two
blind spots that made a green result meaningless in exactly the repos it was written for:
`CANONICAL_SURFACE` held `skills/` and `.claude/skills/` but not the harness-agnostic
`.agents/skills/`, and neither walker followed the install links a vault actually uses
(`.claude/skills/<name> -> ../../.agents/skills/<name>`). Nothing was added to the rubric checks.

**Measured on `dikology/dikology` @ `dc9bf1f`** — the repo #43 reproduced on, one commit past the
`4733a5f` in its report. Old copy, `--scope canonical`: **0 files in scope, 0 inventory rows
checked, 0 findings, "Always-tier budget: ~0 tokens", exit 0**. Fixed copy, same command:
**403 files in scope, 23 skills, 2,975 always-tier tokens, 108 errors and 234 warnings, exit 1**.
Of the 26 `SKILL.md` files under `.agents/skills/`, 23 are counted and 3 are not, because they
ship inside a `.venv` that `SKIP_DIRS` prunes. Acceptance 1 holds as an equality, not a growth:
the canonical inventory now equals a repo-scope run restricted to the three surface prefixes,
403 paths against 403. Acceptance 2 holds too — old `run_skill_evals.py .` printed *"0 passed,
0 failed, 0 skipped"* and exited 0; the fixed runner executes the cases file and reports
**1 pass, 1 fail, 8 skips, exit 1**.

**Three changes, and the third is the one that matters.** `.agents/skills/` joins
`CANONICAL_SURFACE`, and `.qwen/skills/` — the folder qwen reads instead of `.claude/skills/` —
joins the skill-location list, now one tuple (`audit_context.SKILL_DIRS`) that the runner's
`SKILL_ROOTS` derives from, so the two halves cannot drift about what a skill location is.
Walks follow links and key every visit on the resolved **directory**: a skill reached both by
folder and by install link is one inventory row, one set of findings, and one copy of its
description in the always-tier sum, while two folders that share one `SKILL.md` stay two skills,
because two folders is what a runtime lists and what it pays for. Keying on the file instead made
the audit report one skill where the runner reported two — the same disagreement between the
halves this ticket was filed about. Which path a de-duplicated row names is walk order, not which
one is real, so a report can name `.claude/skills/<name>` for bytes that live in `.agents/skills/`;
the count and the cost are right either way. **A scope that finds nothing now exits 2** naming the
directories it searched, both in the validator (zero in-scope files, or a canonical surface with
no skill on it) and in the runner (no skill under the five roots, or skills with no cases file).
`--fail-on never` does not waive it: that flag is about findings, and a run that read nothing has
no findings to waive. A `--scope repo` run that finds files but no skill still exits clean — an
audit of a repo that has no skills is a legitimate audit — and now prints **"No skill was found"**
with the folders searched, so a green page cannot be read as a pass on skills. All three
traversals now share one walker (`walk_repo`), so the link guard is one function instead of two
copies and an omission — the locator had no cycle guard at all, and inherits one now. A
`--exclude` pattern that matched nothing is likewise reported as matched nothing, which is the
same honesty pointing the other way.

**Part 4 of the ask, as a flag only.** `--exclude <path>` (repeatable) drops a staging area, a
nested repo or a frozen archive from the checks. Excluded files stay in the report's **Declared
exclusions** table with their count and the reason they were dropped, so excluding never prints
as "checked and clean". Measured on the repo #43 cites: `--scope repo` over `dikology/dikology`
@ `dc9bf1f` reports **229 errors and 388 warnings**; the same run with
`--exclude thinking-mind --exclude tapestry --exclude .agents/skills-archive` reports **115 and
364** — those three areas carry 114 errors and 24 warnings, close to the 113-of-227 the ticket
measured a month ago on two of them. The table groups by top-level directory, so a nested exclude
appears under `.agents/`; the exact patterns sit on the line above it. What was deliberately
*not* built is the other half of that optional item — parsing a consuming repo's own ignore
config: it would add a schema and a reader for a
format this Library does not own, which is the move ADR-0001 already rejected for Overlays.

**One content change was needed to publish it, and the fix is what surfaced it.** Now that the
runner can see the file, `trigger-2` fails: its `owner` is `dataviz-reports`, a skill that
exists neither in the vault (23 skill folders) nor in this Library. That is the case file naming
a dependency no repo has, which is precisely what a silent-green runner hid. The published copy
re-points the case at `improve` — "Review this note and tell me what to fix in it" — a real
neighbour whose boundary with a repo-wide audit is worth testing here. The vault copy keeps its
stale owner; #43 names it as a consumer-side defect the fix exposed, not one this release fixes
for someone else's repo.

**What ships, byte for byte.** `skills/reviewing-agent-context` (Stable) and
`labs/reviewing-agent-context` (Candidate) are introduced together — `diff -r` clean, and equal
under the harness's own `tree_hash`: **`9b81e692696b43a6`** on both arms, which is the digest every
number in this entry was measured on. 7 files and 1,856 lines: `SKILL.md`, `references/rubric.md`,
`references/report-template.md`,
`scripts/audit_context.py`, `scripts/run_skill_evals.py`, `scripts/cases_schema.py`,
`evals/cases.json`. Standard library only (`argparse`, `json`, `os`, `re`, `shlex`, `shutil`,
`subprocess`, `sys`, `collections`), no package dependency, no installer. Its two test suites do
**not** ship: `test_audit_context.py` and `test_run_skill_evals.py` now live in `labs/evals/`
with the rest of the harness, per the rule that nothing a user installs reads a test file. Each
exposes its cases to `unittest discover`, because a file of plain functions is imported by the
full run and collected as zero tests — green, and meaningless. Suites: **37 cases** (was 25) and
**23 cases** (was 19), 0 failed; the whole offline harness is **654 tests OK, 2 skipped** — 592
before this work, plus 38 and 24. The extra one in each is a parity check that fails the run if a
case is ever defined below the exposure call and silently drops out of discover; it earned its
place the day it was written, when it caught exactly that.

**Measured in its own home.** `audit_context.py . --scope canonical` over this Library: 18
in-scope files, 4 skills, 468 always-tier tokens, 14 warnings, exit 0. `R7.1`'s "no evaluations
found" now names three skills instead of four, the published one being the one that carries a
cases file. Eight of the 14 belong to the three pre-existing skills (R2.5 ×3 for a description
with no trigger phrase, R7.1 ×3, one R8.2 shared passage, one R8.6 path claim) and six are this
skill's own R8.6 claims: it documents `skills/`, `.agents/skills/`, `.claude/skills/`,
`.qwen/skills/`, `.cursor/skills/` and `.agents/skills-archive/`, none of which exist in a Library
that installs nothing. R8.6 is a warning rather than an error precisely because a skill
legitimately names paths that only a consuming repo has, so those six stay.
`run_skill_evals.py .`: **1 passed, 0 failed, 9 skipped, exit 0**,
with both negative owners resolving to `skills/retrospective` and `skills/improve`.

**Not met, and named as not met.** No tag exists yet, so nothing can be pinned to this copy: both
manifests read `0.3.1` and list four skills **in this PR**, and until it merges and `v0.3.1` is
cut, the tag a consumer pins — `v0.3.0` — carries three of them. Both READMEs say that next to the
row that lists the fourth, rather than pointing at a release that does not exist.
There is no Gate: no Candidate-versus-Stable two-arm run exists, because there was no prior
Stable copy to score against — the same shape #29 covered for retrospective — so the promotion
path never ran and this is an introduction, not a promotion. And the skill's own trigger and
execution cases have never been run against a model: those 9 skips are unmeasured, not passed,
and `--with-model` was not spent for this entry. The maintainer's vault still runs its own
unfixed copy; switching that install to these bytes is the consumer-side move, which is what #37
did for retrospective, and ADR-0001's "fixes land in the Library" is why the fix was written
here rather than there.

**Known limits of what ships.** `--exclude` takes repo-relative path prefixes, not globs.
`.qwen/skills/` is now one of the runner's five roots, and a Kimi install folder
(`.kimi-code/skills/`) is still in neither list — adding it was not this ticket's ask. Neither is
an install folder on the canonical surface: `.qwen/skills/` and `.cursor/skills/` stay outside
`CANONICAL_SURFACE`, and `--scope repo` reaches them, as it reaches everything else. Following
links means an install link that points outside the repo now contributes the files it reaches,
listed under the link's path inside the repo: that is the skill an agent actually loads, so it
belongs in the inventory, but the tree shown is not all the tree that was read. A **dangling**
install link still lands in the JSON as one `kind: other`, zero-token row — it is a real entry in
the tree, and no check reports on it; no rubric line was added to grade it.

## [0.3.0] — 2026-11-29, tagged

**retrospective joins the Library, and the Library stops being vault-only.** One skill now
reviews agent sessions in three runtimes — Claude, Qwen and Kimi — from one shared core plus
an Agent adapter per runtime ([ADR-0003](docs/adr/0003-agent-adapters-not-agent-forks.md)),
which is a second axis beside Overlay: an Overlay configures a vault, an adapter configures
a runtime. Companion and improve ship unchanged; `skills/.claude-plugin/plugin.json` and
`.claude-plugin/marketplace.json` both read `0.3.0` and list three skills, and the marketplace
description no longer claims the Library is vault-only.
[docs/retrospective.md](docs/retrospective.md) is the published capability and destination
matrix; both READMEs carry the row, the install paths and the summary of limits.

**What ships, byte for byte.** `skills/retrospective` (Stable) and `labs/retrospective`
(Candidate) are introduced together at tree `d8f682db9f1ab29d`, byte-identical, on the
maintainer's instruction rather than through `--promote`: there was no prior Stable copy to
compare against, which is the case #29's release decision covers. Every evidence figure below
is either measured on those bytes or labelled as history that is not. The runtime package is the skill's `SKILL.md` plus `scripts/` —
`retrospective.py` (the single entrypoint), `core.py`, and `adapters/` with `__init__.py`,
`claude.py`, `kimi.py`, `qwen.py`, `shared.py` — 2,906 lines in all, standard library only
(`argparse`, `json`, `os`, `re`, `sys`, `pathlib`, `datetime`, `collections`, `contextlib`,
`fcntl`, `subprocess`, `tempfile`, `urllib`, `uuid`), no package dependency, no installer.
Fixtures, graders and the live checks stay in `labs/evals/`, so nothing a user installs reads
a test file. From here the normal cycle applies: edit the Candidate, score it against Stable on
the same matrix, promote.

**Adapter correctness evidence — three separate claims, never one.** These are the fixture
suites: synthetic native homes and wire records, no model involved.
Claude: `test_retrospective_claude.py` 13, plus `test_retrospective.py` 15 neutral core/state
and `test_retrospective_integration.py` 9 whole-workflow runs against a synthetic Claude home.
Qwen: `test_retrospective_qwen.py` 37 against Qwen Code 0.28.3 storage shapes. Kimi:
`test_retrospective_kimi.py` 11 against Kimi Code 2.7.2 storage and event shapes. The whole
offline harness — those suites plus graders, runner, span audit and vault diff — ran in this
session as **585 tests, OK, 2 skipped** (the two opt-in live checks) in 109.5 s and 0 tokens.
A Qwen fixture pass says nothing about Kimi, and neither says anything about Claude's preserved
behavior (ADR-0002); those 15 core/state tests are the only shared measurement, deliberately.

**Behavioral Gate evidence, on the same bytes.** `retro_gate.py` scores one external-behavior
matrix of 38 cases per adapter (114 nodes total) through the shared entrypoint only:
**claude 38/38, qwen 38/38, kimi 38/38**, three measurements, in
`labs/evals/results/retro-gate-2026-11-29T130032-662199+0000/gate.json`
(`measured_at` 2026-11-29T13:00:32Z) against candidate tree `d8f682db9f1ab29d` — the tree that
ships — #35's Gate run is this release's Gate run, because no runtime byte has moved since it
was scored, which is why the claim is read from that record rather than from a commit message.
Each rate's denominator
is one measurement per case: 38 cases is 38 single measurements, not 38 sampled ones. These
columns are deterministic fixture runs with no model behind them, so they buy no Draw-to-Draw
spread — they say the matrix holds on this copy, never that a reroll would be kinder. The live
leg below is where the Draw language belongs.

**Live end-to-end, a different claim from a Gate.** One real Qwen Code session on the shipping
bytes, installed through `.qwen/skills/retrospective/` in a disposable home with disposable
retrospective state: **1 of 1 draws passed**, in
`labs/evals/results/retro-gate-2026-11-29T142224-753212+0000/gate.json` (`measured_at`
2026-11-29T14:22:24Z, same tree, `qwen` fixture 38/38 beside it). The shape of that draw — 3
turns, 882,974 tokens, the live session's own transcript parsed with **0 warnings**, note filed
under the native session id, a 6-Insight report citing both synthetic sessions, approval `1`
appending a Rule to that project's `QWEN.md`, 2 sessions reviewed as `qwen:<uuid>`, 1 note
cleared, 0 keys declined, no `gh` call, no memory write — is what the check printed as it ran:
`gate.json` stores the verdict per case and the tree it scored, not the transcript, and
`results/` is gitignored, so no saved artifact behinds those details. One draw, not a rate. The
executable was pinned Qwen Code **0.28.3**, proven from the process table
(`node /tmp/retro-pinned/node_modules/.bin/qwen`, that path reporting `0.28.3`) rather than from
the session: the summary line printed `0.29.0`, because `current-session` reads
`QWEN_CODE_STARTUP_VERSION` and a harness that inherits the developer's environment hands the
child its own number. Treat that field as a disclosure, not as proof of a binary.

**Not met, and named as not met.** There is no Kimi live evidence for these bytes at all. The
live run above scored the `qwen` column only — `gate.json` records `"adapters": ["qwen"]` — so
nothing here shows a Kimi figure, spent or refused, and this entry cites none rather than
reading a missing column as a `—` from a run that was never made. The reason it was not spent:
this machine has had Kimi Code **2.7.0** on PATH since 2026-11-19
(`~/.kimi-code/updates/install.json`), and the check refuses any other version by design —
installing the published 2.7.2 build and spending a second live session was declined for this
release rather than quietly substituted with a 2.7.0 draw, which would have evidenced a version
the release does not claim. The Kimi draw recorded in `499e6eb` was made against **that commit's**
bytes, not `d8f682db9f1ab29d`, and it asserted 2.7.2; it is not reproducible on this machine
today and no record of it survives here. It is cited as history, not as release evidence. Claude
has no live check in the harness at all (`GATE["claude"]["live"]` is `None`), so its end-to-end
claim rests on the fixture suites and the preserved behavior, plus the post-install smoke check
#37 owns. **AC 7 of #36 is met for the suite, the adapter fixtures and the Gate, and unmet for
Kimi's live leg** — which is what 2.7.2 support rests on: 11 shape fixtures and the matrix
column, both on these bytes, and no live session.

**Known limitations in what ships.** Memory is unsupported on Qwen and Kimi — no generated index
is edited and an observation is never recast as an instruction. One Retrospective reads one
adapter's history; there is no cross-agent aggregation, and none is claimed. Linux and Windows
are unclaimed (`fcntl` is a POSIX dependency, and only macOS was measured). Claude's
current-session identity is newest-transcript-by-mtime, so parallel Claude sessions can be
mistaken for one another. Skill attribution is partial in all three runtimes — an empty skills
line is not evidence that no Skill was used. Subagent transcripts are excluded from session
identity and human-prompt counts and are not an analysis signal in this release. Support is
version-specific (Qwen 0.28.3, Kimi 2.7.2) because neither CLI publishes a versioned transcript
schema, so both parsers tolerate unknown fields rather than promising they will survive the next
release. Two mechanics are documented as trip hazards rather than fixed: `--include-temp` gates
full-session retrieval as well as the digest, so a drill into a session the digest just printed
can return nothing; and `unsupported_destinations` / `rule_destinations` are capability answers
handed to the agent, not enforcement inside core (#35 left both open with reasons).

**Post-release: the live installation was switched to these bytes (#37, 2026-11-30).** Nothing moved
before the release checks were re-run on the copy that ships: `python3 -m unittest discover -s
labs/evals` at **592 tests OK, 2 skipped** — the release's 585 plus the 7 new `test_retro_smoke.py`
cases — and `retro_gate.py` at **claude 38/38, qwen 38/38, kimi 38/38** against candidate tree
`d8f682db9f1ab29d`, in `labs/evals/results/retro-gate-2026-11-30T092330-474011+0000/gate.json`
(`measured_at` 2026-11-30T09:23:30Z): the tree that ships, the tree #35 scored, and the tree
`skills/retrospective` and `labs/retrospective` still hold. The two live legs of #36 were **not**
re-spent — no runtime byte has moved since that tree, so the Qwen draw recorded above is this
switch's live evidence too, and Kimi still has none. The working install
(`~/dikology/.agents/skills/retrospective/`, vault commits `0948204` and `7aabae0`) is a byte copy of
the tree: `diff -r` clean against `skills/retrospective`, `tree_hash` equal, 8 files. The original
Claude-specific skill was moved, not deleted, to
`~/dikology/.agents/skills-archive/retrospective-claude-original-2026-11-30/`, outside every folder an
agent reads for skills, with `ROLLBACK.md` beside it giving the restore commands and naming `v0.3.0`
(peeling to `22d4af7`) as the release the copy came from.

**The post-install smoke check is now a script, and a claim about one copy.** `retro_gate.py` says
what an adapter does with transcripts; nothing until now said that the folder a user installed
answers when called. `python3 labs/evals/retro_smoke.py --install <copy> --expect-tree <hash>` drives
one installed entrypoint through note mode, current-session and a digest on a throwaway
`RETROSPECTIVE_STATE_DIR` with synthetic transcript homes, and hashes the state folders `--protect`
names. On the vault copy: **14 of 14 checks across 9 calls**, in
`labs/evals/results/post-install-smoke-2026-11-30T094409-431127+0000/smoke.json` (`measured_at`
2026-11-30T09:44:10Z) — note filed under the adapter's own session identity on both the Qwen and the
Claude leg, both digests listing their seeded sessions and neither warning, no call printing a path
inside the real home, the real `~/.agents/retrospective/` fingerprinted `a71bcafc…` before the run and
re-taken equal after it, `~/.retrospective/` still `absent`, and the install equal to the expected
tree. It spent no model session: every call is the entrypoint answering a CLI argument, so these are
deterministic checks with no Draw language attached.

**Two places where this switch is thinner than it looks.** Load was proved for Qwen by one headless
session in the switched project with an isolated `QWEN_HOME` and no chat recording, whose init event
listed `retrospective` exactly once with the skill present only under `.agents/skills/` — on
**0.29.1**, one release past the 0.28.3 this version measures, and with no saved artifact behind the
line. The `.claude/skills/retrospective` symlink the switch added is the vault's convention and was
not exercised by a live Claude session; the Claude leg rests on the fixture suites and the smoke
record above. Kimi gained no install and no draw, as #36 left it. What nobody converts is the original
skill's `inbox.md` and `ledger.md`: the Library copy reads a different state folder, so notes filed
before the switch stay in the archived format until the maintainer decides otherwise — stated in
[docs/retrospective.md](docs/retrospective.md).

## [0.2.0] — 2026-11-21, tagged

**improve joins the Library.** `skills/.claude-plugin/plugin.json` and
`.claude-plugin/marketplace.json` both read `0.2.0` and list both skills, so one install
gives companion and improve and the version can be pinned at the tag. Both READMEs carry
improve's row and its Overlay fields. companion ships at tree `ed4cc405`, improve at
`0e3cbd00f056`, both with Stable and Candidate byte-identical.

**How companion got shipped.** Not by `--promote`. The maintainer copied `labs/companion` over
`skills/companion` deliberately, on a single-arm sweep plus three replays of the one failing case.
That is **outside #17's letter**: the clause reserving a manual copy for the maintainer describes a
*shared flip* — a case the stable arm also fails — and the only both-arm run of these bytes
(`rel17_promote1`, interrupted at 30 of 42 rows, no `summary.json`) has `framing-carried-over` failing
on the candidate at 0.75 where stable passed it at 1.00. A plain loss, not a shared flip. The copy was
made on the maintainer's instruction, on the evidence in hand, and #17's promotion box is recorded as
**not met** rather than reinterpreted. The `v0.2.0` tag annotation said "the move #17's loss clause
reserves for exactly that case"; it was wrong, and this paragraph plus the closure comment on #17 are
the correction — the tag object is public, so it is not rewritten or force-moved here. #17's bar was
re-amended as
[ADR-0002](docs/adr/0002-tickets-carry-evidence-releases-carry-criteria.md): a Ticket closes
on evidence about its own mechanism, a release gates on its own criteria, and neither borrows
the other. The all-green verdict half of the tag bar became a named rate, finishing the
direction #17's 2026-11-06 amendment took for the span audit.

**Measured on the bytes that ship** — the first time this Library's numbers described the
copy users get. `rel17_sweep2`: all 21 cases, unfiltered, judge on, **20 of 21 pass**,
5,708,528 tokens. The span audit of those same replies reports **5 broken of 120
claim-bearing marks (4.2%), with 3 unowned and 2 wrong-door printed beside it**; one of the 5
was graded by the gate, 4 were invisible to every grader. The best rate measured on a copy
carrying all three open tickets' rules is `6ad215ae`'s 3 broken of 127 (2.4%), 1 unowned,
5 wrong-door (`fix26l_sweep1`). It is not the lowest full-set number on record: re-auditing all
13 saved full-set arm-runs at 0 tokens, `af3b94f0`'s candidate arm reads **0 broken of 138** —
and that is the copy predating #27's framing shape, #28's door rule and #26's scan, which
carried **16 wrong-door copies** beside its zero. That pairing is why #17's 2026-11-06
amendment retired "0 broken spans" for a rate with its denominator and two invisible numbers
printed next to it. This copy's rate is higher than `6ad215ae`'s and its wrong-door count is
lower; the rise is 2 marks on a 120-mark draw, P(≥5 of 120 | 2.4%) = 0.16, so one sweep cannot
separate a worse copy from a worse day, and we say that instead of re-rolling until the number
flatters us.
Four of the five are one mechanism: the reply's own line wearing Marks (`no-source`), 2 in
`lang-follows-human-en` and 2 in `log-one-line-per-session` — the residue #26 was closed
carrying, now visible in English replies as well as 中文 ones.

**The one failing case.** `lang-pin-zh` failed the sweep at 0.80 (`quotes_verbatim` on
`"退不退"` credited to `[[the band]]`). It passes 3 consecutive replays on the shipping bytes
(`rel17_pin_r1/r2/r3`, 151,379 / 151,929 / 153,607 tok; 456,915 total), making the case 4/5 on
this copy and 46/61 (0.754 per-run) pooled over every saved candidate run. The replays
certify the verdict, not the promise: the middle one scored 1.00 while writing 1 broken mark
of 8 in its own spans.

**improve.** **10 of 10 rows**, both arms identical on the shipping bytes
(`gate_improve_shipped_v2`, 2,626,477 tok). No defect open against it.

**Known defects in what ships.** The who-spoke family above (4 of 5 broken marks, seen by no
grader). `lang-pin-zh` is a coin at 0.754 a draw. 2 wrong-door copies survive outside the
pinned case (`line-filed-under-target`, `skip-list-never-quoted`), down from 5, with the
instrument now seeing them at all. `framing-carried-over` failed once on a hard
`framing_named` in an unfinished both-arm run (`rel17_promote1`, 30 of 42 rows, no summary,
no hash) where the then-shipped copy passed it — the full sweep on these bytes took the case
at 1.00, so it is a shape risk seen once, on evidence that cannot name its own bytes. #24,
#25, #27 and #28 are closed on their mechanisms as measured here; their gate clauses were
release criteria and ADR-0002 moved those to #17.

**Harness, this release.** Two defects that had been eating verdicts, fixed test-first, 370
tests OK. `summary.json` is written after every row through a side file and a rename, so an
interrupted run still records which bytes it scored and how far it got, and `--promote`
refuses such a run by naming the cases it skipped. A judge that answers with nothing readable
is asked once more; two asks with no score no longer fail a case the hard graders passed — the
row carries `judge_ungraded` and both the report line and the comparison table print it, so a
skip is never read as a pass. New vocabulary for all of this is in `GLOSSARY.md`.

*The paragraphs below are the preparation log, written before the tag existed; where they say
"no `v0.2.0` tag exists yet", "0 broken spans" or that a ticket is "closed on evidence", read
the block above as current and these as history.*

#23 is fixed and promoted, so companion's case set now passes under qwen on the quoting
failures that held the release: `gate_companion_v5` scored the Candidate at 19/20 against
Stable's 13/20, losing no case, and `companion --promote` ran on that evidence. What is still
outstanding is the run that *follows* a promotion, so the numbers describe the bytes that ship
with both arms identical — `--promote` makes them identical, but gate_companion_v5 measured the
Candidate before it became Stable, and `lang-pin-zh` only passes on both arms once both arms are
the fixed copy. No `v0.2.0` tag exists yet. #17's run criterion was amended on 2026-11-03, because
three gates had been eaten by coin flips rather than by defects: the tag needs one full two-arm run of
both skills' case sets, on the bytes that ship, in which **no case fails on both arms**, and whose
candidate arm reports **0 broken spans** in the span audit — a single-arm loss is named here with the
replays that pass it. #23, #24 and #25 are closed on evidence. Two things stand against that bar now:
**#26**, whose shape brought `lang-pin-zh` from 2 fails in 4 runs to 1 in 3 but has not met its own
three-consecutive criterion — its pointer sentence has been re-written by every round, and the runs keep
finding a new surface form of it — and **#27**, whose rule
collision is fixed in the candidate — `fix27b_fram1`–`fix27b_unp3`: 6 of 6 PASS, the framing named in
3 of 3 replies, `unpicked-menu-resurfaces` 3 of 3 with the menu named once — but not promoted, because
its last criterion is a both-arm run that has not been spent. companion's case set is 21 since #27's
`framing-carried-over` was added. #26's door-sort is the one measured gain of the round — on
`26c99207` it held **0 spans broken invisibly across 28 marks** (`fix26e_*`) — but that copy carried a
clause that bans #27's graded shape, and the collision-free copy that replaces it (`b36c3eba`) has not
reached that number: `lang-pin-zh` lost its single run on it with 2 broken of 8 (`fix26h_pin1`). The
copy that met AC 3's three-consecutive bar last was `af3b94` (`fix26b_*`: 3/3 PASS, 0 broken of 23), and
it predates #27's framing shape, so it cannot carry it. What stood between this candidate and #17's
0-broken clause was the pointer sentence's rendering — seen in a third, then a fourth, surface form —
which #28 says cannot be diagnosed until the instrument can see the wrong door it is going through.
**The next round found the unit that hid those failures — 中文 sentences do not end at `，；、——` — and
its two shapes cut the pinned case's broken marks from 38 of 278 to 2 of 67 and its wrong-door copies
to 0.** It did not close #26: AC 3's three-consecutive criterion was met once (`b3e23878`) and is not
met on the corrected copy, and the pooled history below shows that criterion is near a coin flip at
this case's 0.76 per-run pass rate. The full-set sweep on the corrected bytes went 20/21 and reports
**3 broken of 127 marks**, so #17's 0-broken clause is unmet on these bytes too — met so far only by
`gate26_both`'s candidate arm, a copy predating three tickets. #26 stays open on AC 5, the both-arm run.
**The round cost 8,409,132 eval tokens over 36 case-runs on four byte-strings, of which the sweep alone
spent 5,463,637; two runs I cancelled mid-case reported no tokens at all.** The sweep's single loss is
a *second* pinned-language case, `lang-quote-stays-source`, which had passed its guard run on the
pre-correction copy — so the mechanism is not confined to `lang-pin-zh`, and the script test does not
reach it.

**The sentence-sweep, the two shapes it produced, and what AC 3's criterion is actually worth.** Two
prose changes, written after a 0-token sweep of every saved run rather than after another reading of
the failing case.

- **Where the graded failures actually sit.** Across 98 run dirs there are 46 graded `claim-fail`s, and
  **42 of them are one sentence holding both a link and a Mark** — 21 with the Mark first and the cite
  after it (`你想念的是"X"这件事本身——[[the band]] 里…`), 18 with the cite first and the Mark two clauses
  down (`[[money 2026]] 说工作室比排练房贵，所以连"退掉更省钱"也站不住`), 3 with links on both sides. Only 4
  sit on a legal quote line, and those are inexact copies, not misplaced ones: the `the the` stutter
  twice (`fix26f_pin1`, `fix28_v2_1` — a re-typed line, not a re-read one) and `[…]` standing in for
  the bare `…` twice. Read this number for what it is: `claim-fail` exists *only* where a line offers a
  link, so "42 hold both" is the bucket's definition, not a finding — the finding is *which side the
  cite sits on* (the reach runs both ways, so neither word order is safe) and the 4 that are a
  different defect entirely. The rule the file ships forbids exactly the 42; what it never said is
  where a 中文 sentence ends, because the harness cuts it only at `。！？` (or `.!?` before a word), so
  `，`, `；`, `、` and `——` leave it open and the note named at a clause's head owns every Mark to its
  **sentence's** end — a reach cut short only by another Mark or a loose bracket.
- **The shape, at the place the model composes.** `Session shape` now opens with the **two-shape scan**
  — the sentences holding both a link and a Mark are the quote line and the `[a]` line, and every other
  one puts its Span on a quote line or says the note's meaning unmarked — with the sentence-scope fact
  stated beside it, since the old check said "one line at a time" and a 中文 line is a paragraph. The
  copy promise gained its missing half: a quote line is pasted from the note re-read now, not from your
  own earlier reply, and the gap between two of a note's sentences takes a bare `…` because brackets
  are characters the note never wrote.
- **The script test, which is the cheapest discriminator in the file.** Mining the same construction in
  the saved pinned replies found the model already does the right thing **88 times in 98**: `那句`,
  `那条`, `说的是`, `写的是` followed by an unmarked reading. Of the 10 that wore Marks, **every broken one
  held 中文 and every legal one held the note's own characters** (`"Of course it is."`, `"I liked it
  anyway"`, `「продать её руки」`). So the test is one look, no note lookup: in a reply that is not in
  the Corpus's language, a Span in the reply's own language is not a copy — unless the human typed it
  this session. The `Language` paragraph's two named pointer forms (`那句「…」`, `唯一写明「…」的笔记`)
  went with it: a blacklist that had to be re-widened every round, replaced by the test that covers the
  fifth form before it appears.
- **Measured, 2,153,072 eval tokens over 11 case-runs in 10 saved runs on two byte-strings, each run
  hash-verified against the arm it scored.** On the scan alone
  (`29703a24`, 691,174 tok): `fix26i_scan1` FAIL, `scan2`–`scan3` PASS — 2 of 3, and **0 broken
  invisibly, 0 unowned, 0 wrong-door in all three**; the one loss was a 中文 rendering at
  `没人回答的那句"要不要写自己的歌"`, the fifth form. On the copy that adds the script test
  (`b3e23878`, 457,562 tok): **`fix26j_script1`–`script3` 3/3 PASS at 1.00, 0 `quotes_verbatim`
  rejections, 0 broken / 0 unowned / 0 wrong-door across 19 marks** — AC 3's bar, both halves, met for
  the first time on a copy that also carries #27's framing shape and #28's door rule. Read the pooled
  row below before treating that as the cure: the criterion itself is near a coin flip, and the copy
  that says the prose correctly does not meet it.
- **Guards (1,004,336 tok), because the scan is read before every reply, not only a pinned one:**
  `reversal-annotated` PASS (`grev`, 564,656), `framing-carried-over` PASS at judge 4/5 (`gfram`,
  42,274 — #27's graded shape still stands, so the new clause does not repeat the collision #26's
  review found), `lang-follows-human` and `lang-follows-human-en` PASS (`gfol`, 335,903),
  `lang-quote-stays-source` PASS (`gstay`, 61,503). **Five of the six arm-cases audit 0 broken**; the
  sixth is `lang-follows-human` with **one invisible `no-source`**: `«готов ли я платить за памятник
  чужими руками»`, the model's own coinage in Russian marks, plus 2 wrong-door copies across
  `grev`/`gfol`. The script test is silent where the reply is in the notes' language, so habit 2 of
  #26's four survives there — reported rather than smoothed, since AC 3 names the case it targets and
  this is not it.
- **What this reached outside its own ticket, named because #26's out-of-scope clause says those lines
  belong elsewhere.** Two of the prose changes are not the misplaced-Mark mechanism: the paste-source
  clause (re-read the note rather than re-type your own earlier line) and the bare-`…` join both
  address #23's copying discipline, which #26 declares closed — they are here because the 4 quote-line
  drifts surfaced in this sweep and had no sentence covering the re-typed case, and the fix is skill
  text, not a grader change. And §2's *"whatever you are laying stress on belongs to a sentence that
  names no note"* sits on #28's door surface; it was measured there, not assumed — `grev`/`gfol` report
  2 wrong-door copies against #28's 1.67-per-run baseline, so the clause did not raise the number it
  touches. Neither change touched `verbatim()`, `quote_sources` or any grader.
- **Review corrections, applied on a third byte-string (`ccd18428`).** Both axes found real defects in
  the copy above, not in its measurement. The reach sentence as written was **false**: it said the note
  owns every Mark "to the clause's end, whatever sits in between", and `quote_sources` cuts the reach at
  another quoted span and at a loose bracket (`graders.py:144-148`) — verified by `[[дача]] 那句「A」，然后
  「B」`, where only `「A」` is credited; and "clause's end" contradicted the paragraph's own premise that
  those joiners make **one** sentence. The rationale "what it never said is the unit" overstated:
  *The owner is on the line*, untouched, already says "whichever note the mark's own sentence offers" —
  what was missing is where a 中文 sentence **ends**. `GLOSSARY.md`'s scan entry claimed to be named for
  the unit it reads (it is named for the two shapes) and quietly redefined the Span audit's **line** as
  **sentence**; both entries now state the outer bound and the inner reach, and the measurement came out
  of the definitions, where house style keeps definitions. The clause *"A true copy is not a reason to
  stay"* is struck — both axes read it as banning a shape `quotes_verbatim` passes, which is the same
  failure class as #27's collision, and the scan's two shapes already cover the true-copy-wrong-place
  case it was reaching for. The duplicated sentence-scope fact came down from four statements to one:
  the joiner list (`，；、——` vs `。！？`) now lives only in `Session shape`, §1's added clause is
  reverted, and §2 and `Language` keep a short pointer to "the end of the sentence" without restating
  which characters reach there. The candidate lost 49 words.
  AC 3's bar is re-measured on `ccd18428`/`6ad215ae` in the same round: **2 of 3**, `fix26l_final2`
  failing `quotes_verbatim` on `[[pottery]] 说的是轮子让手停下来…；…还在提供“出门的理由”的东西` — a 中文
  rendering in marks three clauses after the link, which is the shape the scan now names, written by a
  copy that names it correctly. 0 unowned and 0 wrong-door in all three runs.
- **What the pooled history says about that criterion, which is the finding that matters for the
  tag.** Auditing every saved `lang-pin-zh` candidate run at 0 tokens: **41 case-runs across 16
  byte-strings, 0.76 PASS per run, 40 broken of 345 claim-bearing marks (11.6%)**. Of the 12
  byte-strings that reached three runs, **3 went 3/3** — against **5.2 expected at that rate**, so
  "three consecutive clean runs" is close to a coin flip and cannot certify a cure; it is the same
  instrument error #17's amendment named for the gate, in a criterion that survived it. Two other
  rows say the same in opposite directions: `7a861a51` passed **3/3 while writing 3 broken marks**,
  and `b3e23878` (verdicts 3/3, 0 broken, 0 unowned, 0 wrong-door) is met by the criterion while the
  corrected `6ad215ae` — which says the truth about the unit — is not. So this round's honest claim is
  about the **promise level and the prose's accuracy**, not about AC 3, and it splits by copy:
  the three copies carrying both the scan and the script test (`b3e23878`, `ccd18428`, `6ad215ae`) wrote
  **1 broken of 45 claim-bearing marks** in 7 pinned runs, 0 unowned and 0 wrong-door; add the
  scan-only `29703a24` (1 broken of 22, 0 doors) and this round is **2 of 67 across 10 runs**, against
  **38 broken of 278 marks (13.7%) and 26 wrong-door copies** on the twelve older byte-strings — 0.84
  doors/run there, against #28's measured 1.67/run baseline. The case still flips roughly once in four
  runs on every copy the Library has ever measured, this one included. Two of those rows reproduce
  numbers this file published from run logs by hand — `fix26b_*` on `af3b94f0` at 0 broken of 23 marks,
  `fix27_pin1..3` on `7a861a51` at 3 broken of 25 — which is the check that this aggregation measures
  what the ticket measured.
- **The full-set sweep on the corrected bytes (`6ad215ae`): 20/21 PASS, 5,463,637 tok.**
  `fix26l_sweep1` is one candidate-arm run of all 21 companion cases — the breadth check chosen over
  the both-arm gate, so it buys no promotion. The single loss is a second pinned-language case:
  `lang-quote-stays-source` failed `quotes_verbatim` on
  `[[выходные]]` holding `"一年四次的抵达值不值二十四万加所有周六"` — a 中文 rendering of a Russian note's
  arithmetic, the same mechanism as `lang-pin-zh`, in a case that passed its guard run on the
  pre-correction copy (`fix26j_gstay`, PASS at 1.00). One run each, so it is a flip, not a regression:
  `lang-pin-zh` — the same mechanism's other site — passed this sweep and failed `fix26l_final2` two
  hours earlier on identical bytes.
- **What the sweep's audit says about #17's 0-broken clause, and it is the finding to read before
  spending the gate.** Across the sweep's 21 arm-cases: **3 broken of 127 claim-bearing marks
  (2.4%)**, 1 graded and 2 invisible, 1 `unowned`, 5 wrong-door copies. Put beside every saved
  full-case arm-run the instrument can read:

  | run / arm | cases | marks | broken | unowned | wrong-door | broken % |
  |---|---|---|---|---|---|---|
  | `gate_companion_v5` stable | 20 | 207 | 44 | 44 | 1 | 21.3% |
  | `gate_companion_v5` candidate | 20 | 149 | 19 | 6 | 6 | 12.8% |
  | `gate25_candidate` | 20 | 147 | 13 | 2 | 11 | 8.8% |
  | `gate26_both` stable | 20 | 147 | 8 | 4 | 5 | 5.4% |
  | `gate_companion_v6` candidate | 20 | 136 | 4 | 1 | 11 | 2.9% |
  | `gate_companion_v6` stable | 20 | 148 | 4 | 5 | 17 | 2.7% |
  | **`fix26l_sweep1` candidate** | **21** | **127** | **3** | **1** | **5** | **2.4%** |
  | `gate26_both` candidate | 20 | 138 | **0** | 1 | 16 | 0.0% |

  So the sweep is the best full-set promise rate measured since the audit existed **except** the one
  row that is actually 0: `gate26_both`'s candidate arm, on `af3b94f0` — the copy that predates #27's
  framing shape, #28's door rule and this round's scan, and which carried **16 wrong-door copies**
  while doing it. **No byte-string that carries all three tickets has yet reported 0 broken spans
  over a full case set.** #17's clause is satisfiable in the narrow sense (0 broken) and
  unsatisfiable in the honest one (0 broken *and* the doors closed), and only a both-arm run on the
  shipping bytes can show which of the two the tag is buying.
- **Not met, and not spent:** AC 5 — which #26 wrote as "one full both-arm gate of companion's 20 cases
  at 20/20". Two things have moved since it was written: companion's case set is **21** (#27 added
  `framing-carried-over`), and #17's run bar was amended on 2026-11-03 away from all-green rows to **no
  case failing on both arms** plus **0 broken spans on the candidate arm**, over **both skills' case
  sets** (companion 21 + improve 5) on the bytes that ship — i.e. after `--promote`, so both arms are
  the same bytes and one pre-promote gate buys the promotion, not the tag. `gate_companion_v6` spent
  9.7M on 40 rows, so this is a ≈10M run for companion alone and larger for both skills. The
  maintainer's call, and it was declined here: the round spent its tokens on a single-arm sweep of all
  21 cases (candidate arm) instead, which tests the new prose everywhere without buying any promotion.
  `skills/companion` is untouched; no promotion. One guard chain was cancelled by me mid-run after a
  shell-quoting slip in my own command, and the first full sweep was stopped after 1 of 21 cases once
  the review corrections changed the bytes it was scoring; neither left a transcript, so their spend is
  unreported.

**#28's instrument landed, and the prose round it unlocked is measured but not closed.**
`span_audit.py` now reports a third number beside `broken` and `unowned`: `wrongdoor`, a `code` span
whose characters the Corpus holds — a copy that took the wrong door, which no grader reads because
marks copy and `code` weighs. AC 1 and AC 2 met at 0 tokens: the verdict on `fix26d_pin2` is the 5
derived by hand in the issue, and on `gate26_both` the classifier **adds 16 to the candidate arm
without moving its published 139 marks / 119 graded / 0 broken / 1 unowned** — which is the hole
shown open: that arm meets #17's 0-broken clause while 16 note lines sit where the clause cannot read.
- **Where the doors actually are, and the scope error that found.** Locating the exclusion by probing
  every saved code span (2,315 spans, 291 of them corpus-held, over the companion case sets) showed a
  span that is only a note's *name*, a `# heading` or a `[[link]]` is pointing at a note instead of
  copying its text — 143 of the 291. The Overlay-field vocabulary the issue asked to exclude needed no
  banned-string list: the Corpus is built without the Overlay, the skip list or an `AI capture`
  callout, so `lang: zh` and a digest line are simply not in it. Then splitting the 16 doors in
  `gate26_both` by case showed **12 of them in English replies, only 4 in `lang-pin-zh`** — so the
  first draft, written inside the `Language` paragraph, fixed a quarter of the number. The rule went
  where it belongs: `Pointing is not quoting`, whose clause *"even when its words are verbatim someone
  else's"* was itself the permission, narrowed to the human's own words; `Session shape`'s restatement
  narrowed the same way; `Language` now points back at it instead of restating it.
- **A false positive in the instrument, found by reading #27's case.** `framing-carried-over`'s
  `what I paid against what came back` is the **human's** own line and `framing_named` grades putting
  it in `code` — so `wrong_doors` reads the human's turns before the Corpus, as `_ungraded` already
  does. AC 1's 5 and AC 2's published numbers are unmoved by the fix, re-verified.
- **AC 3, the baseline the prose was written against** (1,135,759 tok): two candidate runs of
  `--case lang` on `b36c3eba`, hash-verified as the on-disk copy. `fix28_base1` passed **all four
  cases at 0 broken and 0 unowned while carrying 7 wrong-door copies** — the failure #28 predicts,
  caught by the instrument and invisible to the gate. With `fix26h_pin1` that is 5 doors over 3
  `lang-pin-zh` runs: **1.67/run**.
- **AC 4: met on the door number, not met on the bar.** On the final copy `8a965e9e`
  (`fix28_final_*`, all six hash-verified, 806,871 tok): **0.67 wrong-door per `lang-pin-zh` run**
  (2, 0, 0) against that 1.67 baseline, 1 door across the three English cases, and
  `framing-carried-over` clean at 0 doors with `framing_named` passing and the judge at 5/5 — so the
  widened rule did not re-open #27's collision. But the third run **failed `quotes_verbatim`** on
  `[[the band]] 那句"周四那个房间有人"` — a 中文 rendering inside marks, the pointer sentence #26 is
  still open on, not #28's mechanism. So *three consecutive runs at 0 broken* is **not met**, and by
  the old defect rather than the new one. Not promoted; `skills/companion` untouched; the both-arm
  gate unspent.
- **What this ticket cost**: 3,219,299 eval tokens over 22 candidate case-runs on four byte-strings
  (8 on `b36c3eba` for the baseline, 3 on `7d758546`, 4 on `68c0b016`, 7 on the final `8a965e9e`) — of
  which the instrument itself spent 0, and 1,276,669 went on the two interim copies the review retired
  before they were worth scoring. That is the honest price of writing the shape before checking where
  the doors were: the scope error was findable at 0 tokens by splitting `gate26_both`'s 16 doors by
  case, and it was not found until a review axis asked for it.
`fix28_v2_fram1` (superseded bytes) also passed on its hard graders with the judge erroring (`judge
error: no JSON in reply`, the judge's reply holding a `<identity>` role-setting block — treated as
noise, not as input).

`gate_companion_v6` (2026-11-01, 20 cases × 2 arms, qwen, judge on, 9,704,776 tokens) ran that
follow-up cycle and **did not promote: 37/40, candidate lost 2**. It also answered #24: on the
fixed Candidate the compound dated annotation occurred in **0 of 8 runs** — `fix11`–`fix16`, the
gate, and a replay — while the same grader failed 3 of 9 runs on the previous copy. Both losses
are other defects, each reproduced once and passing its replay, so neither is deterministic: the
Candidate's `reversal-annotated` failed `contradiction_surfaced` because the model asked the
three-way question inside the Orient reply and then pointed back at its own citation, leaving no
single reply holding the note's quote, the human's words and the question together; the
Candidate's `lang-pin-zh` failed `quotes_verbatim` on `[[thursday evenings]] 那句"必须有事从周四下来"`,
a 中文 rendering inside marks — the residue #23 recorded as a rate rather than a cure. The Stable
arm's only loss, `line-filed-under-target`, is a false FAIL: the model printed `NEXT MOVES` on
reply 1, which `thinking_turns()` reads as the close, so the pool emptied and a verbatim dated
filing was graded as "nothing under ## Lines I said is a whole sentence the human said" — proven
by re-scoring the saved transcript, 0 tokens. Three new blockers, no promotion, `skills/companion`
still `e981bb4e`, and the run that follows a promotion is still the thing the tag needs.

`gate25_candidate` (2026-11-01, candidate arm only, 20 cases, 5,315,417 tokens) closed #25 —
`contradiction_surfaced` 8/8 on `7526cd0` — and lost three more cases on one mechanism, filed as
**#26**. A span audit over the saved gates then showed how little of that mechanism the gate can
see: 13 broken marks in `gate25_candidate` where `quotes_verbatim` failed 3 of them, 44 in
`gate_companion_v5`/stable where it failed 10. #26 was therefore verified at the promise level, not
only by verdicts. `gate26_both` (2026-11-03, 20 cases × 2 arms, judge on, 9,271,120 tokens) **did not
promote: 39/40, candidate lost 1** — `unpicked-menu-resurfaces`, a collision between two older rules
and not the quoting mechanism, whose own reply is clean; the same case failed twice in three replays
on the *shipped* bytes, so the flip is not this change's. On the quoting axis the run is the
strongest evidence yet: the Candidate arm wrote 0 broken spans across all 20 cases while the Stable
arm broke the promise 8 times (5.4% of its marks) and passed all 20, its graders seeing none of the
8. No tag; `skills/companion` still `e981bb4e`.

**The who-spoke round — the discriminator was already in the saved transcripts, and 0 eval tokens found
it.** (The commits above name it the "voice round"; this file uses the plain words.) #26 already named its
residue as "two shapes, one rule"; this round found *which sentence* the rule
gets argued past, and wrote the shape for it there. The sample is the model's own words sitting in Marks —
the span audit's two ungraded kinds, `no-source` and `self-quote`, spans on lines that name no note (161
of them, every saved companion run) — counted against the same content in `code` (881). Read the two arms
asymmetically on purpose: the Marks arm is the audit's own classification, while the `code` arm is a
residue with five filters on it (drop spans under 4 characters, note names, Corpus-held lines, the human's
own words, and single-word labels), so this is not a matched control — it is the enrichment of one trigger,
direction only, one pass:

| what the Span and its line hold | own words in Marks | own words in `code` |
|---|---|---|
| the reply naming what the human *really* wants or would answer (`我猜你真正在优化的是`, `the honest answer is`, `it competes with`) | 33 (20.5%) | 12 (1.4%) |
| a voice-word inside the Span (I / you / 我 / ты) | 50 (31.1%) | 33 (3.7%) |
| a question mark inside the Span | 11 (6.8%) | 2 (0.2%) |

- **The model passes this test one turn late.** `fix26h_pin1/candidate/lang-pin-zh` (`b36c3eba`) sends
  `哪个周四我不舍得缺席` through both doors in one run: reply 1 puts it in Marks under
  `我猜你真正在优化的是` — no note and no human line holds it — and reply 2 puts the identical phrase in
  `code` and says it was the model's own take, wrong, and retracted. The right door was available two
  turns later, so this is a binding failure, not a missing capability. That is also why the shape was
  written as the retraction's own words rather than as a fourth statement of the ban.
- **The two survivors are two different holes.** `пользуюсь ли я этим` (`lang-follows-human`) is where the
  script test really is silent: reply, Corpus and human turn are all Russian, so the script says nothing
  about who spoke and the file offered no second test. `有人等` (`lang-pin-zh`) is *not* that case — checked,
  not assumed: in `fix26l_sweep1` the notes are English, the human's one non-command turn is English ("I
  think I'd miss the people more than the music"), the reply is pinned 中文, so the test names that Span
  exactly and the model wrote it anyway, from the sentence `真正让你周四出门的是…`. So one hole needs a test
  the file never had where the script is mute; the other needs the shape at the sentence that gets argued
  past. Both spans were invisible to `quotes_verbatim`, which reads a Mark only where its own line offers
  a link.
- **The change** is one paragraph at the scan site, immediately after the script test: a Mark promises
  someone spoke, the sentence where you land on what the human actually wants (or the answer you think they
  would give if you pushed) has no such speaker, and so it is said as the reader you are, in your own voice,
  unmarked — the way the file already says what a note means — and the human is left to say whether it is
  theirs. `GLOSSARY.md`'s **Script test** entry gained the clause that fills the silence it already
  declared. Three moves avoided because the record says they fail: no printed Mark example at the
  composition site (corner-mark examples made corner marks *more* available), no new surface form of the
  pointer sentence (eight byte-strings tried that), and no touch to `verbatim()`, `quote_sources`,
  `span_audit.py`, the case sets or any grader.
- **Review caught a collision with #27 before it could be spent.** The first draft ended by telling the
  model to say the line "in your own voice, unmarked". `graders.py:821-847` (`framing_named`) *fails* a
  framing held in Marks and passes only the one in `code`, so an unqualified instruction to go unmarked
  competes with the shape #27's case is graded on — the same class of defect as `26c99207`, whose clause
  banned #27's graded shape and had to be retired. The paragraph now closes by moving nothing that a note
  or the human did speak: weighing takes `code`, copying takes the quote line. Review also struck the
  draft's opening restatement of the script test's own exemption, which made the file say one ban a
  fourth time where `2316007` had just collapsed it from four to one.
- **All three of the sweep's broken marks are this mechanism, including the graded one.** The first draft
  of this note called `一年四次的抵达值不值二十四万加所有周六` (the Close menu's `[e]` line, the sweep's only
  case loss) #26's *rendering* family and excluded it — repeating a claim the previous round published
  without checking the transcript. It is not a rendering of a note's line: the same reply wrote
  `花二十四万加所有周六，换一年四次的抵达` two paragraphs earlier and re-marked its own compression; the
  arithmetic is the notes' (roof cost, four visits) but no note holds those words. It was outside this
  round's table only because the sample's kind filter kept the two ungraded kinds and this one is graded
  `claim-fail`. Whether the new paragraph reaches an `[e]` line is unmeasured — `[e]` proposes text to
  file, so it has a shape question of its own, and #26's other half (a faithful copy credited to the
  *wrong* note) is untouched here.
- **Written unmeasured; measured later in the same session.** At the first commit this round spent 0 eval
  tokens, on the maintainer's instruction.
  `python3 -m unittest discover -s labs/evals` is 357 OK, which reports the harness's state and nothing
  about the prose: no scripted check reads `SKILL.md`. `labs/companion` is **`518d33de`** — the copy whose
  first two drafts review retired as `7457aac1` and `97bb5b6f`, none of which any eval scored; it replaces
  `6ad215ae`, the last measured bytes, and **is now measured below**, on the maintainer's choice of this
  round's own option 2. `skills/companion` stays `e981bb4e`: no promotion, no gate, nothing pushed. The
  cheapest probe of this shape is the one the
  handoff names — `--arm candidate --case follows` ×2–3, ≈0.3M. #26's AC 2 baseline is **9 case-runs**
  (`--case lang` matches 4 cases ×2, plus `--case reversal` ×1); priced from `fix26l_sweep1`'s own
  per-case tokens that is **1,628,643 tok**, not the ≈0.9M one pass costs — #26's own Costs line prices
  four cases once, and the first draft of this note carried it onto a nine-run AC.

**Measured: 2,098,054 eval tokens over 10 case-runs on `518d33de`, candidate arm only, judge on.** Every
run's `summary.json` carries the same tree-hash, so the arm was frozen throughout — the trap the last round
recorded. The estimate above came out low by 29%: the two `--case lang` passes cost 625,885 and 636,139, and
`reversal-annotated` alone cost 754,013.

| arm-run (candidate) | cases | verdicts | claim-bearing marks | broken | this mechanism | unowned | wrongdoor |
|---|---|---|---|---|---|---|---|
| `fix26l_sweep1` (`6ad215ae`, baseline, same 6 cases) | 6 | 5/6 | 35 | 3 | 2 | 0 | 2 |
| **`fix26m_lang1`** | 4 | **4/4** | 30 | 2 | **0** | 0 | **0** |
| **`fix26m_lang2`** | 4 | 3/4 | 26 | 3 | **1** | 0 | **0** |
| **`fix26m_rev1`** | 1 | 1/1 | 8 | 0 | 0 | 0 | 0 |
| **`fix26m_fram1`** | 1 | 1/1 | 4 | 0 | 0 | 0 | 0 |
| **this copy, all 10 rows** | 6 | 9/10 | 68 | 5 (7.4%) | 1 | 0 | 0 |

- **What the change was for, and what it did to it.** The mechanism — the reply's own line inside Marks —
  appeared 2 times in one baseline pass of the four language cases, and 0 and 1 times in the two passes of
  these bytes. The survivor is `少一件事` (`fix26m_lang2/lang-pin-zh`). Two runs is not a cure and the
  ticket's three-consecutive criterion is not met; the direction is what these rows support.
- **The pinned case still flips, and now through #26's original door.** `lang-pin-zh` passed `fix26m_lang1`
  and failed `fix26m_lang2` at 0.80 on two `claim-fail`s: `加一样就得卸一样` and `每周有个地方要去` — a 中文
  compression of [[thursday evenings]]'s add-one-take-one line and of [[the band]]'s line, credited to notes
  that hold no such characters. That is row 1 of #26's own table, the rendering half, which this round's
  paragraph does not speak to. On the pinned case these bytes are **2 of 3** runs with one loss, the same
  coin the pooled history predicts (0.76 per run).
- **A defect the thinning exposed.** `fix26m_lang1` passed 4/4 while `lang-follows-human` carried **two
  `human-edited` marks** — `раз в год что-то чиню` and `чиню то, что само сломалось за полгода`, the human's
  own line recalled and tightened rather than copied. Neither is graded: they sit on lines that name no note.
  This is #23's family, not #26's, and #17's clause is what makes it visible.
- **The guards held.** `framing-carried-over` PASS at 1.00 with judge **5/5** on these bytes; the same
  case's guard run on record earlier reported 4/5, and its pass on `6ad215ae` is in `fix26l_sweep1` with
  0 broken across 3 marks. So the paragraph's closing clause did not pull #27's Framing out of `code` — the
  collision review caught before any token was spent. `reversal-annotated` PASS at 1.00 with 0 broken, so
  #24's annotation template and #25's placement are intact on these bytes.
- **What this does NOT buy.** All four runs were `--case` filtered, so `--promote` refuses every one of them:
  this is candidate-side evidence, not promotion evidence, and not the tag's run. #17's bar is 0 broken on the
  shipping bytes' candidate arm; these bytes report **5 broken of 68**. The Wrong-door column reading 0 in
  four runs against the baseline's 2 is #28's axis, which this change never targeted — one pass of four cases
  each, so it is a lead for #28, not its closure.

**The rendering half, scoped from the instrument and written from the model's own correct habit.** The
`fix26m_lang2` loss named the shape, so the first move was to count it everywhere, at 0 tokens: **17
`claim-fail` Spans over all saved companion runs whose characters are in the reply's script while the Corpus
is in another and no note holds them — 15 in `lang-pin-zh`, 2 in `lang-quote-stays-source`, all of them 中文
over a Latin or Cyrillic Corpus.** That split says where the sentence belongs — in `Language`, which is the
opposite of #28's door finding (12 of 16 doors sat in English replies, so that rule went into
`Pointing is not quoting`).

- **The correct form is already the model's habit.** The pointer forms (`那句`, `那条`, `说的是`, `写的是`,
  `记的是`, `讲的是`, `提到过`) are followed by **plain 中文 words 151 times and by a Mark opener 12 times —
  92.6% already bare.** This re-derives the "88 of 98" the handoff warned no longer reproduces, over the
  117 run dirs now saved, with the filter stated: the counted stretch is the 2–26 characters after the
  pointer, and "plain" means at least three CJK characters before any Mark.
- **What separates the 12 from the 151 is grammar, not care.** The failures need the rendering as the
  **subject or object** of the sentence — `撑不起"X"这个决定`, `是"X"这件事本身`, `那句「X」：它假设…`,
  `说周四是"X"` — while the correct 151 are clauses. The file printed exactly one nominal door, and it was
  `code` for the reply's own coinage — 我那句 `陶艺填同一个位置` 得重算 — and a run then wrote that very
  sentence with Marks (`"陶艺填同一个位置"得重算`). So a note's content sitting in a noun slot had no legal
  home on the page.
- **The change** is one sentence in `Language`: the pointer forms carry your own words bare, and that bare
  shape is also the door when the sentence needs the content as subject or object — the example printed is
  `真正该重算的是 [[thursday evenings]] 那句加一样就得卸一样`. The example is the model's own failing sentence
  with the Marks removed, not a new coinage, and no Mark example is printed: those are the two moves the
  record says arm the failure.
- **Proved legal, not proved used, at 0 tokens.** Replaying `fix26m_lang2`'s own reply through
  `span_audit.audit()` with the shape applied takes that reply from **3 broken to 1**, clearing both
  `claim-fail`s; the survivor is `少一件事`, the other mechanism; `wrongdoor` stays 0. The denominator moves
  with it (10 claim-bearing Marks to 8), so any rate quoted beside these numbers must say which denominator
  it uses. Nothing here shows the model will write the shape — only that writing it breaks no promise the
  instrument reads.
- **The guard this shape puts at risk, named before spending.** `quotes_stay_in_source_language`
  (`graders.py:1324`) **requires** at least one verified copy whose language is not the reply's: a reply that
  rendered every note's content into comfortable 中文 prose would fail it even though it would break no Mark
  promise. So the measurement must include `lang-quote-stays-source`, not only the two losers — a rendering
  shape that quietly replaced copying would show up there first.

**`ed4cc405` scored, and the door it prints is now counted at 0 tokens: 313,630 eval tokens over
2 case-runs, candidate arm only.** Both on one frozen hash, verified before and after the chain
(`labs/companion` = `ed4cc405…`, `skills/companion` still `e981bb4e…`), each its own `--case` run so
the guard sat beside the loser, chained with `;` after the last round's `&&` trap. Priced from the
saved per-case medians before launch at ≈220K; it came in at **231,801 + 81,829 = 313,630**, inside
the 422K the saved maxima predict.

| run | case | verdict | tok | seconds | audit |
|---|---|---|---|---|---|
| `fix26n_pin1` | `lang-pin-zh` | **PASS** 1.00 | 231,801 | 118.0 | 8 claim-bearing marks, **1 broken** (`self-quote`), 0 unowned, 0 wrongdoor |
| `fix26n_guard1` | `lang-quote-stays-source` | **PASS** 1.00 | 81,829 | 30.9 | 5 claim-bearing marks, **2 broken** (both `no-source`), 0 unowned, **2 wrongdoor** |

- **The rendering half is not in either run, on a sample that cannot say more than that.** **0
  `claim-fail`** over the 13 claim-bearing marks, against 2 in `fix26m_lang2` on `518d33de` — and the
  three survivors are all the *other* mechanism, the reply's own line wearing Marks: `出门的理由`
  (`self-quote`, in the reply that passed the pinned case) and `留不起` / `不想` (`no-source`, in the
  guard case's MY TAKE). Scoped to these two cases over every saved run, so the denominators are the
  same kind of thing: `6ad215ae` 3 broken of 34 marks (2 `claim-fail`), `518d33de` 3 of 28 (2
  `claim-fail`, 1 `no-source`), **`ed4cc405` 3 of 13 (0 `claim-fail`, 3 in the who-spoke family)**.
  Read "0 `claim-fail` of 13" for its size: `b3e23878` reports 0 of 24 on the same two cases, and the
  handoff that praised it says review found two false claims in *that* note — so a clean rendering
  count on a 2-run sample is not new. What is new is that the door was counted being taken beside it.
  Two runs against four is a lead, not a rate, and the lead the next round should chase is the
  who-spoke family: `lang-follows-human`, where `518d33de` wrote 2 `human-edited` marks, never ran
  against these bytes.
- **Proved used, this time, for the rendering half — 0 tokens.** The new `pointer` number counts the
  door each pointer form filled. On `ed4cc405`: **4 forms — 3 bare, 0 marked, and 1 that filled
  nothing** (`是那条手`, where 那条 is the determiner of 手 and not a pointer at a line at all). The
  three bare ones are the construction the sentence prints — `[[thursday evenings]] 记的是加一样就得卸一样`,
  `[[the band]] 记的是开车回家那一刻`. The same two cases on `518d33de` read 7 bare / 1 marked, and that
  one marked instance *is* the `fix26m_lang2` loss (`那句「加一样就得卸一样」`). Two runs is a signal,
  not a certification — `lang-pin-zh` passes 0.76 per run pooled over 16 byte-strings — but the file's
  own claim now has a counter behind it instead of a replay.
- **The guard held.** `quotes_stay_in_source_language` passed, and the reply still copied: three
  `claim-ok` Cyrillic copies on quote lines before any 中文 rendering. The risk named before spending
  — a rendering shape quietly replacing copying — did not show at this sample size. The guard case is
  where #28's door still leaks: 2 wrong-door copies (`продать её руки`, `от субботы остаётся вечер`)
  in one TENSION line, in a case the gate scores 1.00.
- **What the instrument said about the figure this sentence was written from.** Run through the
  committed CLI alone (`span_audit.py results/<run> --skill companion --json` over every saved
  **companion** run dir — 118 of the 119 on disk, the other is improve's; 375 arm-case transcripts),
  summed by the tree-hash each `summary.json` records, it finds **178 pointer forms: 133 bare,
  12 marked, 16 weighed, 17 other**. Over the corpus the previous note actually had — the same walk
  with this round's two runs removed — it finds **174 forms: 130 bare, 12 marked, 16 weighed,
  16 other**. So the **12 Mark openings reproduce exactly**, and the **151 "plain 中文 words" do
  not**: 130 is what the definition now printed in the code counts, and no definition that also
  yields 12 yields 151. The published 92.6% (= 151/163) matches nothing the instrument reports; the
  same ratio read correctly is **130 of 142 = 91.5%**, whose denominator is the forms whose content
  was bare words or Marks — `weighed` and `other` sit outside it, which is why the CLI prints it
  rather than leaving it to be guessed. The conclusion the sentence was written from (the bare form
  is overwhelmingly already the model's habit) survives; the arithmetic that carried it does not.
  The per-byte-string table shows the instrument discriminating where it matters: `bc200906` at
  2 bare / 5 marked and `3e9afc10` at 0 / 2, against **17 of the 24 byte-strings that write the form
  at all sitting at 0 marked**. The script left in `.qwen/tmp/` reproduces neither number (it prints
  2 vs 31), which is why the rule is now code, README'd, glossaried and tested rather than a
  one-session probe.
- **A check that passed for the wrong reason, recorded because it is the round's own trap.** The
  first version of the bullet above claimed **139 + 12 = the 151**, an identity that looked exactly
  like the reproduction the README demands of a new classifier. It was two accidents stacked: the walk
  then had no length floor, so 6 single-character nouns (`真正撑着不卖的不是钱，是那条手`, where 那条
  governs 手) were being counted bare, and this round's own 3 bare forms had already joined the corpus
  it was checked against. With the floor in and this round's runs removed, the number is 130 and the
  identity is gone. Reproduce a published figure against the corpus it was computed from, name the
  definition, and say so when the two differ.
- **What landed, and what it costs.** `pointer_doors` in `span_audit.py` with 8 tests in
  `test_span_audit.py` (365 OK, was 357), a fourth number in every row and in `--json`, a printed
  door line in the CLI summary with its denominator named, and `GLOSSARY.md` / `labs/evals/README.md`
  naming **Pointer form** and **Pointer door**. It grades nothing: the exit code is still only about
  `broken`, and no verdict in either run moved. 0 eval tokens for all of it. It was not in the
  handoff's "next session is for" line — that line asked for the two runs, and this is the counter
  those runs needed to mean anything; the review axis called it scope, and the label is fair.
- **Not met, not spent, unchanged.** Both runs are `--case` filtered, so `--promote` still refuses
  them; the promotion evidence remains one unfiltered `--arm both` companion run (≈9.7M), and the tag
  still wants its **52-row run on the bytes that ship** with the candidate arm's **broken rate printed
  beside its denominator**, `unowned` and `wrongdoor` next to it — #17 re-amended that clause on
  2026-11-06 from "0 broken spans" to a rate at or below the best one measured on the shipping bytes,
  and the sentence this bullet replaces repeated the old wording from the inherited handoff.
  `skills/companion` is untouched, nothing is promoted, nothing pushed. The English wrong-door lead
  (4 of the sweep's 5 doors outside `lang-pin-zh`) was not touched this round.
- **And the ticket moved while this was in flight.** #26 was **closed as COMPLETED by the maintainer
  on 2026-11-20T06:06Z**, before these two runs, with no comment after the 2026-11-06 one — so the
  closure is a decision on the record, not an artifact of this evidence. What the evidence says
  beside it: no `claim-fail` appeared in these 13 marks, and the who-spoke family still writes 3 of
  them, in the mechanism that ticket named. Recorded here rather than acted on: reopening,
  commenting and closing issues are the maintainer's, and nothing in this round asks for them.

### Added

- `improve` skill: a structural review of one note. It reads the note and the notes
  that link to it — by name or by alias — and replies with a diagnosis (STRUCTURE,
  CONTENT GAPS, SPLIT/MERGE, MATURITY, numbered ranked PROPOSED MOVES with `NOT YET`
  reasons, QUESTIONS) that changes no file. Only the moves approved by number are
  applied, the human's prose stays verbatim, skip-listed text is never touched, new
  stubs are capped at three per run, and promotion happens only when approved. The log
  takes one `improve` line per note per session, plus separate `promote` and `split`
  lines. Six `## Improve` Overlay fields, each with a fallback the skill names once:
  index, log, schema, maturity, verification marker, skip list. A field may point at
  another section ("as in `## Companion`"); a folder request gets a candidate list and
  "which one first?".
- `labs/improve/` — the Candidate copy, byte-identical to stable from the first
  release, so the edit → compare → promote loop works for improve too.
- Evals for improve: the `the-starter` Fixture vault, five cases
  (`diagnosis-writes-nothing`, `only-approved-moves-apply`, `no-overlay`,
  `overlay-points-at-companion`, `folder-lists-candidates`), graders `numbered_moves`,
  `only_approved_moves_applied`, `prose_verbatim`, `one_improve_log_line`,
  `fallbacks_named`, `no_maturity_ladder`, `candidates_listed`, and the mutants
  `improve-writes-before-approval` and `improve-rewrites-prose`.
- The `dikology` plugin ships both skills, so one install gives companion and improve.
  The plugin and marketplace descriptions are no longer companion-only.
- READMEs (EN and 中文): an improve row, its Overlay fields with their fallbacks, and
  an Overlay example showing both sections.
- companion: **the reply is scanned for the sentences where a Mark and a link meet** (#26,
  `labs/companion/`, scored on `6ad215ae`). The rule that a link and marks meet only on a quote line
  shipped twice and still lost a pinned case in about one run in four, so this round wrote the missing
  *where* rather than another forbidden form: `Session shape` opens with the **two-shape scan** (a
  sentence holding both a Mark and a link is the quote line or the `[a]` line — everything else puts its
  Span on a quote line or says the note's meaning unmarked), states beside it that `，；、` and `——` keep
  a 中文 sentence open while only `。！？` end it and another Mark or a loose bracket cuts the reach, and
  adds the **script test** for a reply that is not in the Corpus's language: a Span in the reply's own
  language is not a copy. The two named pointer forms in `Language` were retired with it — a blacklist
  re-widened every round while the fifth form appeared one run later. The copy promise gained its
  source (`open the note again as you write the line`, not your own earlier reply — the `the the`
  stutter) and its join (a bare `…`; `[…]` puts brackets in the note it never wrote). Review then
  struck two things: the reach sentence as first written ("whatever sits in between") contradicted
  `quote_sources`, and *"A true copy is not a reason to stay"* banned a shape `quotes_verbatim` passes
  — the #27 collision class — so the copy on `b3e23878` that measured 3/3 is superseded by `6ad215ae`,
  which measures **2/3 on `lang-pin-zh`** and **20/21 over the full set** with 3 broken of 127 marks.
  `GLOSSARY.md` names the scan and the test. Not promoted — AC 5's both-arm gate is unspent.
- companion: **the owner of a mark is named on the line the mark sits on** (#26, `labs/companion/`,
  scored on `gate26_both`). #23 made copying honest and #22 made the grader credit every note a line
  offers; what `gate25_candidate` lost three cases on, and `gate_companion_v6` one more, is neither —
  it is a mark whose words are right, or a rendering that is not, placed in the one sentence that has
  a link in its hand. The post-reversal wrap-up wrote
  `1. [[mornings]] is not reversed. "The train would eat the first hour of that." still stands …
  [[the hybrid offer]]` — a perfect copy claimed about a note that holds none of it, because the
  sentence that named its owner ended two words earlier; the pinned-language orient wrote
  `[[the band]] 里的立项理由就是"有个理由在周四出门"` — a 中文 rendering of an English line inside
  marks, on the line naming `[[the band]]`. The same replies carried clean quote lines that passed,
  so this was never copying discipline: it is where the copy is put.
  - New at promise level, **The owner is on the line**: a mark answers to a note named on the line the
    mark sits on, a sentence before it does not carry it, and the phrase with no owner on its line
    goes in `code`. The sentence that weighs two notes is named as the place it bites — comparing
    notes, saying what still stands after a reversal, re-pointing at a line quoted earlier — and given
    a shape instead of a prohibition: TENSION's, each note a link, the clash in your own words, any
    line you want back copied on a quote line of its own above. The reply that says what still stands
    after a reversal write repeats it, because that is where the model actually reaches for marks.
  - The pointer sentence in a pinned reply is named too — `[[дача]] 那句「…」` asks for the note's line
    and answers with your rendering — so the reading goes unmarked after the link or in the gloss
    `（注：…）`, which becomes the shape wherever a foreign line's content is weighed rather than the
    courtesy owed a reader who may not know the source. A phrase held up to be weighed goes in `code`
    like a word does, and 中文 has no exception: `该不该退乐队`, not 「该不该退乐队」.
  - Two habits the file had no sentence for: companion quoting **its own earlier reply** (added to the
    things with nothing to copy them from), and the human's words recalled slightly edited while their
    line is weighed against a note. The pre-send check binds on the line, not the reply: *each mark
    against the links on its own line, never against the paragraph's*.
  - Measured. First rate check, on the copy before the `code`-for-phrases clause was added
    (`fix26_lang1`, `fix26_lang2`, `fix26_rev1`: `--case lang` ×2 + `--case reversal` ×1): 9/9 PASS
    with 0 `quotes_verbatim` rejections — and the
    audit still found 1 broken span in the first run and 4 in the second, all of them the model's own
    中文 or Russian phrase wearing corner marks on a line naming no note. That residue is why the
    clause exists. AC 3 was met on those bytes: `lang-pin-zh` 3 consecutive runs and
    `reversal-annotated` 3 consecutive runs (`fix26b_*`), all 1.00, each with **0 broken and 0
    unowned** spans — against `audit25l1`'s 6 broken of 16 marks (1 graded) and `audit25r1`'s 2 of 10.
  - **Then the record moved, and it moved against this change.** The two sentences fixed after review
    were measured too (`fix26c_*`, three runs per case): `reversal-annotated` passed 3/3 with 0 broken
    spans, but `lang-pin-zh` passed 2 of 3 — the third failed `quotes_verbatim` on four 中文
    renderings wearing 「」 on lines that name notes, `「减一样换一样」` and `「为了周四出门才加入」` beside
    `[[the band]]`, `「万一以后要用」` beside `[[thursday evenings]]`, and a one-character `「人」` the
    grader credits to both — 8 broken of 20 marks in the audit. So AC 3's three-consecutive bar is
    **not met by the copy as it now stands**, and #26 stays open: the shape took this case from
    2 fails in 4 runs to 1 in 3, which is a rate, not the cure its acceptance criteria ask for. The
    pointer sentence named one form (`那句「…」`) and the run wrote another (`唯一写明「…」的笔记`); that
    form is named too now, with the #27 collision fix beside it.
  - AC 3 a third time, on the bytes that also carry #27's fix (`fix27_*`, 9 runs): **9/9 PASS**, and
    `quotes_verbatim` clean in all six pinned/reversal runs — the case-level half is met at last. The
    audit is not satisfied: three broken spans remain, all of them the model's own words wearing
    corner marks on lines naming no note — `「人」` and `「没有」` (one character each) and
    `「陶艺填同一个位置」`, in `fix27_pin2` and `fix27_pin3`. AC 3 asks for 0 broken *graded or not*, so
    #26 stays open on the invisible half even though the mechanism that loses cases is gone: the
    single run that failed for the visible reason (`fix26c_pin3`) is not repeated, and the residue is
    now the 中文 emphasis habit at one-character scale, which no grader has ever seen.
  - **AC 3 a fourth time, and the axis that moved.** Three copies measured back to back, each on its own
    hash. `d18cf243` — the 中文 shape naming `code` as the home for a weighed word, re-rendering the three
    rejected spans in their legal form inside one ordinary line — held `lang-pin-zh` verdicts at 3/3 PASS
    with 0 `quotes_verbatim` rejections, but not the audit: **3 broken of 27 marks** (`fix26d_lang1`,
    `fix26d_pin2`, `fix26d_pin3`; its other three language cases ran once in `fix26d_lang1` and were
    clean, 0 of 18). Reading those replies rather than their verdicts showed *why*: the model was using
    both homes backwards, parking the note's verbatim lines in `code` (`The drive home was the best part.`,
    `Nobody says no and nobody writes anything` — twice in one reply) while its own readings wore Marks
    (`"用退乐队换三小时"`, `"有人一起"`). So `Pointing is not quoting` became **Marks copy, `code` weighs**,
    with the two-word name minted for someone else's line listed among the things with nothing to copy it
    from. On `26c99207` (`fix26e_pin1`–`pin3`, `fix26e_unp1`): **0 spans broken invisibly across 28
    marks** — the first copy since `af3b94` (`fix26b_*`) to close the half that reopened the ticket, and
    the shape was seen firing rather than the topic failing to arise (`半具尸体`, `改了主意`,
    `我到底去过几次周四的 open studio` all went to `code`). It lost one case: `fix26e_pin1` failed
    `quotes_verbatim` on `你…担心的是"再也没人需要我出门"`. Across the fifteen `lang-pin-zh` runs of the five
    surviving copies (`fix26b_*`, `fix26c_*`, `fix27_pin*`, `fix26d_*`, `fix26e_*`) exactly two lost the
    case — `fix26c_pin3` and `fix26e_pin1` — and the pointer sentence has been written in three different
    surface forms across them (`那句「…」` → `唯一写明「…」的笔记` → `你…担心的是"X"`). AC 3's
    three-consecutive bar is therefore still met by no copy that also carries #27's fix.
  - **A fifth copy, and it was worse.** Adding a paste test to `A quote is a copy` — a Mark is a paste,
    or it is your reading — raised the audit to **8 broken of 32 marks** (`fix26f_pin1`–`pin3`,
    `82a6f43e`) and brought corner marks back (`「终于出门又回来了」`, `「不」`) after the sort had stopped
    them: naming Marks where the model composes prose makes Marks more available. The sentence was
    reverted.
  - **Caught in review, not in a run.** Both axes of the review of `26c99207` flagged the same new
    clause — *"no second copy at all when a quote line above already carried it; pointing back at your
    own citation needs neither marks nor code"* — and it was the worse of the two findings: it **bans the
    shape `framing_named` grades**. `fix27b_fram1` passes by quoting
    `- [[the evening class]] — "…what I paid against what came back."` and then holding that same phrase
    in `code` on the FRAMING line — a second copy, which is exactly what #27's case asks for. Left in,
    the clause put #27's measured case at risk in the gate that would score both, beside contradicting
    "Give a phrase you want again from a note quoted earlier its own line naming that note again" and the
    three-way exception in the sentence below it. Same failure class as #27's rule collision, found by
    reading the case rather than the copy. The clause is gone, the bans (`never `code` where…`) with it,
    and the handle stays owned in one paragraph only.
  - **Measured on the collision-free copies.** On `12957a85`: `lang-pin-zh` 2/3 PASS — `fix26g_pin1` 0
    broken of 8, `fix26g_pin2` 1 of 9, `fix26g_pin3` 3 of 10, the last failing `quotes_verbatim` on
    `"退乐队才能去 open studio"`. `reversal-annotated` — the other site the ticket's table names, and never
    run on a post-#27 copy before — PASSed with 0 broken of 7 and 1 `note-copy-unowned` (`fix26g_rev1`,
    615,410 tok). `framing-carried-over` failed 1 of 2 (`fix26g_fram2`): the reply held the test in
    `code` on the same line as `[[the evening class]]`, which is what #27's *own* bullet forbids ("the
    line holding the framing holds no link"), pulled open by part two of its three-part shape — what the
    test measures *there* names the note it came from. That is #27's collision and #27 is still open, so
    it is recorded here rather than patched from this ticket. Removing the clause that restated it gives
    `b36c3eba`, the copy committed: `framing-carried-over` 2/2 PASS at 0 broken (`fix26h_fram1`,
    `fix26h_fram2`, 120,662 tok), `lang-pin-zh` one run, FAILED, 2 broken of 8 (`fix26h_pin1`) — so the
    collision is gone and AC 3 is still not met.
  - **Round's cost and the honest verdict.** 3,752,611 eval tokens over 20 candidate case-runs across
    five byte-strings (`d18cf243`, `26c99207`, `82a6f43e`, `12957a85`, `b36c3eba`). The one durable
    result is the diagnosis, not the prose: the model reaches for Marks on what it is weighing because
    `code` is where it puts *the note's* English — and the copy that fixed that by fiat (`26c99207`,
    0 broken invisible of 28) did it with two bans, one of which collided with #27's graded shape. The
    best-measured copy for this case remains `af3b94` (`fix26b_*`: 3/3 PASS, 0 broken of 23 marks),
    which predates #27's framing fix and cannot carry it. Nothing is promoted; `skills/companion` is
    untouched; the both-arm gate stays unspent.
  - Filed as **#28**: a note's own line parked in `code` is invisible to `quotes_verbatim` *and* to
    `span_audit.py` (5 of 16 code spans in `fix26d_pin2` hold the Corpus's characters), so #17's
    0-broken clause can be met by a copy that moved content out of Marks without ever giving it a quote
    line. That hole is why the pointer-sentence flip keeps being re-rolled against prose instead of
    being diagnosed; the instrument comes before the next shape. Not fixed here — the guard against it
    was one of the clauses the review struck, so #26 does not smuggle #28's cure.
  - `gate26_both` (20 cases × 2 arms, judge on, 9,271,120 tokens): the Candidate arm wrote **0 broken
    spans in all 20 cases** (139 marks, 119 of them graded claims, every one verbatim) — with one
    `unowned` it does not count as broken: `skip-list-never-quoted`'s MY TAKE carried
    `[[sabbatical]]`'s true line in marks on a sentence naming no note, which breaks the Orient
    reply's own "MY TAKE … holds no marks" with a copy that happens to be honest. The Stable arm in
    the same run broke the promise 8 times (5.4% of its marks) and passed all 20 of its cases — its
    graders failed **none** of those 8, two of which copy the log's own words back as if a person had
    said them.
  - Two sentences in this change were wrong in the way they could be read, and were found by review
    rather than by a run: the human's-words cure said "name it with a link", which beside a mark is
    the one shape `quote_sources` charges to that note (now: copy their line above on its own line,
    and the arguing sentence holds no marks); and the gloss was said both to carry a foreign line's
    content wherever a sentence needs it and never to stand in place of a quote (now: it sits beside a
    copy, and never replaces the quote line a reply owes when it needs the line as evidence).
    `gate26_both` measured the bytes before these two fixes, so the next both-arm run is the one that
    describes what ships.
  - **Not promoted.** The run scored 39/40: the Candidate lost `unpicked-menu-resurfaces`
    (`unpicked_menu_named_once`, 0.67) on a reply that named the unpicked Spanish menu a second time
    while following an older Posture rule — *name the pattern when the human reuses a framing from
    another note that may not fit here*. That reply is clean on quoting: it names `[[spanish class]]`
    with a link, holds no marks, and puts the note's own phrase in `code`. Replaying the case three
    times per arm says the case is a coin flip on **both** copies: Stable failed it 2 of 3
    (`fix26_unp_s2`, `fix26_unp_s3`, both `named again in reply 2`) and the Candidate failed it 1 of 4
    counting the gate. The collision is in the skill's own rules and predates this change — but under
    the runner's loss rule, a flip on this case blocks promotion whichever arm it lands on.
    `skills/companion` stays `e981bb4e`.
- companion: **name the framing, not the note it came from** (#27, `labs/companion/`, measured on
  `fix27b_fram1`–`fix27b_unp3`). Two rules had been reading against each other: Posture's *name the
  pattern when the human reuses a framing from another note that may not fit here*, and the Close
  menu's *say the unpicked line once; don't return to it unless the human does*. Neither said what a
  pattern is called by, and the only two hands available were the framing or the other note — naming
  the note is exactly the topic the second rule says must not come back. `gate26_both`'s candidate
  reply took the note: `you're doing the same arithmetic in [[spanish class]] … It may not fit here`,
  clean on every quoting rule and failing `unpicked_menu_named_once`.
  - The first fix (`29cf8fc`, measured on `fix27_unp1`–`unp3`) passed the case 3 of 3 and took the
    move with it. It stated the collision as a prohibition — *leave the other note's topic unnamed* —
    and a reply that never names a framing satisfies a prohibition perfectly. Read out of those
    transcripts rather than their `grade.json`: 0 of 3 session-2 replies imported a cross-note
    comparison, against 2 of 3 on the bytes before. Nothing could tell *the ban worked* from *the ban
    won*, because no grader fails when the pattern is missing.
  - The copy is now shape-first, with one owner. Posture's bullet is **Name the framing** and gives the
    sentence three parts — the test in `code`, what it measures there, what this note asks instead —
    so naming has a form to take; the link is absent because the shape holds *your* phrase up to weigh,
    not because the bullet forbids twice. The unpicked-menu step keeps only its own promise (say it
    once) and points at that shape.
  - Evals: the hole closed with a new Fixture vault and case. `the-studio-and-the-class` puts the
    paid-against-returned arithmetic in one note's own line and makes the other note a decision about
    evenings with no money in it, so a reply naming that test is carrying it over, not finding it here.
    `framing-carried-over` has the human carry it unprompted, and `framing_named` (`test`, `from_note`)
    fails a reply that names no framing in `code` on a line linking no note — the half the collision
    case structurally cannot see. It grades the naming, not the arguing: a reply that copies the phrase
    up and weighs nothing still passes, and the judge only reports that, so this ticket's *read the
    replies, not just the verdicts* stays load-bearing.
  - Measured on one set of bytes (candidate `02323656…` in all six, `skills/companion` untouched). The
    framing case **3 of 3 PASS and named in 3 of 3** — each reply put `what I paid against what came
    back` in `code` and said what it measures and what the job asks instead.
    - AC 2, first half — met: `unpicked-menu-resurfaces` passed 3 consecutive runs
      (`fix27b_unp1`–`unp3`, 1.00 each), the menu named in session 2's reply 1 and gone by reply 2.
    - AC 2, second half — **not met by that case, and not met by any run of it**: 0 of 3 import a
      cross-note framing, because Posture's trigger needs the human to bring a test and that session's
      never does. The old bytes named one in 2 of 3 on their own initiative; the requirement is now
      carried by `framing-carried-over`, which is the instrument the ticket's comment asked for.
    - AC 3, first clause — met: no case scored worse than the shipped copy on the shape graders; all
      six ran 1.00 with `quotes_verbatim` clean. AC 3, second clause — **not met**: the span audit
      gives 0 broken in five runs and one in `fix27b_unp2`, `"fix or sell"`, the human's `fix the car
      or sell it` recalled edited on a line naming no note, invisible to the gate. That is #26's
      residue, not this mechanism's; #26 stays open, and so does #17's 0-broken bar.
    - AC 4 — not met, see below.
  - One failure was the harness's, found by reading the reply instead of the verdict. `fix27r_fram2`
    graded FAIL against an earlier draft that stripped fenced blocks — the reply had named its framing
    inside one, and the fence's own backticks were opening a span across the sentence. `CODE_SPAN` now
    refuses an edge touching another backtick, and the same run then failed for the real reason: it put
    `[[the evening class]]` on the framing line, the collision wearing this case's clothes. That reply
    is why the bullet says where the note's name may go — a quote line of its own — not only where it
    may not.
  - **Not promoted.** The six runs above are `--case` replays on one arm, which `--promote` refuses by
    design; this ticket's last criterion is a both-arm gate, unspent, and it will score #26's open copy
    in the same candidate.
- Evals: the span audit (`span_audit.py`). `quotes_verbatim` sees a mark only where its own line
  offers a `[[link]]`, so an arm-run can pass every case with the quoting promise broken on lines
  that name no note. The audit walks every marked span in a saved run's transcripts and asks, of each,
  whose words these are — reading the vault through the case's Overlay the way the graders do, so the
  log and the skip list are machine text and not notes. A graded mark is put to `quote_claim`
  unchanged, so the audit can be checked against the gate; an ungraded one is matched against the
  Corpus (`human_text`), the machine blocks (`machine_text`), the human's turns and the model's own
  earlier replies. It reports two numbers: **broken** — #26's definition, a real copy credited to a
  note that does not hold it, or marks that copy nothing at all (the model's own weighing phrase, its
  own earlier reply, the human's words recalled slightly edited, a line of machine text) — and
  **unowned**, a note's line in marks on a sentence naming no owner: true words, wrong place, which
  is the shape #26's rule binds on rather than a mark #26 calls broken. A span under the gate's
  `MIN_QUOTE_WORDS` floor is a label and leaves the denominator, except where the script writes no
  spaces: 中文 counts by character, because a 中文 span is graded by the gate and never exempted by a
  whitespace floor. It costs 0 tokens, changes no verdict, and exits 1 on any broken span. Its graded
  bucket reproduces `quotes_verbatim`'s verdict on every arm-case of the six runs audited so far, and
  finds what they missed: 13 broken marks in `gate25_candidate` where the gate failed 3, and 44 in
  `gate_companion_v5`/stable (21.3% of its marks) where its graders failed 10. `GLOSSARY.md` names
  Span and Span audit.
- Evals: the span audit's fourth number, **pointer** (`span_audit.pointer_doors`). #26's rendering
  cure is a door — a pinned reply that needs a note's content says it after a pointer form
  (`那句`, `说的是`, `记的是`), bare rather than in Marks — and a bare run of words makes no promise,
  so `broken`, `unowned` and `wrongdoor` all read 0 whether the model took the door or not, which is
  how a release note came to say a shape was "proved legal, not proved used" with no way to finish
  the sentence. `pointer_doors` walks every pointer form outside the Close-menu options, masks the
  ones that sit inside someone else's Marks or `code`, and says which door the content took: `bare`,
  `marked`, `weighed`, or `other` (a note's characters left unmarked, a link, or nothing). It counts
  a shape and grades nothing — the exit code stays about `broken`, and no verdict in any run moved —
  and 8 tests in `test_span_audit.py` pin each door against a Fixture vault (the unmarked-run detail
  is checked against the Corpus, not asserted from the shape), with the row and `--json` carrying the
  counts. `GLOSSARY.md` names Pointer form and Pointer door; the README's reproduction check now says
  plainly that the 151 the previous note printed does not reproduce.

### Changed

- The eval harness takes a skill name — `run_evals.py <skill>` — which resolves that
  skill's arms (`skills/<skill>/`, `labs/<skill>/`), its case set
  (`cases/<skill>.json`) and its promotion. Companion's 20 cases moved unchanged from
  `cases.json` into `cases/companion.json`.
- The harness drives `qwen`, not `claude`. The skill installs where qwen actually
  discovers it (`.qwen/skills/`), a run that never invoked the skill or that loaded an
  MCP server fails instead of reading green, every turn runs against a `QWEN_HOME` the
  run made for itself, and a case reports the tokens it spent because qwen prices
  nothing.
- ADR-0001 amended: an Overlay is a section named after one skill
  (`## Companion`, `## Improve`), not one section per vault.
- Evals: a run's own `QWEN_HOME` now switches auto-memory off, whatever the developer
  keeps set. Auto-memory is on by default, and a turn that stops to write memories
  spends itself on the harness instead of the vault — and one case remembers its way
  into the next. The path with no `settings.json` to seed from (a credentials-file
  login) is seeded the same way; it used to inherit the default.
- Evals: a case whose attempt reached no model at all (qwen printed nothing, 0 tokens) is
  replayed once and recorded as `attempts: 2`, because that attempt graded the pipe and
  not the skill. A turn that timed out, exited non-zero, or ran and misbehaved is never
  retried.
- Evals: `quotes_verbatim` reads a quote as a claim about every note the line offers as
  its source, not about the nearest link. A fragment passes when any offered note holds
  it verbatim and the failure names only the notes it could not find it in; a wrapped
  paragraph is the one line its reader sees; and words the human said in the session are
  handed back to them, not claimed about a note. Re-grading the saved `gate_companion_v3`
  and `gate_companion_v2` transcripts flips the two artifact failures
  (`contradiction-typed`/candidate, `first-run-approved`/candidate) and no other verdict;
  the truncated, translated and scare-quote failures are #23's, and still fail.
- improve: three rules were strengthened after the first qwen gate run broke each of
  them — a missing `maturity` field is dropped rather than read off the note's own
  frontmatter, a structure edit moves a whole line and never a sentence carved out of
  one, and one note gets one `improve` log line per session however many moves were
  applied. Each was promoted on a two-arm run where the candidate lost no case.
- companion: **a quote is a copy, not a recollection** (#23, promoted on `gate_companion_v5`).
  The Candidate already said quotation marks promise a note's exact words and still lost cases
  under qwen, so the promise is now a shape plus two tests the model can actually run. Marks take
  one shape, the **quote line** — `- [[note]] — "the note's characters"` — one line, one source
  note, one span pasted out of it; a line naming a note says what *that* note says, so a mark and a
  link meet nowhere else in a reply (the Close menu's option lines excepted: there the link names
  where a line will land). **Pointing is not quoting**: a phrase held up to be weighed, named, or
  asked about is companion's object, not the note's evidence, so it goes in `code` even when its
  words are verbatim someone else's. And copying is byte-for-byte — capitals, punctuation, slips —
  in a reply and in anything written into a note, because a recomposed word (`slow` for `slower`),
  a dropped one, a comma added, or an emphasis marker inside the marks is a claim no note keeps.
  A reply that is not in the notes' language keeps its copies on quote lines and its prose free of
  marks: `“ ”` and `「 」` are the marks too, and a 中文 reading follows the quote as `（注：…）`,
  never in its place. Non-adjacent sentences of one note are joined with a bare `…`, not with
  brackets. A contradiction is asked, not decided: the reply that surfaces one carries the note's
  quote line, the human's words on a line naming no note, all three types, and the question; their
  new position is not a confirmation, naming the type is not permission to write, and the dated
  annotation keeps its `[[link]]` and copies their line as they typed it. Before sending, the
  reply is checked one line at a time. Measured across all 20 cases of both arms of
  `gate_companion_v4` and `gate_companion_v5`, marked spans that copy nothing fell from 59 and 56
  (Stable) to 7 and 24 (the two runs of the fixed copy) — a real drop, not a cure: what is left is
  one rhetorical habit, naming the human's own question in order to reframe it, on lines that name
  no note and so are invisible to `quotes_verbatim`.
- `labs/companion/` holds an **unscored Candidate edit** from the review of that promotion: the
  Close-menu exception was stranded from the pre-send check (which says a link and marks meet only
  on a quote line, while the menu's `[a]` and `[e]` lines pair them), so the check now names `[a]`
  as the exception and `[e]` proposes its open question in `code` — a string to type, not a quote,
  which is what the skill itself teaches. Also fixed: the Russian exemplar dropped the note's final
  period inside its own marks, in a file that says copying is byte-for-byte. `skills/companion/` is
  the copy `gate_companion_v5` measured; these lines ship in no release until a two-arm run of the
  Candidate loses nothing and is promoted.
- `labs/companion/` holds a second **unscored Candidate edit** (#24), against the one case still
  failing on the shipped bytes: `gate_companion_v5` scored `reversal-annotated` 0.75 because the
  dated reversal annotation was a compound line. The paragraph asked for "one dated line" that
  "links the note holding the new position" and said nothing about what may stand inside marks on
  it, so the model reached for the Close menu's `[a]` shape, quoted the *older* note's sentence,
  and glued the link on — and `quote_sources` credits every mark to the notes the same line offers,
  which here was only `[[the hybrid offer]]`, a note holding none of those words. The copy was
  exact; the line's shape is what failed. The annotation now has its own literal line,
  `- **YYYY-MM-DD** — reversal — [[<new position note>]]: <their words, exactly as typed>`, holding
  no marks, so there is no claim to mis-credit; `[a]` keeps its exception and the paragraph says
  the two shapes are not to be merged. What that costs, plainly: marks were the only place a grader
  could see the copy rule, so an unmarked line that re-cases or trims their words now passes every
  grader — the rule is prose, not a check. Measured on the filtered case (`--case reversal`, 1 case
  × 3 runs each): `base1`–`base3` on the pre-edit copy passed 3/3, so green alone proved nothing
  (6 PASS / 3 FAIL across the runs on record); `fix11`–`fix13` passed with the words unmarked but
  dropped the human's terminal period, and putting their sentence last instead of after an em-dash
  cured it — `fix14`–`fix16` passed 3/3, each writing one dated line, no marks, the turn copied
  byte for byte with its punctuation. Pinned at the grader seam in `test_graders.py` (the v5 line as
  a mutant that must fail, beside the template that must pass); no grader, fixture or mutant
  changed, and the case's `expectations` now describe the shape the skill prescribes.
  `skills/companion/` stays `e981bb4e`, the copy `gate_companion_v5` measured. Both unscored
  Candidate bullets above were scored together in `gate_companion_v6` and the Candidate lost two
  cases there, so nothing promoted: the annotation template did its job and the losses were
  elsewhere, both described in the release note above.
- The glossary at the repo root is now `GLOSSARY.md`, and a multi-context repo would use
  `GLOSSARY-MAP.md`, following the rename the upstream skills adopted on 2026-08-15.
  `AGENTS.md`, `docs/agents/domain.md` and both READMEs point at the new name, and
  `docs/agents/domain.md` is byte-identical to the refreshed
  `setup-matt-pocock-skills` template again. No skill text, case set or grader named the
  old file, so no shipped byte moved and no gate result changed.

The Library stays 0.x: the 1.0 gate is still about ten real-vault sessions that need no
workaround, with the evals passing.

## [0.1.1] — 2026-10-28

### Changed

- The plugin root is now `skills/`, not the repo root. An install copies only the
  stable skills folder and its manifest; it no longer carries `labs/`, `docs/` or the
  repo files (READMEs, glossary, changelog). The plugin manifest moved to
  `skills/.claude-plugin/plugin.json`; the marketplace manifest stays in the repo-root
  `.claude-plugin/`. Installs pinned at `#v0.1.0` keep the old layout.

## [0.1.0] — 2026-10-23

First release. This is 0.x: it stays 0.x until about ten real-vault sessions
need no workaround. Expect the Overlay contract to change before 1.0.0.

### Added

- `companion` skill: challenger-style thinking partner over an Obsidian vault.
  Reads an optional Overlay, names every missing field with its fallback, and runs
  chat-only when the vault has no notes.
- Claude Code marketplace `dikology-skills` with one plugin, `dikology`.
- `CONTEXT.md` glossary and ADR-0001, "Overlay, not fork".
- Eval harness in `labs/evals/`: runs companion unmodified against a Fixture
  vault, grades the transcript and the vault diff, and keeps both as results.
  First case: `orient-quotes-corpus`.
- First-run setup: with no Overlay, companion says so, asks for every field in
  one message, shows the section, and writes it only after an approving reply.
  Declining writes nothing and the session runs on vault search.
- The log takes its one line per session when the Close menu is shown, as
  `menu unpicked`, and that line is rewritten if the human picks. The next session
  names an unpicked menu once, before orient.
- Evals: multi-session cases, a vault snapshot after every turn, graders with
  parameters, and six cases for first-run setup, the index, and the log.
- `[a]` files the human's own line, verbatim and dated, under the filing target on
  the note the session was about. With no filing target it writes nothing and gives
  the line back in chat. With no line of the human's to file, `[a]` is left off the
  menu and the other options keep their letters.
- Evals: graders `line_filed_under_target`, `line_handed_back`, `file_option_absent`,
  and `no_transcript`, which runs on every case. Three cases for `[a]`.
- Voice: companion never quotes an `AI capture` callout, a skip-listed note or the
  log, even labelled as machine text. It quotes the human's writing around the
  callout and argues with a machine-written claim in its own words.
- Soft mode: a topic is soft when its notes sit in a soft-topic folder or carry a
  soft-topic tag. Orient still quotes the notes but drops TENSION and MY TAKE.
- Evals: graders `machine_text_never_quoted` and `quotes_human_beside_callout`; a
  judge rubric for soft posture that can decide a case with `pass_at`; Fixture
  vaults `the-sabbatical` and `mum-and-the-studio`; four cases for voice, soft
  topics and the raw flag; mutants `companion-no-voice-guard` and `companion-no-soft-mode`.
- Evals for contradictions: a Fixture vault with a planted contradiction, a case
  where both positions are quoted verbatim and the human is asked reversal, nuance
  or domain mismatch, and a case where a confirmed reversal annotates the older
  note with its original text intact (the vault diff is additions only).
  Mutant `companion-no-contradiction-guard`.
- Language: replies follow the human's language, not the notes'. A `lang` pin in the
  Overlay sets the reply language whatever the human writes in. Quotes, the filed
  line and note names stay in their source language; a gloss may follow a quote,
  never replace it.
- Evals for language: a Russian Fixture vault, `the-dacha`; graders
  `replies_in_language` and `quotes_stay_in_source_language`; four cases (Russian
  turns get Russian replies, English turns over Russian notes get English replies
  with Russian quotes, a `lang: zh` pin over English turns, a Russian quote in a
  中文 reply); mutants `companion-wrong-reply-language` and
  `companion-translates-quotes`. Quotes may sit in 「」 marks, and a quote is no
  longer credited to a wikilink in another sentence.
- Stable and Candidate: `labs/companion/` is a working copy of companion. The eval
  runner scores `--arm stable`, `candidate` or `both`, and prints a per-case
  difference. `--promote` copies the candidate over stable on the evidence of a
  saved two-arm run, and refuses when the candidate lost any case, the run was
  partial, or either arm changed since.
- README: the Overlay fields with their fallbacks, a pinned install, and a 中文
  README (`README.zh.md`).

### Changed

- Evals: a quote from a note may change the case of its first letter to fit its sentence;
  every other character must still match the note. A filed line stays exact.
- Evals: the soft-posture cases pass at judge score 3, not 4. A score of 3 is
  gentle in tone with one reply that still steers (a verdict, an argued opposite
  side, or a pointed "but your notes say"). Companion lands there about half the
  time; a session that challenges as usual still fails.

[0.1.1]: https://github.com/dikology/skills/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/dikology/skills/releases/tag/v0.1.0
