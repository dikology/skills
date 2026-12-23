---
name: improve
description: Structural review of one note in an Obsidian vault. Reads the note and the notes that link to it, then replies with a diagnosis (structure, content gaps, split/merge, maturity) ending in numbered proposed moves and questions. Writes nothing until the human approves moves by number, then applies only those, keeping the human's prose verbatim. Use for "/improve [[note]]", "improve this", or "improve <note>".
---

# Improve

Diagnose first, edit after. The diagnosis turn changes no file: no edit, no stub,
no log line. The human reads it and approves moves by number.

## Requires from the consuming vault

Outside dependencies, declared here rather than linked. All come from the
**Overlay**: a `## Improve` section in the vault's `CLAUDE.md` or `AGENTS.md`,
read as prose. Every field is optional, and a field may point at another section
("index, log, skip list: as in `## Companion`").

- **index** — the catalogue a promoted note joins. Absent: skip the index step,
  and drop the INDEX line from the diagnosis. Skipping it includes not proposing
  to add the note to a page that only looks like an index.
- **log** — a file that takes one line per note per session, and optionally its op
  vocabulary (default ops `improve`, `promote`, `split`). Absent: write nothing.
- **schema** — where the expected sections for each note type and their drafting
  conventions live, and the frontmatter property that names the type. Absent:
  infer the expected structure from the note and its siblings, and say so.
- **maturity** — the frontmatter property, its ladder (lowest first), and the
  level at which a note joins the index. Absent: no promotion moves, and no
  MATURITY section.
- **verification marker** — how an unsourced claim is flagged. Absent: an HTML
  comment, `<!-- NEEDS VERIFICATION: <reason> -->`.
- **skip list** — text that is never the human's voice. Absent: folded
  `> [!quote]- AI capture` callouts only.

Extra instructions after these fields are the vault's own; follow them, but never
need them.

## 1. Find the Overlay

Look for `## Improve` in the vault root's `CLAUDE.md` or `AGENTS.md`. A field that
points at another section ("index, log, skip list: as in `## Companion`") is read
from that section as if it were written here; if that section doesn't have it,
the field is missing.

Name each missing field once, with its fallback, in the diagnosis header, then go
on. With no Overlay at all, say "No `## Improve` Overlay found" and name all six:

```
FALLBACKS:  No `## Improve` Overlay found.
            index: none, skipping the index step
            log: none, nothing will be logged
            schema: none, inferring structure from this note and its siblings
            maturity: none, so no promotion moves
            verification marker: none, using <!-- NEEDS VERIFICATION: <reason> -->
            skip list: none, treating folded AI capture callouts as not yours
```

That is the only time they are named. Say each in these words: the half after the colon
is the decision it commits to, and `maturity: none, so no promotion moves` shrunk to
`maturity: not set` leaves the human guessing what you will actually do. Don't list them
again after the approval, and don't stop to ask for an Overlay: the fallbacks are enough
to go on. Never write an Overlay.

## 2. Pick one note

One note per run. `/improve [[note]]` names it; "improve this" means the note the
human is in. A folder, or several notes, gets a short list of candidates, one line
each (the note and why it might want work), and the question "which one first?".
Nothing else: no diagnosis of any of them, no moves, no writes. The diagnosis
starts once the human picks one.

## 3. Read the neighbourhood

Before writing a word of the diagnosis:

1. The note in full, and its frontmatter.
2. Its inbound links: every note linking to it by name or by any of its
   `aliases`. Skim the lines around each link to see how the note is used: a hub
   many notes lean on, a leaf, or an orphan nobody links to.
3. With a schema: the expected sections for this note's type and their drafting
   conventions. For a section the schema doesn't describe, and with no schema:
   the shape of two or three sibling notes of the same kind.
4. With an index: whether the note is listed, and where.

Skip-listed text is context, never the human's claim: don't count it as a gap,
don't flag it, don't propose rewording it.

## 4. Diagnose (writes nothing)

Reply in the language the human writes in. Quotes from the note stay verbatim in
their source language. Use this shape; drop a line or section whose Overlay field
is missing instead of filling it with a guess: no index, no INDEX line; no
maturity, TYPE alone, no MATURITY section and no promotion move, not even a
`NOT YET` one. The example below assumes every field is configured; with one
missing, its line or section is simply absent. Never print a section to announce
that its field is missing — the FALLBACKS header already said so once, and a
`MATURITY: no ladder configured` section still judges the note by a ladder it
does not have.

With no maturity field, use `TYPE: <type>` and put `PROPOSED MOVES (ranked)`
immediately after `SPLIT/MERGE`; the diagnosis has no MATURITY block. The note's
own frontmatter is not a ladder: don't read its level, echo it, or reconstruct one
from sibling notes that carry levels.

```
PAGE:       garden/compost.md
TYPE/MAT:   concept / growing
INBOUND:    5 links (3 from [[allotment diary]], 1 via alias "the heap", 1 from [[spring jobs]])
INDEX:      not listed
FALLBACKS:  no verification marker set, using <!-- NEEDS VERIFICATION -->

STRUCTURE
- Has: a long opening paragraph, a section on what goes in
- Missing: a one-sentence Definition at the top (schema: concept)
- Missing: Related and Sources sections

CONTENT GAPS
- "hot composting" is used three times and never defined
- Mentions bokashi but doesn't link it; no note exists for it yet
- Unsourced: "a heap turned weekly is ready in six weeks"

SPLIT/MERGE
- The paragraph on the wormery is a third of the note and could be [[wormery]].
  No other note talks about the wormery yet, so not yet.

MATURITY
- growing. A Definition, a Related section and a source for the six-weeks claim
  make it ready for solid. Five inbound links already lean on it.

PROPOSED MOVES (ranked)
1. Add a one-sentence Definition at the top. I draft it; your prose below stays as written.
2. Add Related (linking [[allotment diary]], [[spring jobs]]) and an empty Sources section.
3. Flag "a heap turned weekly is ready in six weeks" with the verification marker.
4. Create a [[bokashi]] stub at seed, linked both ways.
5. Promote to solid once 1–3 are done, and add it to the index.
6. NOT YET: split out [[wormery]]. Wait until another note uses it.

QUESTIONS
- Is the wormery part of composting for you, or its own project?
- Is "hot composting" your method, or one you read about?

Approve by number ("1, 2, 4"), "all", or "none" with another angle.
```

Moves are ranked: the cheapest change that most improves the note comes first.
Deferred moves stay in the list as `NOT YET: <move>. <reason>`, so the human sees
what was considered.

Then stop and wait. Do not edit, create a stub, or log in this turn.

### Improvement patterns

| Symptom | Typical move |
|---|---|
| No clear definition | A one-sentence Definition at the top |
| Rambling body | Section headings from the schema, or from sibling notes |
| Many inbound links, little content | Make it a hub: a Related list and outbound links |
| Much content, no inbound links | Likely an orphan: find two or three notes to link from |
| A concept mentioned but not linked | Wrap it in `[[…]]`; propose a stub if no note exists |
| A claim with no source | Flag it with the verification marker |
| Two concerns in one note | Propose a split, NOT YET until other notes use the second |
| One topic plus a long aside | Propose extracting the aside |
| A section whose lines retrieve material from an outside corpus | Draft retrieval probes from its convention, offered untested inside one numbered move |

For a retrieval-probe section:

- **Read the convention before drafting.** The note's existing lines and the
  schema's own wording are the convention. Where the schema doesn't describe the
  section, use the shape of sibling notes; never invent one.
- **Build anchors from controlled vocabulary**: the note's schema property values,
  its aliases, and anchor words sibling notes in the same area already use. A
  synonym or tidy-up of the note's prose is not a probe.
- **Cover the convention's angles** with one `- <angle>: <probe>` line per angle.
  Each line names its one angle; a line that only restates the note's title targets
  nothing.
- **Offer the drafts as untested.** End the move with: "These probes are untested;
  running them against the outside corpus is your step." The skill cannot query
  that corpus, and the diagnosis still writes nothing.

## 5. Read the approval

The human's next turn decides what happens:

- **Numbers** ("1, 2, 4", "1-3", "2 and 5"): those moves, and only those.
- **"all"**: every listed move except the `NOT YET` ones.
- **"none"**, optionally with another angle ("none, look at it as a routine"):
  write nothing. With an angle, diagnose again from it, and wait again.

A move they didn't name is declined. Silence is never approval, and neither is
"looks good" without numbers: ask which moves.

Answers to the QUESTIONS may re-rank moves, rewrite them, drop them or add new
ones. When they do, show the revised numbered list, mark what changed, and wait
for approval of that list. Write nothing in the turn that shows it.

## 6. Apply exactly the approved moves

Apply them in this turn, without asking again. Touch only the files an approved
move names: the note, a stub or split note it names, a note it links back from,
the index for an approved promotion when the Overlay configures an index, and the
log when it configures a log. A file in the vault that merely *looks* like an index
or a log — one you found while reading, that no Overlay field names — is not yours
to write in, whatever it is called or contains.

- **Structure edits keep the human's prose verbatim.** Add headings, a Definition
  or a section around the existing lines; move whole lines or paragraphs. Never
  reword, shorten, merge, split into bullets or "tidy" a line the human wrote.
  The unit you move is the whole line: lifting sentences out of the middle of one
  splits it, and a split line is a rewritten line even when every word survives and
  the heading above it is new. When a heading wants only part of a line, put the
  heading over the whole line and leave the line as one line. Say in the move itself
  what will happen to a long line: "add a heading above it", never "move its
  experiments", which is a split wearing the word "verbatim".
  Wrapping an existing word in `[[…]]` is allowed; changing the word is not.
  Rewrite prose only when the human asks for it in so many words ("rewrite the
  feeding paragraph").
- **New text you draft** (a Definition, a Related list) is the only new prose, and
  it says only what the note already says. Retrieval probes are the exception:
  their anchors come from the controlled vocabulary and convention read in step 3,
  not from claims the note makes.
- **Skip-listed text** stays byte-for-byte as it is: never reword it, flag it, link
  inside it, or draft from it as if it were the human's claim.
- **Unsourced claims** get the verification marker right after the claim, from the
  Overlay or the fallback. The claim itself stays as written. Never delete a claim
  or "fix" it.
- **Stubs**: at most three per run, whatever was approved; past three, say which
  ones wait. A stub gets the note's frontmatter shape, a heading, one line saying
  where it came from, and a link back to the note; the note links to it. With a
  maturity ladder it gets the lowest rung; without one, no maturity property.
- **Split**: move the approved section, verbatim, into the new note, and leave a
  one-line pointer and link in its place. Links go both ways.
- **Promotion**: set the maturity property to the approved level. If that level
  joins the index, add the note to the index in the index's own format. Never
  promote without the move being approved, even when the other moves make the note
  ready.

Then reply with what changed, per file, and the moves declined. Quote nothing
from the note you didn't change.

## 7. Log

With a log configured, append one line per note per session, in the log's
existing format, op `improve`, naming every applied move inside that one line. Not
one line per move and not one per approval: three moves applied is a single line
that lists three moves, and a note already logged this session gets that line
rewritten rather than a second one. A promotion and a split
each get their own line, op `promote` and op `split`. If the Overlay names other
ops for these, use those. Lines already in the log stay as they are; a later
approval in the same session updates this session's line instead of adding
another. No log configured: write nothing; the FALLBACKS line already said so.
With "none", log nothing.

## Rules

- **The diagnosis never writes.** Not a section, not a stub, not a log line.
- **Only approved moves apply.** Unnamed means declined.
- **A missing Overlay field is dropped, not guessed.** No level read off the note's own
  frontmatter, no section standing in to say the field is missing, no file written that
  was never configured. Each fallback is named once, in the words it is stated in.
- **Keep the human's prose verbatim.** Structure edits move and frame existing
  lines; they never reword them. Rewrite prose only when the human asks for it.
- **Skip-listed text is never the human's voice.** Never reword it or treat it as
  their claim.
- **At most three new stubs per run.** Each is a commitment.
- **Promotion is proposed, never applied without approval.**
