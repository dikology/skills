"""The shared external-behavior Gate: one matrix of cases run through each Agent adapter.

Every case drives only `scripts/retrospective.py` — the shared entrypoint — and asserts what a
user would see: the digest, the report, the warnings, the destination files and the
retrospective state. Nothing reaches inside a parser; what differs natively between Claude,
Qwen and Kimi lives in the three profiles below, so one case measures all three adapters
without pretending they are the same runtime.

Evidence is reported per adapter (`labs/evals/retro_gate.py`): a Qwen pass is never read as
proof of Kimi correctness.

Synthetic homes only. No real conversation, memory, credential, retrospective state or live
GitHub destination is read or written.
"""

import concurrent.futures
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone

ROOT = Path(__file__).resolve().parents[2]
CANDIDATE = ROOT / "labs" / "retrospective"
sys.path.insert(0, str(ROOT))

# The native record builders live with each adapter's fixture suite. Imported as modules, not
# names: unittest collects every TestCase reachable through `dir(module)`, and pulling those
# classes in here would run the adapter suites a second time.
from labs.evals import test_retrospective_claude as claude_fixtures
from labs.evals import test_retrospective_kimi as kimi_fixtures
from labs.evals import test_retrospective_qwen as qwen_fixtures

# Discovery cases use absolute paths outside the system temp roots: `is_temp_project` would
# otherwise skip every session in a Gate that builds its homes in a temporary directory.
PROJECT_A = "/work/gate-alpha"
PROJECT_B = "/work/gate-beta"

TITLE = "Synthetic gate session"
PROMPTS = (
    "summarise the synthetic session",
    "no, file it under travel instead",
    "run the drain script again",
    "thanks, commit it",
)
LEGACY_UUID = "123e4567-e89b-42d3-a456-426614174000"
GLOBAL_TEXT_LINE = "## Personal\n\nOnly because the human asked.\n"
GLOBAL_TEXT = "Only because the human asked."


def moment(day, hour=9, minute=0, second=0):
    """Epoch milliseconds for a UTC wall time, the unit Kimi's wire records carry."""
    stamp = datetime.fromisoformat(
        f"{day}T{hour:02d}:{minute:02d}:{second:02d}+00:00"
    ).replace(tzinfo=timezone.utc)
    return int(stamp.timestamp() * 1000)


def iso(day, hour=9, minute=0, second=0):
    return f"{day}T{hour:02d}:{minute:02d}:{second:02d}Z"


def days_ago(count):
    return (date.today() - timedelta(days=count)).isoformat()


def slug(path):
    """A lossy folder name for a project path, the way each runtime renders its own store."""
    return re.sub(r"[^A-Za-z0-9]+", "-", str(path or "")).strip("-") or "root"


class CrossToolProfile:
    """Rule behaviour shared by the two adapters whose own instruction file is not the generic one.

    Their native project file, the generic `AGENTS.md`, and the personal file differ, so the
    cross-tool Retro candidate and the directed global write are the same shape in each.
    """

    global_needs_direction = True
    third_rule_text = "Keep one approval step per report."

    def third_candidate(self, gate, session_ids):
        return {
            "type": "rule",
            "key": "rule:cross-tool-third",
            "project": str(gate.project),
            "scope": "cross_tool",
            "text": f"## Every tool\n\n{self.third_rule_text}\n",
            "session_ids": list(session_ids),
            "citations": [f"gate · {session_id}" for session_id in session_ids],
        }

    def assert_third_written(self, gate):
        gate.assertIn(
            self.third_rule_text, (gate.project / "AGENTS.md").read_text(encoding="utf-8")
        )

    def assert_recording_gap(self, gate, identity, session_id):
        # The runtime named this session, so identity is known; only the transcript is missing.
        gate.assertEqual(identity["status"], "available")
        gate.assertEqual(identity["session_id"], session_id)
        gate.assertEqual(identity["recording"], "absent")
        gate.assertNotIn("transcript_path", identity)


class ClaudeProfile:
    adapter = "claude"
    skill_folder = ".claude"
    # A project with no AGENTS.md takes the Claude-specific instruction file.
    native_rule_file = "CLAUDE.md"
    attribution_evidence = "recorded slash commands and Skill tool calls"
    # A Claude session carries its own insights facets and reflect-queue entries.
    signal_kwargs = {}
    optional_absent = ("insights facets", "claude-reflect queue")
    optional_present = ("outcome=synthetic_outcome", "claude-reflect queue (1, read-only)")
    global_needs_direction = False

    def __init__(self, gate):
        self.gate = gate
        self.gate_clock = 0
        self.projects = gate.home / ".claude" / "projects"

    def records(self, day, cwd, prompts=PROMPTS, title=True, skills=True, error=True):
        where = {"cwd": cwd or ""}
        tools = [("Bash", {"command": "ls"})]
        if skills:
            tools.append(("Skill", {"skill": "drain"}))
        records = [{"type": "ai-title", "aiTitle": TITLE}] if title else []
        for index, prompt in enumerate(prompts):
            records.append(claude_fixtures.user(prompt, iso(day, 9, index * 10), **where))
            if index:
                continue
            records.append(
                claude_fixtures.assistant(
                    iso(day, 9, 1), tools, skill="drain" if skills else None, **where
                )
            )
            if error:
                records.append(
                    claude_fixtures.tool_result(
                        iso(day, 9, 2), error=True, text="Exit code 1\nboom", **where
                    )
                )
            records.append(
                claude_fixtures.user("[Request interrupted by user]", iso(day, 9, 3), **where)
            )
        return records

    def write(self, session_id, records, *, slug="project"):
        folder = self.projects / slug
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{session_id}.jsonl"
        path.write_text(
            "\n".join(
                line if isinstance(line, str) else json.dumps(line) for line in records
            )
            + "\n",
            encoding="utf-8",
        )
        return path

    def session(self, session_id, *, day, cwd, **knobs):
        return self.write(session_id, self.records(day, cwd, **knobs), slug=slug(cwd))

    def plant(self, session_id, day, cwd):
        return self.write(session_id, self.records(day, cwd), slug="foreign")

    def foreign(self):
        return ("qwen", "kimi")

    def make_current(self, session_id):
        self.gate_clock += 1
        stamp = 1_800_000_000 + self.gate_clock
        for path in self.projects.glob(f"*/{session_id}.jsonl"):
            os.utime(path, (stamp, stamp))

    def detection_env(self):
        return {"CLAUDECODE": "1"}

    def identity_env(self, session_id):
        return {}

    def rule_target(self, project, scope=None):
        # Claude ignores a Rule scope: the originating project's shared instructions.
        generic = project / "AGENTS.md"
        return generic if generic.exists() else project / "CLAUDE.md"

    def project_skill(self, project, name):
        return project / ".claude" / "skills" / name / "SKILL.md"

    def upstream_skill(self, name):
        return self.gate.home / ".claude" / "plugins" / "managed" / name / "SKILL.md"

    def plant_optional_signal(self, session_id, day, cwd):
        transcript = next(iter(self.projects.glob(f"*/{session_id}.jsonl")))
        facets = self.gate.home / ".claude" / "usage-data" / "facets"
        facets.mkdir(parents=True, exist_ok=True)
        (facets / f"{session_id}.json").write_text(
            json.dumps({"outcome": "synthetic_outcome", "friction_detail": "wrong folder"}),
            encoding="utf-8",
        )
        (transcript.parent / "learnings-queue.json").write_text(
            json.dumps(
                [
                    {
                        "type": "auto",
                        "message": "use uv not pip",
                        "timestamp": iso(day, 10),
                        "project": cwd,
                    }
                ]
            ),
            encoding="utf-8",
        )

    def third_candidate(self, gate, session_ids):
        # Claude is the one adapter with a durable Memory destination.
        return {
            "type": "memory",
            "key": "memory:third",
            "project": str(gate.project),
            "name": "verify-contracts-third",
            "title": "Verify contracts",
            "description": "Contract tests need a cold cache.",
            "memory_type": "feedback",
            "text": "Run the contract tests with --no-cache after any schema change.",
            "why": "A cached schema hid a real failure.",
            "how_to_apply": "Add --no-cache to the contract command.",
            "session_ids": list(session_ids),
            "citations": [f"gate · {session_id}" for session_id in session_ids],
        }

    def assert_third_written(self, gate):
        written = [path for path in gate.home_tree() if path.endswith("verify-contracts-third.md")]
        gate.assertEqual(len(written), 1)
        gate.assertIn(
            "A cached schema hid a real failure.",
            (gate.home / written[0]).read_text(encoding="utf-8"),
        )

    def assert_recording_gap(self, gate, identity, session_id):
        # Claude exports no session environment: with no transcript written, identity is unknown
        # rather than guessed, so nothing may be attributed to this session.
        gate.assertEqual(identity["status"], "unavailable")
        gate.assertIsNone(identity["session_id"])

    def assert_global_landing(self, gate, before):
        # Claude ignores the scope: the Rule stays in the originating project, never a home file.
        placed = self.rule_target(gate.project)
        gate.assertIn(GLOBAL_TEXT, placed.read_text(encoding="utf-8"))
        gate.assertFalse((gate.home / ".claude" / "CLAUDE.md").exists())
        gate.assertEqual(gate.home_tree(), before)
        shared = gate.project / "AGENTS.md"
        if shared.exists():
            gate.assertNotIn(GLOBAL_TEXT, shared.read_text(encoding="utf-8"))


class QwenProfile(CrossToolProfile):
    adapter = "qwen"
    skill_folder = ".qwen"
    native_rule_file = "QWEN.md"
    attribution_evidence = "recorded slash commands and Skill tool calls"
    # Qwen's optional signals are the slash commands and Skill calls a run recorded.
    signal_kwargs = {"skills": False}
    optional_absent = ("- slash commands:", "skills: drain, domain-modeling")
    optional_present = ("- slash commands: /drain now", "skills: drain, domain-modeling")

    def __init__(self, gate):
        self.gate = gate
        self.projects = gate.home / ".qwen" / "projects"

    def records(self, day, cwd, prompts=PROMPTS, title=True, skills=True, error=True):
        where = {"cwd": cwd or ""}
        records = [
            qwen_fixtures.injected(
                "<memory-tree>not a human prompt</memory-tree>", iso(day, 8, 59), **where
            )
        ]
        calls = [("run_shell_command", {"command": "ls"})]
        if skills:
            calls.append(("skill", {"skill": "domain-modeling"}))
        for index, prompt in enumerate(prompts):
            if index == 0 and skills:
                records.append(qwen_fixtures.slash("/drain now", iso(day, 9, 0), **where))
            records.append(qwen_fixtures.human(prompt, iso(day, 9, index * 10, 1), **where))
            if index:
                continue
            records.append(qwen_fixtures.assistant(iso(day, 9, 2), calls, **where))
            if error:
                records.append(
                    qwen_fixtures.tool_result(
                        iso(day, 9, 3),
                        status="error",
                        error="Command failed with exit code 1",
                        error_type="shell_execute_error",
                        **where,
                    )
                )
            records.append(
                qwen_fixtures.tool_result(
                    iso(day, 9, 4), status="cancelled", execution="cancelled", **where
                )
            )
            if title:
                records.append(qwen_fixtures.custom_title(TITLE, iso(day, 9, 5), **where))
            records.append(qwen_fixtures.injected("an injected prompt", iso(day, 9, 6), **where))
        return records

    def write(self, session_id, records, *, slug="-work-gate-alpha", title=None):
        folder = self.projects / slug / "chats"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{session_id}.jsonl"
        lines = []
        for record in records:
            if isinstance(record, str):
                lines.append(record)
            else:
                lines.append(
                    json.dumps({**record, "sessionId": session_id, "uuid": f"u{len(lines)}"})
                )
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        if title is not None:
            (folder / f"{session_id}.title.json").write_text(json.dumps(title), encoding="utf-8")
        return path

    def session(self, session_id, *, day, cwd, **knobs):
        return self.write(session_id, self.records(day, cwd, **knobs), slug="-" + slug(cwd))

    def plant(self, session_id, day, cwd):
        return self.write(session_id, self.records(day, cwd), slug="-work-foreign")

    def foreign(self):
        return ("claude", "kimi")

    def make_current(self, session_id):
        return None

    def detection_env(self):
        return {"QWEN_CODE": "1"}

    def identity_env(self, session_id):
        return {"QWEN_CODE_SESSION_ID": session_id}

    def rule_target(self, project, scope="project"):
        if scope == "project":
            return project / "QWEN.md"
        if scope == "cross_tool":
            return project / "AGENTS.md"
        return self.gate.home / ".qwen" / "QWEN.md"

    def project_skill(self, project, name):
        return project / ".qwen" / "skills" / name / "SKILL.md"

    def upstream_skill(self, name):
        return self.gate.home / ".qwen" / "plugins" / "managed" / name / "SKILL.md"

    def plant_optional_signal(self, session_id, day, cwd):
        self.write(session_id, self.records(day, cwd, skills=True), slug="-" + slug(cwd))

    def assert_global_landing(self, gate, before):
        placed = gate.home / ".qwen" / "QWEN.md"
        gate.assertIn(GLOBAL_TEXT, placed.read_text(encoding="utf-8"))
        gate.assertEqual(len(gate.home_tree()), len(before) + 1)
        for name in ("QWEN.md", "AGENTS.md", "CLAUDE.md"):
            project_file = gate.project / name
            if project_file.exists():
                gate.assertNotIn(GLOBAL_TEXT, project_file.read_text(encoding="utf-8"))


class KimiProfile(CrossToolProfile):
    adapter = "kimi"
    skill_folder = ".kimi-code"
    native_rule_file = ".kimi-code/AGENTS.md"
    attribution_evidence = "native skill.activated events and activation origins"
    # Kimi's Skill evidence comes from native skill.activated events.
    signal_kwargs = {"skills": False}
    optional_absent = ("skills: drain",)
    optional_present = ("skills: drain",)
    workspace = "wd_gate_workspace"

    def __init__(self, gate):
        self.gate = gate
        self.kimi_home = gate.home / ".kimi-code"

    def records(self, day, cwd, prompts=PROMPTS, title=True, skills=True, error=True):
        records = [
            {"type": "metadata", "protocol_version": "1.5", "created_at": moment(day)},
            {"type": "future.event", "future": {"unknown": True}, "time": moment(day, 8, 59)},
        ]
        calls = [{"id": "call-1", "name": "Bash", "arguments": '{"command":"ls"}'}]
        for index, prompt in enumerate(prompts):
            records.append(kimi_fixtures.prompt(prompt, moment(day, 9, index * 10)))
            if index:
                continue
            records.append(kimi_fixtures.message("assistant", moment(day, 9, 1), "synthetic answer"))
            records.append(
                kimi_fixtures.message("assistant", moment(day, 9, 2), "synthetic tool use", toolCalls=calls)
            )
            if skills:
                records.append(
                    {
                        "type": "skill.activated",
                        "skillName": "drain",
                        "activationId": "activation-1",
                        "trigger": "user-slash",
                        "time": moment(day, 9, 3),
                    }
                )
            if error:
                records.append(
                    kimi_fixtures.message(
                        "tool", moment(day, 9, 4), "synthetic failure", isError=True, toolCallId="call-1"
                    )
                )
            records.append(
                kimi_fixtures.prompt(
                    "an injected task prompt", moment(day, 9, 5), kind="task", taskId="task-1"
                )
            )
            records.append(
                kimi_fixtures.prompt("skill body, not human input", moment(day, 9, 6), kind="skill_activation")
            )
            records.append({"type": "turn.ended", "reason": "cancelled", "time": moment(day, 9, 7)})
        return records

    def write(self, session_id, records, *, workspace=None, cwd=None, indexed=True, state=True):
        directory = self.kimi_home / "sessions" / (workspace or self.workspace) / session_id
        wire = directory / "agents" / "main" / "wire.jsonl"
        wire.parent.mkdir(parents=True, exist_ok=True)
        wire.write_text(
            "\n".join(
                line if isinstance(line, str) else json.dumps(line) for line in records
            )
            + "\n",
            encoding="utf-8",
        )
        if state:
            (directory / "state.json").write_text(
                json.dumps(
                    {
                        "createdAt": iso(days_ago(6), 9),
                        "updatedAt": iso(days_ago(6), 10),
                        "title": TITLE,
                        "cwd": cwd,
                    }
                ),
                encoding="utf-8",
            )
        if indexed and cwd:
            with (self.kimi_home / "session_index.jsonl").open("a", encoding="utf-8") as index:
                index.write(
                    json.dumps(
                        {
                            "sessionId": session_id,
                            "sessionDir": str(directory),
                            "workDir": cwd,
                        }
                    )
                    + "\n"
                )
        return wire

    def session(self, session_id, *, day, cwd, workspace=None, **knobs):
        kimi_knobs = {name: knobs.pop(name) for name in ("indexed", "state") if name in knobs}
        return self.write(
            session_id,
            self.records(day, cwd, **knobs),
            workspace=workspace or "wd_" + slug(cwd),
            cwd=cwd,
            **kimi_knobs,
        )

    def plant(self, session_id, day, cwd):
        return self.write(session_id, self.records(day, cwd), workspace="wd_foreign", cwd=cwd)

    def foreign(self):
        return ("claude", "qwen")

    def make_current(self, session_id):
        return None

    def detection_env(self):
        return {"KIMI_CODE_SESSION_ID": "gate-detected-session"}

    def identity_env(self, session_id):
        return {
            "KIMI_CODE_SESSION_ID": session_id,
            "KIMI_CODE_WORKSPACE_ID": self.workspace,
        }

    def rule_target(self, project, scope="project"):
        if scope == "project":
            return project / ".kimi-code" / "AGENTS.md"
        if scope == "cross_tool":
            return project / "AGENTS.md"
        return self.gate.home / ".kimi-code" / "AGENTS.md"

    def project_skill(self, project, name):
        return project / ".kimi-code" / "skills" / name / "SKILL.md"

    def upstream_skill(self, name):
        return self.gate.home / ".kimi-code" / "plugins" / "managed" / name / "SKILL.md"

    def plant_optional_signal(self, session_id, day, cwd):
        self.write(
            session_id,
            self.records(day, cwd, skills=True),
            workspace="wd_" + slug(cwd),
            cwd=cwd,
            indexed=False,
        )

    def assert_global_landing(self, gate, before):
        placed = gate.home / ".kimi-code" / "AGENTS.md"
        gate.assertIn(GLOBAL_TEXT, placed.read_text(encoding="utf-8"))
        gate.assertEqual(len(gate.home_tree()), len(before) + 1)
        for name in ("AGENTS.md", "CLAUDE.md", "QWEN.md"):
            project_file = gate.project / name
            if project_file.exists():
                gate.assertNotIn(GLOBAL_TEXT, project_file.read_text(encoding="utf-8"))


PROFILES = {
    "claude": ClaudeProfile,
    "qwen": QwenProfile,
    "kimi": KimiProfile,
}


class BehaviorGate:
    """One external-behavior matrix, instantiated per Agent adapter."""

    adapter = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        # Resolved: macOS reports /var through a symlink, and the entrypoint stores cwd() resolved.
        self.root = Path(temp.name).resolve()
        self.home = self.root / "home"
        self.home.mkdir()
        self.state = self.root / "state"
        self.project = self.root / "originating-project"
        self.project.mkdir()
        self.other = self.root / "review-running-elsewhere"
        self.other.mkdir()
        self.shared = self.root / "shared-instructions-project"
        self.shared.mkdir()
        (self.shared / "AGENTS.md").write_text("# Shared instructions\n", encoding="utf-8")
        self.profile = PROFILES[self.adapter](self)
        self.install = self.home / self.profile.skill_folder / "skills" / "retrospective"
        self.install.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(CANDIDATE, self.install)
        self.entrypoint = self.install / "scripts" / "retrospective.py"

    # --- shared entrypoint -------------------------------------------------------------

    def run_cli(self, *args, env=None, cwd=None):
        # Built from scratch: no runtime variable of the host session reaches a Gate case.
        clean_env = {
            "HOME": str(self.home),
            "PATH": os.environ.get("PATH", ""),
            "RETROSPECTIVE_STATE_DIR": str(self.state),
        }
        if env:
            clean_env.update(env)
        return subprocess.run(
            [sys.executable, str(self.entrypoint), *args],
            cwd=str(cwd or self.root),
            env=clean_env,
            text=True,
            capture_output=True,
            check=False,
        )

    def cli(self, *args, env=None, cwd=None):
        result = self.run_cli(*args, env=env, cwd=cwd)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def caps(self):
        return self.called("capabilities")

    def call(self, operation, *args, env=None, cwd=None):
        return self.run_cli(operation, "--adapter", self.adapter, *args, env=env, cwd=cwd)

    def called(self, operation, *args, env=None, cwd=None):
        result = self.call(operation, *args, env=env, cwd=cwd)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def digest(self, *args, env=None):
        return self.call("digest", *args, env=env)

    def prepare(self, *candidates, env=None, cwd=None):
        args = []
        for candidate in candidates:
            args.extend(["--retro-candidate", json.dumps(candidate)])
        return self.called("prepare", *args, env=env, cwd=cwd)["retro_candidates"]

    def execute(self, approval, candidates, session_ids=(), note_ids=(), env=None, cwd=None):
        args = ["--approval", approval]
        for candidate in candidates:
            args.extend(["--retro-candidate", json.dumps(candidate)])
        for session_id in session_ids:
            args.extend(["--session-id", session_id])
        for note_id in note_ids:
            args.extend(["--note-id", note_id])
        return self.called("execute", *args, env=env, cwd=cwd)

    # --- native fixtures ---------------------------------------------------------------

    def session(self, session_id, *, day=None, cwd=PROJECT_A, **knobs):
        return self.profile.session(
            session_id, day=day or date.today().isoformat(), cwd=cwd, **knobs
        )

    def rule_candidate(self, key="rule:verify-contracts", **extra):
        candidate = {
            "type": "rule",
            "key": key,
            "project": str(self.project),
            "text": "## Contract verification\n\nRun the contract tests without cache.\n",
        }
        candidate.update(extra)
        return candidate

    def insights(self, session_ids):
        args = []
        for index in range(4):
            args.extend(
                [
                    "--insight",
                    json.dumps(
                        {
                            "text": f"Synthetic gate Insight {index}",
                            "session_ids": list(session_ids),
                            "citations": [f"gate · {session_id}" for session_id in session_ids],
                        }
                    ),
                ]
            )
        return args

    def report(self, candidates, session_ids, note_ids=()):
        args = self.insights(session_ids)
        for session_id in session_ids:
            args.extend(["--digest-session-id", session_id])
        for note_id in note_ids:
            args.extend(["--digest-note-id", note_id])
        for candidate in candidates:
            args.extend(["--retro-candidate", json.dumps(candidate)])
        return self.called("report", *args)

    def fake_github(self, issue_url="https://github.com/example/gate/issues/99"):
        """A `gh` that only ever logs, so no Gate case can reach a live repository."""
        binary = self.root / "fake-bin"
        binary.mkdir(parents=True, exist_ok=True)
        git_log = self.root / "git.log"
        gh_log = self.root / "gh.log"
        git = binary / "git"
        git.write_text(
            "#!/bin/bash\nprintf '%s\\n' \"$*\" >> \"$FAKE_GIT_LOG\"\n"
            "printf '%s\\n' 'https://github.com/example/gate.git'\n",
            encoding="utf-8",
        )
        gh = binary / "gh"
        gh.write_text(
            f"#!{sys.executable}\nimport json, os, sys\n"
            "with open(os.environ['FAKE_GH_LOG'], 'a', encoding='utf-8') as log:\n"
            "    log.write(json.dumps(sys.argv[1:]) + '\\n')\n"
            "if sys.argv[1] == 'label': print(json.dumps([{'name': 'needs-triage'}]))\n"
            f"elif sys.argv[1] == 'issue': print({issue_url!r})\n",
            encoding="utf-8",
        )
        git.chmod(0o755)
        gh.chmod(0o755)
        return {
            "PATH": str(binary),
            "FAKE_GIT_LOG": str(git_log),
            "FAKE_GH_LOG": str(gh_log),
        }, gh_log

    # --- modes, windows and modifiers --------------------------------------------------

    def test_note_is_filed_under_the_native_identity(self):
        self.session("gate-note-0001")
        result = self.call(
            "note",
            "--text",
            "Contract tests must run without cache.",
            "--context",
            "The run re-executed a cached schema and hid the failure.",
            "--approve",
            env=self.profile.identity_env("gate-note-0001"),
            cwd=self.project,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = json.loads(result.stdout)["note"]
        self.assertEqual(saved["adapter"], self.adapter)
        self.assertEqual(saved["project"], str(self.project))
        record = json.loads((self.state / "inbox.jsonl").read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(record, saved)
        self.assertIn("Contract tests must run without cache.", self.digest("--window", "today").stdout)

    def test_note_survives_unavailable_identity_and_empty_text_is_rejected(self):
        filed = self.call(
            "note",
            "--text",
            "Keep the rollout reversible.",
            "--context",
            "No native current-session lookup answered.",
            "--approve",
        )
        self.assertEqual(filed.returncode, 0, filed.stderr)
        note = json.loads(filed.stdout)["note"]
        self.assertIsNone(note["session_id"])

        proposed = self.call(
            "note",
            "--text",
            "Drafted by the agent, not approved.",
            "--context",
            "A proposal is not a filing.",
        )
        self.assertEqual(proposed.returncode, 0, proposed.stderr)
        self.assertEqual(json.loads(proposed.stdout)["status"], "approval_required")
        self.assertEqual(len((self.state / "inbox.jsonl").read_text(encoding="utf-8").splitlines()), 1)

        empty = self.call("note", "--text", "   ", "--context", "Empty.", "--approve")
        self.assertNotEqual(empty.returncode, 0)
        self.assertEqual(len((self.state / "inbox.jsonl").read_text(encoding="utf-8").splitlines()), 1)

    def test_current_conversation_mode_reads_only_its_own_notes(self):
        self.session("gate-current-0001")
        self.session("gate-current-0002")
        for session_id in ("gate-current-0001", "gate-current-0002"):
            self.profile.make_current(session_id)
            filed = self.call(
                "note",
                "--text",
                f"Note filed in {session_id}.",
                "--context",
                "Current-conversation mode must not read another session's note.",
                "--approve",
                env=self.profile.identity_env(session_id),
            )
            self.assertEqual(filed.returncode, 0, filed.stderr)
            identity_result = self.call("current-session", env=self.profile.identity_env(session_id))
            self.assertEqual(identity_result.returncode, 0, identity_result.stderr)
            identity = json.loads(identity_result.stdout)
            self.assertEqual(identity["adapter"], self.adapter)
            self.assertEqual(identity["session_id"], session_id)
            self.assertEqual(identity["status"], "available")

        self.profile.make_current("gate-current-0001")
        notes = self.cli("notes", "--session-id", "gate-current-0001")["notes"]
        self.assertEqual([note["text"] for note in notes], ["Note filed in gate-current-0001."])

        full = self.digest("--session", "gate-current-0001")
        self.assertEqual(full.returncode, 0, full.stderr)
        self.assertIn("session-id: gate-current-0001", full.stdout)
        self.assertIn(PROMPTS[3], full.stdout)
        self.assertNotIn("session-id: gate-current-0002", full.stdout)

    def test_multi_session_digest_defaults_to_the_fourteen_day_window(self):
        start, end = date.today() - timedelta(days=13), date.today()
        self.session("gate-window-oldest", day=days_ago(13))
        self.session("gate-window-outside", day=days_ago(20))

        result = self.digest()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"# Retro digest — {start} → {end}", result.stdout)
        self.assertIn("session-id: gate-window-oldest", result.stdout)
        self.assertNotIn("session-id: gate-window-outside", result.stdout)

    def test_every_retro_window_selects_the_documented_range(self):
        today = date.today()
        self.session("gate-window-today")
        self.session("gate-window-week", day=days_ago(3))
        self.session("gate-window-old", day="2026-10-12")
        cases = {
            "today": ((today, today), {"gate-window-today"}),
            "yesterday": (((today - timedelta(days=1)),) * 2, set()),
            "week": ((today - timedelta(days=6), today), {"gate-window-today", "gate-window-week"}),
            "7d": ((today - timedelta(days=6), today), {"gate-window-today", "gate-window-week"}),
            "14d": ((today - timedelta(days=13), today), {"gate-window-today", "gate-window-week"}),
            "2026-10-12": (((date(2026, 10, 12),) * 2), {"gate-window-old"}),
        }

        for window, ((start, end), present) in cases.items():
            with self.subTest(window=window):
                result = self.digest("--window", window)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"# Retro digest — {start} → {end}", result.stdout)
                self.assertEqual(self.digest_sessions(result.stdout), present)

        rejected = self.digest("--window", "fortnight")
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("Unknown window 'fortnight'", rejected.stderr)

    def digest_sessions(self, output):
        return set(re.findall(r"^- session-id: (.+)$", output, re.MULTILINE))

    def strip_times(self, path):
        """Drop every timestamp field a record may carry, leaving the rest intact."""
        lines = []
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                lines.append(line)
                continue
            if isinstance(record, dict):
                for field in ("timestamp", "time", "created_at", "createdAt", "updatedAt"):
                    record.pop(field, None)
                lines.append(json.dumps(record))
            else:
                lines.append(line)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def append_lines(self, path, lines):
        with path.open("a", encoding="utf-8") as stream:
            stream.write("".join(line + "\n" for line in lines))
        return path

    # --- required fields, malformed input, unknown records -------------------------------

    def test_required_field_validation_excludes_and_warns(self):
        self.strip_times(self.session("gate-untimed-0001"))
        self.session("gate-too-short", prompts=PROMPTS[:2])
        self.session("gate-no-project", cwd=None)

        result = self.digest("--window", "today", "--include-temp")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("gate-untimed", result.stderr)
        self.assertIn("timestamps are required", result.stderr)
        self.assertNotIn("session-id: gate-untimed-0001", result.stdout)
        self.assertIn("gate-too-short", result.stderr)
        self.assertIn("ordered human prompts are required", result.stderr)
        self.assertNotIn("session-id: gate-too-short", result.stdout)
        self.assertIn("originating project unavailable; project-bound writes are blocked", result.stderr)
        self.assertIn("session-id: gate-no-project", result.stdout)

    def test_malformed_records_and_files_warn_without_hiding_the_session(self):
        damaged = self.session("gate-damaged-0001")
        self.append_lines(damaged, ["{broken json", "[]", '"a bare string"'])
        unreadable = self.session("gate-unreadable-0001")
        unreadable.unlink()
        unreadable.mkdir()

        result = self.digest("--window", "today")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("malformed JSON", result.stderr)
        self.assertIn("non-object", result.stderr)
        self.assertIn("session-id: gate-damaged-0001", result.stdout)
        self.assertIn("skipped", result.stderr)
        self.assertIn("gate-unreadable-0001", result.stderr)
        self.assertIn("1 sessions across 1 projects", result.stdout)

    def test_unknown_fields_and_events_are_tolerated(self):
        day = date.today().isoformat()
        path = self.session("gate-unknown-0001")
        self.append_lines(
            path,
            [
                json.dumps(
                    {
                        "type": "not.invented.yet",
                        "timestamp": iso(day, 9, 9),
                        "time": moment(day, 9, 9),
                        "future": {"nested": [1, 2], "unknown": True},
                    }
                ),
                json.dumps({"unexpected_field": "no type at all", "timestamp": iso(day, 9, 9, 30)}),
            ],
        )

        result = self.digest("--window", "today", "--session", "gate-unknown-0001")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("session-id: gate-unknown-0001", result.stdout)
        self.assertIn(PROMPTS[3], result.stdout)
        self.assertNotIn("not.invented.yet", result.stderr)

    def test_optional_signals_appear_only_where_evidence_exists(self):
        self.session("gate-signal-0001", **self.profile.signal_kwargs)
        bare = self.digest("--window", "today")
        self.assertEqual(bare.returncode, 0, bare.stderr)
        for marker in self.profile.optional_absent:
            self.assertNotIn(marker, bare.stdout)

        self.profile.plant_optional_signal(
            "gate-signal-0001", date.today().isoformat(), PROJECT_A
        )
        shown = self.digest("--window", "today")
        self.assertEqual(shown.returncode, 0, shown.stderr)
        for marker in self.profile.optional_present:
            self.assertIn(marker, shown.stdout)

    def test_incomplete_skill_attribution_is_disclosed_not_proved(self):
        capabilities = self.caps()
        self.assertIn("skill_attribution", capabilities["signals"])
        refused = capabilities["unsupported_destinations"]
        self.assertEqual(set(capabilities["destinations"]) & set(refused), set())
        self.assertEqual(
            set(capabilities["destinations"]) | set(refused),
            {"retro_inbox", "memory", "rule", "skill_edit", "issue"},
        )
        disclosures = " ".join(capabilities["disclosures"]).lower()
        for destination in refused:
            self.assertIn(destination, disclosures)
        self.assertIn("skill", disclosures)
        self.assertTrue(capabilities["rule_destinations"].get("project"))

        self.session("gate-silent-0001", skills=False)
        self.session("gate-skilled-0002")
        result = self.digest("--window", "today")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("session-id: gate-silent-0001", result.stdout)
        self.assertEqual(result.stdout.count("skills: none recorded"), 1)
        self.assertIn("skills: none recorded; attribution is partial", result.stdout)
        self.assertIn("not proof that no Skill was used", result.stdout)

        # The disclosure names this adapter's own evidence, in both of its shapes, and never
        # speaks another runtime's mechanism (ADR-0003).
        self.assertIn(self.profile.attribution_evidence, result.stdout)
        skilled = next(
            line for line in result.stdout.splitlines() if line.startswith("- skills: drain")
        )
        self.assertIn(f"(partial: {self.profile.attribution_evidence} only)", skilled)

    # --- shared state, suppression, legacy compatibility ---------------------------------

    def test_reviewed_sessions_inform_insights_but_are_suppressed(self):
        self.session("gate-reviewed-0001")
        self.session("gate-fresh-0002")
        marked = self.call("reviewed", "--session-id", "gate-reviewed-0001")
        self.assertEqual(marked.returncode, 0, marked.stderr)
        checked = self.call("reviewed", "--session-id", "gate-reviewed-0001", "--check")
        self.assertTrue(json.loads(checked.stdout)["sessions"][0]["reviewed"])

        digest = self.digest("--window", "today")
        self.assertIn("1 already reviewed", digest.stdout)

        stale = self.rule_candidate(
            key="rule:from-a-reviewed-session",
            session_ids=["gate-reviewed-0001"],
            citations=["gate · gate-reviewed-0001"],
        )
        fresh = self.rule_candidate(
            key="rule:from-a-fresh-session",
            session_ids=["gate-fresh-0002"],
            citations=["gate · gate-fresh-0002"],
        )
        prepared = self.prepare(stale, fresh)
        report = self.report(prepared, ["gate-reviewed-0001", "gate-fresh-0002"])

        self.assertEqual(
            [candidate["key"] for candidate in report["retro_candidates"]],
            ["rule:from-a-fresh-session"],
        )
        self.assertEqual(
            report["suppressed"],
            [{"key": "rule:from-a-reviewed-session", "reason": "reviewed sessions inform Insights only"}],
        )
        self.assertIn("Synthetic gate Insight 0", report["report"])

    def test_a_candidate_declined_under_another_adapter_stays_declined(self):
        key = "rule:shared-declined-never-again"
        for other in (name for name in PROFILES if name != self.adapter):
            declined = self.run_cli(
                "declined", "--adapter", other, "--retro-candidate", key
            )
            self.assertEqual(declined.returncode, 0, declined.stderr)

        self.session("gate-decline-0001")
        self.session("gate-decline-0002")
        prepared = self.prepare(
            self.rule_candidate(
                key=key,
                session_ids=["gate-decline-0001"],
                citations=["gate · gate-decline-0001"],
            )
        )
        report = self.report(prepared, ["gate-decline-0001", "gate-decline-0002"])

        self.assertEqual(report["retro_candidates"], [])
        self.assertEqual(report["suppressed"], [{"key": key, "reason": "declined before"}])
        self.assertIn(key, self.digest("--window", "today").stdout)
        self.assertEqual((self.state / "declined.txt").read_text(encoding="utf-8").splitlines(), [key])

    def test_the_inbox_is_shared_by_every_adapter(self):
        for adapter in PROFILES:
            filed = self.run_cli(
                "note",
                "--adapter",
                adapter,
                "--text",
                f"Note filed by {adapter}.",
                "--context",
                "The shared Retro inbox holds every adapter's notes.",
                "--approve",
            )
            self.assertEqual(filed.returncode, 0, filed.stderr)
            self.assertEqual(json.loads(filed.stdout)["note"]["adapter"], adapter)

        result = self.digest("--window", "today")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("## Retro notes (3)", result.stdout)
        for adapter in PROFILES:
            self.assertIn(f"Note filed by {adapter}.", result.stdout)

        listed = self.cli("notes")["notes"]
        self.assertEqual(len(listed), 3)

    def test_handled_notes_are_cleared_whether_selected_or_not(self):
        self.session("gate-notes-0001")
        self.session("gate-notes-0002")
        ids = []
        for text in ("selected note", "unselected note"):
            filed = self.call(
                "note",
                "--text",
                f"{text.capitalize()}: keep the migration reversible.",
                "--context",
                "A handled note is cleared whatever the human chose.",
                "--approve",
            )
            ids.append(json.loads(filed.stdout)["note"]["id"])
        selected = self.prepare(
            self.rule_candidate(
                key="rule:from-note",
                text="## From the note\n\nKeep the rollout reversible.\n",
                note_ids=[ids[0]],
                citations=[ids[0]],
            )
        )
        unselected = self.prepare(
            self.rule_candidate(
                key="rule:unselected-note",
                text="## Never written\n\nThis candidate stays declined.\n",
                note_ids=[ids[1]],
                citations=[ids[1]],
            )
        )
        report = self.report(selected + unselected, ["gate-notes-0001", "gate-notes-0002"], ids)

        executed = self.execute(
            "1",
            report["retro_candidates"],
            session_ids=["gate-notes-0001", "gate-notes-0002"],
            note_ids=ids,
        )

        self.assertEqual([action["status"] for action in executed["actions"]], ["saved"])
        self.assertEqual(sorted(executed["bookkeeping"]["notes"]["cleared"]), sorted(ids))
        self.assertEqual(self.cli("notes")["notes"], [])
        self.assertIn("rule:unselected-note", (self.state / "declined.txt").read_text(encoding="utf-8"))
        reviewed = (self.state / "reviewed.txt").read_text(encoding="utf-8").splitlines()
        self.assertIn(f"{self.adapter}:gate-notes-0001", reviewed)
        self.assertIn(f"{self.adapter}:gate-notes-0002", reviewed)

    def test_legacy_state_is_read_without_rewriting_the_ledger(self):
        self.state.mkdir(parents=True, exist_ok=True)
        ledger = self.state / "reviewed.txt"
        original = f"{LEGACY_UUID}\n# a hand-edited line about an old review\n"
        ledger.write_text(original, encoding="utf-8")

        checked = self.call("reviewed", "--session-id", LEGACY_UUID, "--check")
        self.assertEqual(
            json.loads(checked.stdout)["sessions"][0]["reviewed"], self.adapter == "claude"
        )
        self.assertEqual(ledger.read_text(encoding="utf-8"), original)

        self.session("gate-opaque-0001")
        opaque = "native/session:with-a-complete-opaque-id-123456789"
        result = self.call("reviewed", "--session-id", opaque)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(ledger.read_text(encoding="utf-8").splitlines(), [LEGACY_UUID, "# a hand-edited line about an old review", f"{self.adapter}:{opaque}"])

    def test_project_filter_scopes_sessions_and_notes(self):
        self.session("gate-project-a", cwd=PROJECT_A)
        self.session("gate-project-b", cwd=PROJECT_B)
        self.state.mkdir(parents=True, exist_ok=True)
        notes = [
            {"id": "note-a", "project": PROJECT_A, "session_id": "gate-project-a",
             "text": "alpha project note", "context": "synthetic",
             "created_at": f"{date.today().isoformat()}T10:00:00+00:00"},
            {"id": "note-b", "project": PROJECT_B, "session_id": "gate-project-b",
             "text": "beta project note", "context": "synthetic",
             "created_at": f"{date.today().isoformat()}T10:00:00+00:00"},
        ]
        (self.state / "inbox.jsonl").write_text(
            "\n".join(json.dumps(note) for note in notes) + "\n", encoding="utf-8"
        )

        unfiltered = self.digest("--window", "today")
        self.assertIn("session-id: gate-project-a", unfiltered.stdout)
        self.assertIn("session-id: gate-project-b", unfiltered.stdout)

        filtered = self.digest("--window", "today", "--project", "gate-beta")
        self.assertEqual(filtered.returncode, 0, filtered.stderr)
        self.assertIn("session-id: gate-project-b", filtered.stdout)
        self.assertNotIn("session-id: gate-project-a", filtered.stdout)
        self.assertIn("beta project note", filtered.stdout)
        self.assertNotIn("alpha project note", filtered.stdout)

        none = self.digest("--window", "today", "--project", "gate-absent")
        self.assertIn("0 sessions across 0 projects", none.stdout)

    def test_language_modifier_localizes_insights_and_keeps_destinations(self):
        self.session("gate-language-0001")
        self.session("gate-language-0002")
        for language in ("zh", "ru"):
            with self.subTest(lang=language):
                result = self.digest("--window", "today", "--lang", language)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(
                    f"Insight language: {language}; Retro candidate language: destination",
                    result.stdout,
                )

        plain = self.digest("--window", "today")
        self.assertNotIn("Insight language:", plain.stdout)

        # Localization is for Insights only: the exact write text keeps its destination's language.
        prepared = self.prepare(
            self.rule_candidate(
                session_ids=["gate-language-0001"], citations=["gate · gate-language-0001"]
            )
        )[0]
        report = self.report([prepared], ["gate-language-0001", "gate-language-0002"])
        self.assertIn(
            prepared["text"].replace("\n", "\n   "), report["report"]
        )
        self.assertIn("Rule →", report["report"])

    def test_temporary_projects_are_skipped_unless_requested(self):
        temp_project = Path(tempfile.gettempdir()) / "retrospective-gate-temp"
        self.session("gate-temp-0001", cwd=str(temp_project))
        self.session("gate-keep-0001", cwd=PROJECT_A)

        skipped = self.digest("--window", "today")
        self.assertEqual(skipped.returncode, 0, skipped.stderr)
        self.assertNotIn("session-id: gate-temp-0001", skipped.stdout)
        self.assertIn("session-id: gate-keep-0001", skipped.stdout)

        included = self.digest("--window", "today", "--include-temp")
        self.assertIn("session-id: gate-temp-0001", included.stdout)

    # --- adapter selection and data availability ---------------------------------------

    def test_runtime_environment_selects_the_adapter(self):
        result = self.run_cli("capabilities", env=self.profile.detection_env())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["adapter"], self.adapter)

    def test_explicit_selection_overrides_the_detected_runtime(self):
        for foreign in self.profile.foreign():
            self.plant_decoy(foreign)
        self.session("gate-selected-0001")

        result = self.run_cli(
            "capabilities",
            "--adapter",
            self.adapter,
            env={"RETROSPECTIVE_RUNTIME": "unknown"},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["adapter"], self.adapter)

        digest = self.digest("--window", "today")
        self.assertEqual(digest.returncode, 0, digest.stderr)
        self.assertIn("session-id: gate-selected-0001", digest.stdout)
        self.assertNotIn("gate-foreign-decoy", digest.stdout)

    def test_unknown_runtime_analyzes_only_the_visible_conversation(self):
        for foreign in self.profile.foreign():
            self.plant_decoy(foreign)

        identity = self.run_cli("current-session", env={"RETROSPECTIVE_RUNTIME": "unknown"})
        self.assertEqual(identity.returncode, 0, identity.stderr)
        reported = json.loads(identity.stdout)
        self.assertIsNone(reported["adapter"])
        self.assertIsNone(reported["session_id"])
        self.assertEqual(reported["status"], "unavailable")

        digest = self.run_cli("digest", "--window", "today", env={"RETROSPECTIVE_RUNTIME": "unknown"})
        self.assertNotEqual(digest.returncode, 0)
        self.assertIn("adapter", digest.stderr.lower())

    def test_missing_native_identity_is_reported_not_guessed(self):
        result = self.call("current-session")
        self.assertEqual(result.returncode, 0, result.stderr)
        identity = json.loads(result.stdout)
        self.assertEqual(identity["status"], "unavailable")
        self.assertIsNone(identity["session_id"])

    def test_disabled_recording_is_disclosed_at_both_seams(self):
        unrecorded = "gate-unrecorded-0001"
        result = self.call("current-session", env=self.profile.identity_env(unrecorded))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.profile.assert_recording_gap(self, json.loads(result.stdout), unrecorded)

        drilldown = self.digest("--session", unrecorded)
        self.assertEqual(drilldown.returncode, 0, drilldown.stderr)
        self.assertIn("0 sessions across 0 projects", drilldown.stdout)
        self.assertIn("data limitation", drilldown.stderr)

        filed = self.call(
            "note",
            "--text",
            "File it even though nothing was recorded.",
            "--context",
            "A recording gap must not discard an explicit note.",
            "--approve",
            env=self.profile.identity_env(unrecorded),
        )
        self.assertEqual(filed.returncode, 0, filed.stderr)
        self.assertEqual(json.loads(filed.stdout)["status"], "saved")

    def test_empty_history_is_a_data_limitation_not_a_clean_review(self):
        result = self.digest("--window", "today")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("0 sessions across 0 projects", result.stdout)
        self.assertIn("data limitation", result.stderr)
        self.assertIn("rather than an empty history", result.stderr)

    def plant_decoy(self, adapter_name, session_id="gate-foreign-decoy", cwd="/work/foreign"):
        """One discoverable session in another adapter's native store, for selection cases."""
        return PROFILES[adapter_name](self).plant(session_id, date.today().isoformat(), cwd)


    # --- approval and destination safety -----------------------------------------------

    def skill_setup(self, name="drain", project=None):
        """A canonical Skill source plus the installed copy that symlinks to it."""
        canonical = self.root / f"canonical-{name}" / "SKILL.md"
        canonical.parent.mkdir(parents=True, exist_ok=True)
        canonical.write_text(f"# {name.title()}\n\nRun the synthetic check.\n", encoding="utf-8")
        installed = self.profile.project_skill(project or self.project, name)
        installed.parent.mkdir(parents=True, exist_ok=True)
        installed.symlink_to(canonical)
        return canonical

    def upstream_setup(self, name="grilling"):
        upstream = self.profile.upstream_skill(name)
        upstream.parent.mkdir(parents=True, exist_ok=True)
        upstream.write_text("# Grilling\n\nUpstream source.\n", encoding="utf-8")
        link = self.profile.project_skill(self.project, name)
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(upstream)
        return upstream

    def skill_candidate(self, name, key, session_ids):
        return {
            "type": "skill_edit",
            "key": key,
            "project": str(self.project),
            "name": name,
            "old": "Run the synthetic check.\n",
            "text": "Run the synthetic check with fixtures.\n",
            "session_ids": list(session_ids),
            "citations": [f"gate · {session_id}" for session_id in session_ids],
        }

    def home_tree(self):
        """Every file under the test HOME, by relative path: a stray write anywhere is caught.

        Two exclusions, both harness noise rather than destinations: the bytecode cache macOS
        Python writes under `$HOME/Library/Caches`, and `__pycache__` beside imported modules."""
        excluded = ("Library", "__pycache__")
        return {
            str(path.relative_to(self.home)): path.read_bytes()
            for path in sorted(self.home.rglob("*"))
            if path.is_file() and not set(path.relative_to(self.home).parts) & set(excluded)
        }

    def test_numeric_approval_writes_exactly_the_reported_numbers(self):
        self.session("gate-approve-0001")
        self.session("gate-approve-0002")
        canonical = self.skill_setup()
        before = canonical.read_bytes()
        candidates = self.prepare(
            self.rule_candidate(
                key="rule:first", session_ids=["gate-approve-0001"],
                citations=["gate · gate-approve-0001"],
            ),
            self.skill_candidate("drain", "skill:second", ["gate-approve-0001"]),
            self.profile.third_candidate(self, ["gate-approve-0002"]),
        )
        self.assertEqual([candidate["status"] for candidate in candidates], ["ready"] * 3)
        report = self.report(candidates, ["gate-approve-0001", "gate-approve-0002"])
        self.assertEqual(len(report["retro_candidates"]), 3)

        executed = self.execute(
            "1 3", report["retro_candidates"], session_ids=["gate-approve-0001", "gate-approve-0002"]
        )

        self.assertEqual([action["number"] for action in executed["actions"]], [1, 3])
        self.assertEqual([action["status"] for action in executed["actions"]], ["saved", "saved"])
        self.assertIn(
            "Run the contract tests without cache.",
            (self.project / self.profile.native_rule_file).read_text(encoding="utf-8"),
        )
        self.assertEqual(canonical.read_bytes(), before)
        self.assertIn("skill:second", (self.state / "declined.txt").read_text(encoding="utf-8"))
        self.profile.assert_third_written(self)

        again = self.execute("1 3", report["retro_candidates"])
        self.assertNotIn("saved", [action["status"] for action in again["actions"]])
        self.assertEqual(
            Path(self.profile.rule_target(self.project, "project")).read_text(encoding="utf-8")
            .count("Run the contract tests without cache."),
            1,
        )

    def test_all_approval_writes_every_reported_candidate_once(self):
        self.session("gate-all-0001")
        self.session("gate-all-0002")
        canonical = self.skill_setup("drain")
        candidates = self.prepare(
            self.rule_candidate(
                key="rule:on-project", session_ids=["gate-all-0001"],
                citations=["gate · gate-all-0001"],
            ),
            self.skill_candidate("drain", "skill:on-source", ["gate-all-0002"]),
        )
        report = self.report(candidates, ["gate-all-0001", "gate-all-0002"])

        executed = self.execute("all", report["retro_candidates"], session_ids=["gate-all-0001", "gate-all-0002"])

        self.assertEqual([action["status"] for action in executed["actions"]], ["saved", "saved"])
        self.assertEqual(
            1,
            (self.project / self.profile.native_rule_file)
            .read_text(encoding="utf-8")
            .count("Run the contract tests without cache."),
        )
        self.assertIn("with fixtures", canonical.read_text(encoding="utf-8"))
        self.assertEqual(executed["bookkeeping"]["declined"], [])

    def test_none_approval_writes_nothing_and_only_records_bookkeeping(self):
        self.session("gate-none-0001")
        self.session("gate-none-0002")
        self.state.mkdir(parents=True, exist_ok=True)
        filed = self.call(
            "note",
            "--text",
            "Nothing is approved here.",
            "--context",
            "none still performs the bookkeeping.",
            "--approve",
        )
        note_id = json.loads(filed.stdout)["note"]["id"]
        candidates = self.prepare(
            self.rule_candidate(
                key="rule:never", session_ids=["gate-none-0001"], note_ids=[note_id],
                citations=["gate · gate-none-0001", note_id],
            )
        )
        report = self.report(candidates, ["gate-none-0001", "gate-none-0002"], [note_id])
        project_before = sorted(path.name for path in self.project.iterdir())

        executed = self.execute(
            "none", report["retro_candidates"],
            session_ids=["gate-none-0001", "gate-none-0002"], note_ids=[note_id],
        )

        self.assertEqual(executed["actions"], [])
        self.assertEqual(sorted(path.name for path in self.project.iterdir()), project_before)
        self.assertEqual(executed["bookkeeping"]["declined"], ["rule:never"])
        self.assertEqual(executed["bookkeeping"]["reviewed"], ["gate-none-0001", "gate-none-0002"])
        self.assertEqual(self.cli("notes")["notes"], [])
        reviewed = (self.state / "reviewed.txt").read_text(encoding="utf-8").splitlines()
        self.assertIn(f"{self.adapter}:gate-none-0001", reviewed)
        self.assertIn(f"{self.adapter}:gate-none-0002", reviewed)

    def test_duplicate_and_post_report_conflicts_skip_the_write(self):
        target = Path(self.profile.rule_target(self.project))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("# Instructions\n\n" + self.rule_candidate()["text"], encoding="utf-8")
        duplicate = self.prepare(self.rule_candidate(key="rule:duplicate"))[0]
        self.assertEqual(duplicate["status"], "duplicate")
        self.assertIn("already exists", duplicate["warning"])
        conflict = self.prepare(
            self.rule_candidate(key="rule:conflict", text="## Added later\n\nDo not overwrite me.\n")
        )[0]
        self.assertEqual(conflict["status"], "ready")
        target.write_text("# Instructions\n\n" + self.rule_candidate()["text"] + "\nHuman edit\n", encoding="utf-8")
        unchanged = target.read_bytes()

        result = self.call("execute", "--approval", "all", "--retro-candidate", json.dumps(duplicate), "--retro-candidate", json.dumps(conflict))

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            [action["status"] for action in json.loads(result.stdout)["actions"]],
            ["duplicate", "conflict"],
        )
        self.assertIn("already exists", result.stderr)
        self.assertIn("changed after the report", result.stderr)
        self.assertEqual(target.read_bytes(), unchanged)

    def test_project_bound_writes_land_in_the_originating_project(self):
        self.session("gate-origin-0001", cwd=str(self.other))
        candidate = self.prepare(self.rule_candidate(project=str(self.project)))[0]

        executed = self.execute("all", [candidate], session_ids=["gate-origin-0001"], cwd=self.other)

        self.assertEqual([action["status"] for action in executed["actions"]], ["saved"])
        self.assertIn(
            "Run the contract tests without cache.",
            Path(self.profile.rule_target(self.project, "project")).read_text(encoding="utf-8"),
        )
        self.assertEqual(list(self.other.iterdir()), [])

    def test_unknown_originating_project_blocks_writes_but_not_insights(self):
        self.session("gate-unknown-origin-0001")
        self.session("gate-unknown-origin-0002")
        missing = self.prepare(
            self.rule_candidate(
                key="rule:missing-origin",
                project=str(self.root / "no-such-project"),
                session_ids=["gate-unknown-origin-0001"],
                citations=["gate · gate-unknown-origin-0001"],
            )
        )[0]
        self.assertEqual(missing["status"], "skipped")
        self.assertIn("originating project is unavailable", missing["warning"])
        usable = self.prepare(
            self.rule_candidate(
                key="rule:known-origin",
                session_ids=["gate-unknown-origin-0002"],
                citations=["gate · gate-unknown-origin-0002"],
            )
        )[0]

        report = self.report([missing, usable], ["gate-unknown-origin-0001", "gate-unknown-origin-0002"])
        executed = self.execute("all", report["retro_candidates"])

        self.assertIn("Synthetic gate Insight 0", report["report"])
        self.assertEqual(report["suppressed"], [{"key": "rule:missing-origin", "reason": "skipped"}])
        self.assertEqual([action["status"] for action in executed["actions"]], ["saved"])
        self.assertFalse((self.root / "no-such-project").exists())

    # --- destinations --------------------------------------------------------------------

    def test_rule_lands_in_the_native_instruction_file(self):
        self.session("gate-rule-0001")
        before = self.home_tree()
        expected = self.project / self.profile.native_rule_file
        candidate = self.prepare(self.rule_candidate())[0]

        self.assertEqual(Path(candidate["target"]), expected)
        executed = self.execute("all", [candidate], session_ids=["gate-rule-0001"])

        self.assertEqual([action["status"] for action in executed["actions"]], ["saved"])
        self.assertIn("Run the contract tests without cache.", expected.read_text(encoding="utf-8"))
        self.assertEqual(self.home_tree(), before)

    def test_a_cross_tool_rule_targets_the_shared_instructions_file(self):
        cross = self.prepare(
            self.rule_candidate(
                key="rule:cross-tool", project=str(self.shared), scope="cross_tool",
                text="## Every tool\n\nKeep the approval step single.\n",
            )
        )[0]
        self.assertEqual(Path(cross["target"]), self.shared / "AGENTS.md")

        executed = self.execute("all", [cross])

        self.assertEqual([action["status"] for action in executed["actions"]], ["saved"])
        self.assertIn(
            "Keep the approval step single.", (self.shared / "AGENTS.md").read_text(encoding="utf-8")
        )
        self.assertEqual(list(self.project.iterdir()), [])

    def test_an_undirected_global_rule_reaches_no_personal_file(self):
        silent = self.prepare(
            self.rule_candidate(key="rule:global-silent", scope="global", text=GLOBAL_TEXT_LINE)
        )[0]
        before = self.home_tree()
        if self.profile.global_needs_direction:
            self.assertEqual(silent["status"], "skipped")
            self.assertIn("explicit user direction", silent["warning"])
        else:
            # Claude ignores the scope, so the Rule stays inside the originating project.
            self.assertEqual(Path(silent["target"]), Path(self.profile.rule_target(self.project)))

        executed = self.execute("all", [silent])

        self.assertEqual(
            [action["status"] for action in executed["actions"]],
            ["skipped" if self.profile.global_needs_direction else "saved"],
        )
        self.assertEqual(self.home_tree(), before)

    def test_a_directed_global_rule_lands_only_in_its_native_file(self):
        directed = self.prepare(
            self.rule_candidate(
                key="rule:global-directed", scope="global", explicit_user_direction=True,
                text=GLOBAL_TEXT_LINE,
            )
        )[0]
        self.assertEqual(directed["status"], "ready")
        before = self.home_tree()

        executed = self.execute("all", [directed])

        self.assertEqual([action["status"] for action in executed["actions"]], ["saved"])
        self.profile.assert_global_landing(self, before)

    def test_memory_is_written_only_where_capabilities_advertise_it(self):
        memory = {
            "type": "memory",
            "key": "memory:verify-contracts",
            "project": str(self.project),
            "name": "verify-contracts",
            "title": "Verify contracts",
            "description": "Contract tests need a cold cache.",
            "memory_type": "feedback",
            "text": "Run the contract tests with --no-cache after any schema change.",
            "why": "A cached schema hid a real failure.",
            "how_to_apply": "Add --no-cache to the contract command.",
        }
        advertised = "memory" in self.caps()["destinations"]
        before = self.home_tree()
        prepared = self.prepare(memory)[0]

        executed = self.execute("all", [prepared])
        status = executed["actions"][0]["status"]

        if advertised:
            self.assertEqual((prepared["status"], status), ("ready", "saved"))
            written = [
                path for path in self.home_tree()
                if path.endswith("verify-contracts.md") or path.endswith("MEMORY.md")
            ]
            self.assertTrue(written)
            topic = next(path for path in written if path.endswith("verify-contracts.md"))
            self.assertIn(
                "A cached schema hid a real failure.",
                (self.home / topic).read_text(encoding="utf-8"),
            )
        else:
            self.assertEqual((prepared["status"], status), ("skipped", "skipped"))
            self.assertIn("memory", prepared["warning"].lower())
            self.assertIn("unsupported", prepared["warning"].lower())
            self.assertEqual(self.home_tree(), before)

    def test_skill_edit_targets_the_canonical_source(self):
        self.session("gate-skill-0001")
        self.session("gate-skill-0002")
        canonical = self.skill_setup("drain")
        upstream = self.upstream_setup("grilling")
        missing_before = self.home_tree()
        candidates = self.prepare(
            self.skill_candidate("drain", "skill:canonical", ["gate-skill-0001"]),
            self.skill_candidate("grilling", "skill:upstream", ["gate-skill-0001"]),
            self.skill_candidate("absent", "skill:missing", ["gate-skill-0001"]),
            self.skill_candidate("retrospective", "skill:self", ["gate-skill-0001"]),
        )

        self.assertEqual(
            [candidate["status"] for candidate in candidates],
            ["ready", "upstream", "skipped", "skipped"],
        )
        self.assertEqual(Path(candidates[0]["target"]), canonical.resolve())
        self.assertIn("not a write destination", candidates[3]["warning"])
        report = self.report(candidates, ["gate-skill-0001", "gate-skill-0002"])

        # The report is the gate: a refused Skill source never reaches execution.
        self.assertEqual(
            [entry["key"] for entry in report["suppressed"]], ["skill:missing", "skill:self"]
        )
        executed = self.execute("all", report["retro_candidates"])

        self.assertEqual(
            [action["status"] for action in executed["actions"]], ["saved", "upstream"]
        )
        self.assertEqual(canonical.read_text(encoding="utf-8"), "# Drain\n\nRun the synthetic check with fixtures.\n")
        self.assertEqual(upstream.read_text(encoding="utf-8"), "# Grilling\n\nUpstream source.\n")
        self.assertTrue(self.profile.project_skill(self.project, "grilling").is_symlink())
        self.assertEqual(self.home_tree(), missing_before)

        refused = self.execute("all", [candidates[2], candidates[3]])
        self.assertEqual(
            [action["status"] for action in refused["actions"]], ["skipped", "skipped"]
        )
        self.assertEqual(self.home_tree(), missing_before)

    def test_github_issue_runs_only_through_the_fake_boundary(self):
        env, gh_log = self.fake_github()
        self.session("gate-issue-0001")
        self.session("gate-issue-0002")
        candidate = self.prepare(
            {
                "type": "issue",
                "key": "issue:gate-boundary",
                "project": str(self.project),
                "title": "Contract tests hide a cached schema",
                "text": "Problem: the cached run passed. Evidence: synthetic gate session.\nFix: run with --no-cache.",
                "session_ids": ["gate-issue-0001"],
                "citations": ["gate · gate-issue-0001"],
            }
        )[0]
        report = self.report([candidate], ["gate-issue-0001", "gate-issue-0002"])

        refused = self.run_cli(
            "execute", "--adapter", self.adapter, "--approval", "all",
            "--retro-candidate", json.dumps(report["retro_candidates"][0]), env=env,
        )
        self.assertNotEqual(refused.returncode, 0)
        silent = self.run_cli(
            "execute", "--adapter", self.adapter, "--approval", "none",
            "--retro-candidate", json.dumps(report["retro_candidates"][0]), env=env,
        )
        self.assertEqual(silent.returncode, 0, silent.stderr)
        self.assertFalse(gh_log.exists())

        approved = self.run_cli(
            "execute", "--adapter", self.adapter, "--approval", "1",
            "--retro-candidate", json.dumps(report["retro_candidates"][0]), env=env,
        )
        self.assertEqual(approved.returncode, 0, approved.stderr)
        action = json.loads(approved.stdout)["actions"][0]
        self.assertEqual(action["status"], "saved")
        self.assertEqual(action["url"], "https://github.com/example/gate/issues/99")
        commands = [json.loads(line) for line in gh_log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(commands[1][:2], ["issue", "create"])
        self.assertIn("needs-triage", commands[1])

    # --- state safety under concurrency ---------------------------------------------------

    def test_concurrent_state_updates_lose_nothing(self):
        self.state.mkdir(parents=True, exist_ok=True)
        hand_inbox = '{"hand":"edited","purpose":"survive concurrent writes"}'
        (self.state / "inbox.jsonl").write_text(hand_inbox + "\n", encoding="utf-8")
        (self.state / "reviewed.txt").write_text("# a hand-edited ledger line\n", encoding="utf-8")
        (self.state / "declined.txt").write_text("rule:hand-edited\n", encoding="utf-8")
        operations = []
        adapters = sorted(PROFILES)
        for index in range(6):
            operations.append(
                (
                    "note",
                    "--adapter",
                    adapters[index % len(adapters)],
                    "--text",
                    f"Concurrent note {index}.",
                    "--context",
                    "Concurrent filing must not drop a record.",
                    "--approve",
                )
            )
            operations.append(("reviewed", "--adapter", self.adapter, "--session-id", f"gate-concurrent-{index}"))
            operations.append(("declined", "--retro-candidate", f"rule:concurrent-{index}"))

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda operation: self.run_cli(*operation), operations))

        for result in results:
            self.assertEqual(result.returncode, 0, result.stderr)
        inbox = (self.state / "inbox.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(inbox[0], hand_inbox)
        self.assertEqual(
            {json.loads(line).get("text") for line in inbox[1:]},
            {f"Concurrent note {index}." for index in range(6)},
        )
        reviewed = (self.state / "reviewed.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual(reviewed[0], "# a hand-edited ledger line")
        self.assertEqual(
            set(reviewed[1:]), {f"{self.adapter}:gate-concurrent-{index}" for index in range(6)}
        )
        declined = (self.state / "declined.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual(declined[0], "rule:hand-edited")
        self.assertEqual(set(declined[1:]), {f"rule:concurrent-{index}" for index in range(6)})


class ClaudeBehaviorGate(BehaviorGate, unittest.TestCase):
    adapter = "claude"


class QwenBehaviorGate(BehaviorGate, unittest.TestCase):
    adapter = "qwen"


class KimiBehaviorGate(BehaviorGate, unittest.TestCase):
    adapter = "kimi"


# The one adapter table: the Gate class that carries each adapter's column, and the opt-in live
# end-to-end check that measures it in the real CLI. `labs/evals/retro_gate.py` reports from here.
GATE = {
    "claude": {"class": ClaudeBehaviorGate, "live": None, "live_env": None},
    "qwen": {
        "class": QwenBehaviorGate,
        "live": "labs.evals.test_retrospective_qwen_live",
        "live_env": "RETROSPECTIVE_QWEN_LIVE",
    },
    "kimi": {
        "class": KimiBehaviorGate,
        "live": "labs.evals.test_retrospective_kimi_live",
        "live_env": "RETROSPECTIVE_KIMI_LIVE",
    },
}
ADAPTERS = tuple(GATE)


if __name__ == "__main__":
    unittest.main()
