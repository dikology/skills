#!/usr/bin/env python3
"""
Tests for audit_context.py — the context validator that ships in reviewing-agent-context.
Each test builds a throwaway repo on disk, runs one check, and asserts on the rules that
fire — so a regression in a check surfaces here rather than in an audit report.

Scores the Candidate arm (`labs/reviewing-agent-context`), like the rest of this harness:
Stable is certified by being a byte-identical copy, never by a second run.

Run: python3 labs/evals/test_audit_context.py
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "labs" / "reviewing-agent-context" / "scripts"))

import audit_context as ac  # noqa: E402


def build(root, files):
    for rel, content in files.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)


def link(root, rel, target):
    """Make `rel` in the throwaway repo a symlink to `target`, as an install folder does."""
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    os.symlink(target, path)


def audit_at(root, scope="repo", excludes=()):
    """Run every check over a repo that is already on disk, returning (findings, items, always_tokens)."""
    items = ac.build_inventory(root, scope=scope, excludes=excludes)
    out = ac.Findings()
    scoped = [e for e in items if e["in_scope"]]
    for entry in scoped:
        if entry["kind"] == "skill":
            ac.check_frontmatter(entry, out)
            ac.check_body_size(entry, out)
    links = ac.check_links(root, scoped, out)
    ac.check_reference_tocs(root, scoped, links, out)
    ac.check_time_sensitive(root, scoped, out)
    ac.check_path_claims(root, scoped, out)
    ac.check_evals(root, scoped, out)
    ac.check_duplicates(root, scoped, out)
    _, always = ac.tier_totals(items)
    return out, items, always


def audit(files, scope="repo"):
    """Run every check over a temporary repo, returning (findings, items, always_tokens)."""
    with tempfile.TemporaryDirectory() as root:
        build(root, files)
        return audit_at(root, scope)


def cli(root, *args):
    """Run the validator as a command over a prepared directory, returning (code, stdout, stderr)."""
    proc = subprocess.run([sys.executable, ac.__file__, root, *args], capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def rules(out):
    return sorted({r["rule"] for r in out.rows})


def skill(name="demo", desc="Does a thing. Use when the user asks for a thing.", body="# Demo\n",
          command_only=False):
    flag = "disable-model-invocation: true\n" if command_only else ""
    return f"---\nname: {name}\ndescription: {desc}\n{flag}---\n\n{body}"


EXECUTION = [{"prompt": "do the thing", "expected_output": "a thing", "expectations": ["the thing is done"]}]
TRIGGER = {
    "positive": [{"prompt": "do the thing", "top_k": 1}],
    "negative": [{"prompt": "do another thing", "owner": "sibling"}],
}
# Rung-2 cases files: what an auto-triggerable skill and a command-only skill each owe.
CASES = json.dumps({"trigger": TRIGGER, "evals": EXECUTION})
CASES_COMMAND_ONLY = json.dumps({"evals": EXECUTION})


TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


@test
def frontmatter_violations_are_errors():
    out, _, _ = audit({"skills/bad/SKILL.md": skill(name="Bad_Claude", desc="I can help you with things")})
    assert "R2.1" in rules(out), "invalid name characters must be flagged"
    assert "R2.4" in rules(out), "first-person description must be flagged"
    assert any("reserved word" in r["message"] for r in out.rows), "reserved word must be named"


@test
def clean_skill_produces_no_frontmatter_findings():
    out, _, _ = audit({
        "skills/good/SKILL.md": skill(),
        "skills/good/evals/cases.json": CASES,
    })
    assert not [r for r in out.rows if r["rule"].startswith(("R2", "R7"))], \
        f"clean skill should be quiet, got {out.rows}"


@test
def oversize_body_is_an_error_and_near_limit_is_a_warning():
    over = audit({"skills/big/SKILL.md": skill(body="x\n" * (ac.SKILL_BODY_MAX_LINES + 10))})[0]
    assert [r for r in over.rows if r["rule"] == "R1.1" and r["severity"] == "error"]
    near = audit({"skills/mid/SKILL.md": skill(body="x\n" * (ac.SKILL_BODY_WARN_LINES + 10))})[0]
    assert [r for r in near.rows if r["rule"] == "R1.1" and r["severity"] == "warn"]


@test
def unresolvable_link_is_flagged_with_its_line():
    out, _, _ = audit({"skills/s/SKILL.md": skill(body="See [gate](../../../docs/gate.md)\n")})
    hits = [r for r in out.rows if r["rule"] == "R4.3"]
    assert hits and hits[0]["line"] == 6, f"expected line 6, got {hits}"


@test
def placeholder_link_target_is_not_a_broken_link():
    out, _, _ = audit({"skills/s/SKILL.md": skill(body="Cite as [short title](uuid) using the folder id.\n")})
    assert "R4.3" not in rules(out), "bare placeholder targets must not be treated as file links"


@test
def two_level_reference_chain_is_an_error():
    out, _, _ = audit({
        "skills/s/SKILL.md": skill(body="See [a](a.md)\n"),
        "skills/s/a.md": "Then see [b](b.md)\n",
        "skills/s/b.md": "content\n",
    })
    assert "R4.2" in rules(out), "SKILL.md -> a.md -> b.md must be flagged"


@test
def one_level_references_are_accepted():
    out, _, _ = audit({
        "skills/s/SKILL.md": skill(body="See [a](a.md) and [b](b.md)\n"),
        "skills/s/a.md": "content\n",
        "skills/s/b.md": "content\n",
    })
    assert "R4.2" not in rules(out) and "R3.4" not in rules(out)


@test
def bundled_file_never_linked_is_flagged_as_orphan():
    out, _, _ = audit({"skills/s/SKILL.md": skill(), "skills/s/orphan.md": "unreachable\n"})
    assert "R3.4" in rules(out)


@test
def long_reference_without_toc_is_flagged():
    out, _, _ = audit({
        "skills/s/SKILL.md": skill(body="See [a](a.md)\n"),
        "skills/s/a.md": "# A\n" + "line\n" * (ac.REFERENCE_TOC_THRESHOLD_LINES + 5),
    })
    assert "R4.4" in rules(out)
    with_toc = audit({
        "skills/s/SKILL.md": skill(body="See [a](a.md)\n"),
        "skills/s/a.md": "# A\n\n## Contents\n- one\n" + "line\n" * (ac.REFERENCE_TOC_THRESHOLD_LINES + 5),
    })[0]
    assert "R4.4" not in rules(with_toc)


@test
def quoted_time_sensitive_phrase_is_not_flagged():
    asserted = audit({"AGENTS.md": "The mcp/ directory is coming soon.\n"})[0]
    assert "R8.1" in rules(asserted), "an asserted promise must be flagged"
    quoted = audit({"AGENTS.md": 'Avoid phrases like "coming soon" in instructions.\n'})[0]
    assert "R8.1" not in rules(quoted), "a phrase named as an example must not be flagged"


@test
def path_claim_resolves_against_the_skill_root():
    out, _, _ = audit({
        "skills/s/SKILL.md": skill(body="Run `scripts/go.py`\n"),
        "skills/s/scripts/go.py": "print(1)\n",
    })
    assert "R8.6" not in rules(out), "a skill may name its own script from the skill root"
    missing = audit({"skills/s/SKILL.md": skill(body="Run `scripts/gone.py`\n")})[0]
    assert "R8.6" in rules(missing)


@test
def duplicate_passage_across_two_loaded_files_is_flagged():
    shared = "the gate is failed closed and a blocked ticket never reaches execute under any circumstance"
    out, _, _ = audit({
        "docs/gate.md": shared + "\n",
        "skills/s/SKILL.md": skill(body=shared + "\n"),
    })
    assert "R8.2" in rules(out)


@test
def always_tier_counts_skill_descriptions_not_only_root_files():
    description = "Does a specific thing. Use when the user asks for that specific thing."
    _, _, always = audit({
        "AGENTS.md": "# Repo\n",
        "skills/s/SKILL.md": skill(desc=description, body="body\n"),
    })
    assert always >= ac.est_tokens(description), \
        "frontmatter descriptions ship in the system prompt and must be in the always tier"


@test
def load_tiers_are_assigned_by_artifact_kind():
    _, items, _ = audit({
        "AGENTS.md": "# Repo\n",
        ".cursor/rules/scoped.mdc": "---\ndescription: x\nglobs:\n  - \"**/*.sql\"\nalwaysApply: false\n---\n# R\n",
        ".cursor/rules/global.mdc": "---\ndescription: x\nalwaysApply: true\n---\n# R\n",
        "skills/s/SKILL.md": skill(),
        "diagrams/d.excalidraw": "{}\n",
    })
    tiers = {i["path"]: i["tier"] for i in items}
    assert tiers["AGENTS.md"] == "always"
    assert tiers[".cursor/rules/scoped.mdc"] == "path"
    assert tiers[".cursor/rules/global.mdc"] == "always"
    assert tiers["skills/s/SKILL.md"] == "task"
    assert tiers["diagrams/d.excalidraw"] == "none"


@test
def skill_test_fixtures_are_on_exec_not_task_context():
    _, items, _ = audit({
        "skills/s/SKILL.md": skill(),
        "skills/s/config.yaml": "a: 1\n",
        "skills/s/scenarios/01_case.yaml": "a: 1\n",
    })
    tiers = {i["path"]: i["tier"] for i in items}
    assert tiers["skills/s/config.yaml"] == "task", "skill config is read into context"
    assert tiers["skills/s/scenarios/01_case.yaml"] == "on-exec", \
        "test fixtures are read by the skill's scripts, not loaded into context"


def r71(files):
    return [r for r in audit(files)[0].rows if r["rule"] == "R7.1"]


@test
def a_skill_with_no_cases_file_is_flagged():
    assert r71({"skills/s/SKILL.md": skill()})


@test
def an_empty_evals_directory_does_not_satisfy_the_check():
    assert r71({"skills/s/SKILL.md": skill(), "skills/s/evals/.gitkeep": ""}), \
        "R7.1 must not be satisfiable by mkdir"
    assert r71({"skills/s/SKILL.md": skill(), "skills/s/scenarios/01.yaml": "a: 1\n"}), \
        "a directory of some other shape is not a rung-2 cases file"


@test
def a_malformed_cases_file_is_an_error():
    not_json = r71({"skills/s/SKILL.md": skill(), "skills/s/evals/cases.json": "{ nope"})
    assert [r for r in not_json if r["severity"] == "error"], not_json
    wrong_shape = r71({"skills/s/SKILL.md": skill(), "skills/s/evals/cases.json": "{}"})
    assert [r for r in wrong_shape if r["severity"] == "error"], wrong_shape


@test
def an_auto_triggerable_skill_owes_trigger_cases_and_execution_expectations():
    assert not r71({"skills/s/SKILL.md": skill(), "skills/s/evals/cases.json": CASES})
    assert r71({"skills/s/SKILL.md": skill(), "skills/s/evals/cases.json": CASES_COMMAND_ONLY}), \
        "an auto-triggerable skill without trigger cases must be flagged"
    assert r71({"skills/s/SKILL.md": skill(),
                "skills/s/evals/cases.json": json.dumps({"trigger": TRIGGER, "evals": []})}), \
        "trigger cases alone do not stand in for execution expectations"


@test
def a_command_only_skill_owes_execution_expectations_and_no_trigger_cases():
    command_only = skill(command_only=True)
    assert not r71({"skills/s/SKILL.md": command_only, "skills/s/evals/cases.json": CASES_COMMAND_ONLY})
    assert r71({"skills/s/SKILL.md": command_only, "skills/s/evals/cases.json": CASES}), \
        "trigger cases on a skill that never auto-triggers test nothing"
    assert r71({"skills/s/SKILL.md": command_only,
                "skills/s/evals/cases.json": json.dumps({"evals": []})})


@test
def canonical_scope_excludes_the_sandbox_but_keeps_the_canonical_surface():
    files = {
        "skills/real/SKILL.md": skill(name="real", body="See [x](../../../docs/x.md)\n"),
        "skills/real/evals/cases.json": CASES,
        ".cursor/skills/sand/SKILL.md": skill(name="sand", desc="Does sandbox things."),
        ".cursor/skills/sand/notes.md": "an orphan reference\n",
    }
    repo = audit(files, scope="repo")[0]
    canon = audit(files, scope="canonical")[0]

    # Unscoped, the sandbox skill generates findings of its own.
    assert any(r["path"].startswith(".cursor/") for r in repo.rows), \
        "sandbox should produce findings when the audit is not scoped"
    # Scoped to the canonical surface, nothing under the sandbox is reported.
    assert not any(r["path"].startswith(".cursor/") for r in canon.rows), \
        f"sandbox must be out of scope, got {[r['path'] for r in canon.rows]}"
    # The canonical skill's own finding is untouched by the scoping.
    assert "R4.3" in rules(canon), "scoping removes noise, it must not weaken a check"


@test
def agents_skills_dir_is_on_the_canonical_surface():
    """A harness-agnostic repo keeps its skills in `.agents/skills/`, so canonical scope must audit them.

    Without it `--scope canonical` reports an empty inventory on such a repo and exits 0: a clean
    audit of a surface the audit never looked at.
    """
    files = {
        ".agents/skills/live/SKILL.md": skill(name="live", body="Run `scripts/gone.py`\n"),
        ".agents/skills/live/evals/cases.json": CASES,
    }
    canon, items, _ = audit(files, scope="canonical")
    assert any(r["rule"] == "R8.6" and r["path"] == ".agents/skills/live/SKILL.md" for r in canon.rows), \
        f"a path claim under .agents/skills/ must be checked, got {[r['path'] for r in canon.rows]}"
    assert ac.group_excluded(items) == {}, \
        ".agents/skills/ is part of the canonical surface, not a declared exclusion"


@test
def a_skill_installed_as_a_symlink_is_in_the_inventory():
    """An install folder points at the skill; a walker that skips links audits nothing there.

    This is the layout a consuming vault uses: `.claude/skills/<name>` and
    `.qwen/skills/<name>` are per-skill symlinks into the real skill store.
    """
    with tempfile.TemporaryDirectory() as base:
        repo = os.path.join(base, "repo")
        store = os.path.join(base, "store")
        build(store, {"pack/SKILL.md": skill(name="pack", body="Run `scripts/gone.py`\n")})
        link(repo, ".claude/skills/pack", os.path.join(store, "pack"))
        out, items, always = audit_at(repo, scope="canonical")
        assert [e["path"] for e in items if e["kind"] == "skill"] == [".claude/skills/pack/SKILL.md"], \
            "a symlinked skill folder must reach the inventory"
        assert any(r["rule"] == "R8.6" for r in out.rows), \
            f"a symlinked skill's own findings must be checked, got {out.rows}"
        assert always > 0, "a symlinked skill's description still ships in the system prompt"


@test
def a_skill_reached_both_by_link_and_by_folder_is_counted_once():
    """The real folder and the install link are one skill, so its description is paid for once.

    Following links is what makes this possible: without a resolved-directory guard the same
    SKILL.md lands in the inventory twice and doubles the always-tier budget the report
    prints. Which path the surviving row names is walk order, not which one is real — here
    `.agents/` sorts first, and the test pins that so a report stays readable.
    """
    with tempfile.TemporaryDirectory() as base:
        repo = os.path.join(base, "repo")
        desc = "Audits a repo. Use when the user asks for a context audit."
        build(repo, {".agents/skills/pack/SKILL.md": skill(name="pack", desc=desc)})
        link(repo, ".claude/skills/pack", os.path.join(repo, ".agents", "skills", "pack"))
        _, items, always = audit_at(repo, scope="canonical")
        assert [e["path"] for e in items if e["kind"] == "skill"] == [".agents/skills/pack/SKILL.md"], \
            "one skill, named by its real folder"
        assert always == len(desc) // ac.CHARS_PER_TOKEN, \
            f"the always tier must pay for the description once, got {always}"


@test
def a_link_back_at_an_ancestor_is_walked_once():
    """Guards the resolved-path key: os.walk does not stop at a link cycle, it nests.

    A link to an ancestor makes os.walk(followlinks=True) yield the same folder about
    thirty times before the path length stops it, so without the guard a repo with one
    such link reports one skill thirty times over instead of hanging loudly.
    """
    with tempfile.TemporaryDirectory() as base:
        repo = os.path.join(base, "repo")
        build(repo, {".agents/skills/pack/SKILL.md": skill(name="pack")})
        link(repo, ".agents/skills/pack/up", repo)
        _, items, _ = audit_at(repo, scope="canonical")
        paths = [e["path"] for e in items if e["kind"] == "skill"]
        assert paths.count(".agents/skills/pack/SKILL.md") == 1, paths
        assert len(paths) == 1, paths


@test
def context_engineering_is_located_under_agents_skills_too():
    """The operating-model half is found in the harness-agnostic root, not only .claude/.

    Step 1 of the audit says "do not reconstruct the operating model from memory", so a
    root the locator does not search turns an installed skill into a rubric-only audit.
    """
    with tempfile.TemporaryDirectory() as repo:
        build(repo, {".agents/skills/context-engineering/SKILL.md": skill(name="context-engineering")})
        hits = [h for h in ac.locate_context_engineering(repo) if h.startswith(repo)]
        assert len(hits) == 1, hits


@test
def context_engineering_installed_as_a_link_is_located_once():
    """The same install reached by two roots is one hit, and a link out of the repo is found."""
    with tempfile.TemporaryDirectory() as base:
        repo = os.path.join(base, "repo")
        build(repo, {".agents/skills/context-engineering/SKILL.md": skill(name="context-engineering")})
        link(repo, ".claude/skills/context-engineering",
             os.path.join(repo, ".agents", "skills", "context-engineering"))
        hits = [h for h in ac.locate_context_engineering(repo) if h.startswith(repo)]
        assert len(hits) == 1, hits

        elsewhere = os.path.join(base, "store", "context-engineering")
        build(os.path.join(base, "store"), {"context-engineering/SKILL.md": skill(name="context-engineering")})
        outside = os.path.join(base, "outside")
        link(outside, ".claude/skills/context-engineering", elsewhere)
        hits = [h for h in ac.locate_context_engineering(outside) if h.startswith(outside)]
        assert len(hits) == 1, "a skill reached only through a link is still the operating model"


@test
def scoping_does_not_change_findings_on_the_canonical_surface():
    files = {
        "skills/s/SKILL.md": skill(name="s", body="Run `scripts/gone.py`\n"),
        ".agents/skills/a/SKILL.md": skill(name="a", body="Run `scripts/gone.py`\n"),
        ".cursor/skills/junk/SKILL.md": skill(name="junk", desc="Does things."),
    }
    on_surface = lambda out: {
        (r["rule"], r["path"], r["line"]) for r in out.rows
        if r["path"].startswith(("skills/", ".agents/skills/"))
    }
    repo_rows = on_surface(audit(files, scope="repo")[0])
    canon_rows = on_surface(audit(files, scope="canonical")[0])
    assert repo_rows and repo_rows == canon_rows, (repo_rows, canon_rows)


@test
def a_passage_shared_only_with_the_sandbox_is_not_flagged_under_canonical_scope():
    shared = "the gate is failed closed and a blocked ticket never reaches execute under any circumstance"
    files = {
        ".claude/skills/tg/SKILL.md": skill(name="tg", body=shared + "\n"),
        ".cursor/skills/tg/SKILL.md": skill(name="tg", body=shared + "\n"),
    }
    assert "R8.2" in rules(audit(files, scope="repo")[0])
    assert "R8.2" not in rules(audit(files, scope="canonical")[0]), \
        "the only duplicate was the sandbox copy; canonical scope must be quiet"


@test
def excluded_files_are_grouped_and_counted_for_the_declaration():
    _, items, _ = audit({
        "skills/s/SKILL.md": skill(),
        "skills/s/evals/cases.json": CASES,
        ".cursor/skills/a/SKILL.md": skill(name="a"),
        ".cursor/skills/a/ref.md": "x\n",
        "docs/x.md": "x\n",
        "README.md": "# Repo\n",
    }, scope="canonical")
    groups = ac.group_excluded(items)
    assert groups[".cursor"] == 2, groups
    assert groups["docs"] == 1, groups
    assert groups[""] == 1, "a repo-root file groups under the empty key"
    assert "skills" not in groups, "the canonical surface is in scope, not excluded"


@test
def repo_scope_is_the_default_and_excludes_nothing():
    _, items, _ = audit({
        "skills/s/SKILL.md": skill(),
        ".cursor/skills/a/SKILL.md": skill(name="a"),
    })
    assert all(e["in_scope"] for e in items)
    assert ac.group_excluded(items) == {}


@test
def a_scope_that_found_nothing_is_an_error_not_a_clean_audit():
    """The false pass the ticket is about: 0 inventory rows, "~0 tokens", exit 0.

    A repo whose skills all live outside the chosen scope has to be told the audit looked
    and found nothing, and which directories it looked in.
    """
    with tempfile.TemporaryDirectory() as root:
        build(root, {
            "CLAUDE.md": "# Repo\n",
            "docs/x.md": "x\n",
            ".cursor/skills/junk/SKILL.md": skill(name="junk"),
        })
        code, out, err = cli(root, "--scope", "canonical")
        assert code != 0, f"an empty canonical scope must not exit clean: {code}, {out[-300:]}"
        seen = (err + out).lower()
        assert "found nothing" in seen, (err, out)
        printed = err + out
        for surface in ac.CANONICAL_SURFACE:
            assert surface in printed, f"the message must name every searched directory: {printed}"
        assert "Always-tier budget" not in out, \
            "a token estimate for an empty scope is the half of the old output that read as a pass"

        code, _, _ = cli(root, "--scope", "canonical", "--fail-on", "never")
        assert code != 0, "--fail-on never waives findings, not an audit that looked at nothing"

        code, out, _ = cli(root)
        assert code == 0, f"the same repo under repo scope has artifacts to audit: {out[-300:]}"

    with tempfile.TemporaryDirectory() as bare:
        code, _, _ = cli(bare)
        assert code != 0, "an empty repo is not a clean audit either"


@test
def a_canonical_scope_holding_no_skill_is_not_a_pass_either():
    """Files on the surface but no SKILL.md still means every skill check ran on nothing."""
    with tempfile.TemporaryDirectory() as root:
        build(root, {"skills/README.md": "# skills\n", ".claude/skills/notes.md": "# notes\n"})
        code, out, err = cli(root, "--scope", "canonical")
        assert code != 0, f"a surface with no skill on it exits clean today: {code}, {out[-300:]}"
        assert "no skill" in (err + out).lower(), (err, out)


@test
def exclude_drops_a_staging_area_from_the_checks_and_declares_it():
    """A vault keeps read-only staging areas and frozen archives the audit must not grade.

    Excluding them is only honest while the report says they were excluded: the whole point
    of the Scope section is that "not looked at" never prints as "checked and clean".
    """
    files = {
        "skills/s/SKILL.md": skill(name="s"),
        "skills/s/evals/cases.json": CASES,
        "thinking-mind/junk/SKILL.md": skill(name="Junk_Claude", desc="I can help you"),
        "tapestry/notes.md": "an orphan reference\n",
    }
    with tempfile.TemporaryDirectory() as root:
        build(root, files)
        code, out, _ = cli(root)
        assert code == 1, f"the staging area's own errors must be caught by default: {out[-300:]}"

        code, out, _ = cli(root, "--exclude", "thinking-mind", "--exclude", "tapestry")
        assert code == 0, (code, out[-300:])
        assert "thinking-mind" in out and "tapestry" in out, \
            "an exclusion must be declared in the report, never silent"
        _, items, _ = audit_at(root, excludes=("thinking-mind", "tapestry"))
        groups = ac.group_excluded(items, reason="exclude")
        assert groups == {"thinking-mind": 1, "tapestry": 1}, groups
        assert ac.group_excluded(items, reason="scope") == {}, \
            "the exclusion came from the flag, not from the scope"


@test
def two_skill_folders_sharing_one_file_are_two_skills():
    """Dedup keys on the folder, because the runtime lists one entry per folder.

    A second folder that links straight at another skill's SKILL.md is still a second name
    an agent sees, so it is audited and paid for twice. Deduping files instead let that
    folder vanish from the audit while the runner still counted it — the two halves
    disagreeing about how many skills a repo has is the defect this ticket is about.
    """
    desc = "Does a thing. Use when the user asks for a thing."
    with tempfile.TemporaryDirectory() as root:
        build(root, {"skills/one/SKILL.md": skill(name="one", desc=desc)})
        link(root, "skills/two/SKILL.md", os.path.join(root, "skills", "one", "SKILL.md"))
        _, items, always = audit_at(root, scope="canonical")
        assert sorted(e["path"] for e in items if e["kind"] == "skill") == \
            ["skills/one/SKILL.md", "skills/two/SKILL.md"], "both folders are skills"
        assert always == 2 * (len(desc) // ac.CHARS_PER_TOKEN), \
            f"two listed entries cost two descriptions, got {always}"


@test
def a_repo_scope_run_that_found_no_skill_says_so():
    """A tree with instruction files and no skill is a legitimate audit — of no skill.

    It exits clean because nothing broke, so the report has to state that no skill was
    found to check, or "0 error(s), 0 warning(s)" reads as a pass on skills.
    """
    with tempfile.TemporaryDirectory() as root:
        build(root, {"CLAUDE.md": "# Repo\n", "docs/x.md": "x\n"})
        code, out, _ = cli(root)
        assert code == 0, (code, out[-300:])
        assert "no skill" in out.lower(), out[-400:]
        for d in ("skills/", ".agents/skills/", ".qwen/skills/"):
            assert d in out, f"the report must name where it looked: {out[-400:]}"


@test
def an_exclude_that_matched_nothing_says_so():
    """A typo in --exclude must not be reported as a granted exclusion.

    The flag's contract is that a dropped area is declared rather than silently clean. A
    pattern that dropped nothing is the same false report pointing the other way, and the
    files it missed stay in the checks.
    """
    files = {
        "skills/s/SKILL.md": skill(name="s"),
        "skills/s/evals/cases.json": CASES,
        "staging/junk/SKILL.md": skill(name="Junk_Claude", desc="I can help you"),
    }
    with tempfile.TemporaryDirectory() as root:
        build(root, files)
        code, out, _ = cli(root, "--exclude", "thinking-mind")
        assert "matched nothing" in out, out[-500:]
        assert code == 1, f"the unmatched pattern must not have hidden the finding: {code}"


def main():
    failed = 0
    for fn in TESTS:
        try:
            fn()
            print(f"  ok   {fn.__name__}")
        except AssertionError as err:
            failed += 1
            print(f"  FAIL {fn.__name__}: {err}")
    print(f"\n{len(TESTS)} tests, {failed} failed")
    return 1 if failed else 0


def as_unittest(cls_name):
    """Expose every case in TESTS to `python3 -m unittest discover -s labs/evals`.

    unittest collects TestCase methods, not this module's list, so without this the full run
    imports the file and counts its cases as zero tests — green, and meaningless. The call
    must stay below the last `@test`: this snapshots TESTS at import, so a case defined after
    it is invisible to discover and nobody notices. `test_parity_with_module_list` is what
    makes that silent loss fail the run instead.
    """
    cls = type(cls_name, (unittest.TestCase,), {})
    for fn in TESTS:
        setattr(cls, "test_" + fn.__name__, lambda self, case=fn: case())

    def test_parity_with_module_list(self):
        exposed = {name[len("test_"):] for name in vars(cls) if name.startswith("test_")}
        self.assertEqual(exposed - {"parity_with_module_list"}, {fn.__name__ for fn in TESTS},
                         "a case in TESTS is missing from `unittest discover` — is it "
                         "defined below the as_unittest() call?")

    setattr(cls, "test_parity_with_module_list", test_parity_with_module_list)
    return cls


AuditContextCases = as_unittest("AuditContextCases")


if __name__ == "__main__":
    sys.exit(main())
