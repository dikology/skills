#!/usr/bin/env python3
"""Smoke-check an installed retrospective copy through its own entrypoint.

A release is only shipped once the copy a user runs is the copy that was measured, so this
drives one installed folder — the one `--install` names — through note mode and a retrospective
digest and reports one verdict per check. Nothing here is a capability claim about an adapter:
the fixture suites and `retro_gate.py` carry those, and a smoke check only shows that a particular
copy on a particular machine answers when it is called.

    python3 labs/evals/retro_smoke.py                       # the Stable copy in this repo
    python3 labs/evals/retro_smoke.py --install ~/vault/.agents/skills/retrospective
    python3 labs/evals/retro_smoke.py --json                 # machine-readable evidence
    python3 labs/evals/retro_smoke.py --expect-tree <hash>   # assert the install is that tree

Everything it touches belongs to the run: a throwaway `RETROSPECTIVE_STATE_DIR`, synthetic
transcript homes for the Claude and Qwen legs, and `HOME` pointed at an empty folder, so no real
conversation is read. The folders named by `--protect` are hashed before and after and the run
fails if any byte of them moved — by default the two state locations a switched machine has.
Kimi gets no leg here: its evidence is the fixture suite and the Gate column
([docs/retrospective.md](../../docs/retrospective.md)).
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from labs.evals.run_evals import tree_hash  # noqa: E402

NOTE_TEXT = "Smoke check: the installed copy files a note."
NOTE_CONTEXT = "Filed by labs/evals/retro_smoke.py against isolated state."
QWEN_SESSIONS = ["smoke-qwen-0001", "smoke-qwen-0002"]
QWEN_CURRENT = "smoke-qwen-current"
CLAUDE_SESSION = "smoke-claude-0001"


def state_fingerprint(path):
    """One hash for a folder's contents, or for a lone file, or `absent`."""
    target = Path(path).expanduser()
    if not target.exists():
        return "absent"
    files = sorted(target.rglob("*")) if target.is_dir() else [target]
    digest = hashlib.sha256()
    for item in files:
        if item.is_file():
            digest.update(str(item.relative_to(target if target.is_dir() else item.parent)).encode())
            digest.update(b"\0")
            digest.update(item.read_bytes())
            digest.update(b"\0")
    return digest.hexdigest()


def qwen_record(text, moment, project):
    return {
        "type": "user",
        "provenance": "real_user",
        "timestamp": moment,
        "cwd": str(project),
        "message": {"role": "user", "parts": [{"text": text}]},
    }


def claude_record(text, moment, project):
    return {
        "type": "user",
        "timestamp": moment,
        "cwd": str(project),
        "origin": {"kind": "human"},
        "message": {"role": "user", "content": text},
    }


class Smoke:
    def __init__(self, install, protect):
        self.install = Path(install).resolve()
        self.entrypoint = self.install / "scripts" / "retrospective.py"
        self.root = Path(tempfile.mkdtemp(prefix="retro-smoke-"))
        self.state = self.root / "retrospective-state"
        self.project = self.root / "synthetic-project"
        self.project.mkdir()
        self.qwen_home = self.root / "qwen-home"
        self.claude_home = self.root / "claude-home"
        self.protect = [Path(item).expanduser() for item in protect]
        self.protected_before = {str(item): state_fingerprint(item) for item in self.protect}
        self.checks = []
        self.calls = []
        self.install_tree = None
        self.today = date.today().isoformat()
        self._seed()

    def _seed(self):
        chats = self.qwen_home / "projects" / "-synthetic-project" / "chats"
        chats.mkdir(parents=True)
        for index, session_id in enumerate(QWEN_SESSIONS):
            lines = []
            for step in range(3):
                record = qwen_record(
                    "synthetic prompt {}: the cached run hid the schema change".format(step),
                    "{}T09:{}0:00Z".format(self.today, index),
                    self.project,
                )
                lines.append(json.dumps({**record, "sessionId": session_id, "uuid": "{}-{}".format(session_id, step)}))
            (chats / "{}.jsonl".format(session_id)).write_text("\n".join(lines) + "\n", encoding="utf-8")

        folder = self.claude_home / "projects" / "-synthetic-project"
        folder.mkdir(parents=True)
        lines = []
        for step in range(4):
            record = claude_record(
                "synthetic claude prompt {}".format(step),
                "{}T10:{:02d}:00Z".format(self.today, step),
                self.project,
            )
            lines.append(json.dumps({**record, "sessionId": CLAUDE_SESSION, "uuid": "{}-{}".format(CLAUDE_SESSION, step)}))
        (folder / "{}.jsonl".format(CLAUDE_SESSION)).write_text("\n".join(lines) + "\n", encoding="utf-8")

    def call(self, operation, args=(), adapter_env=None):
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(self.root / "empty-home"),
            "RETROSPECTIVE_STATE_DIR": str(self.state),
            # The copy under test is someone's installation: a bytecode cache dropped beside it
            # would change the very bytes this run is reporting on.
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        for name in list(os.environ):
            if name.startswith(("CLAUDE", "QWEN", "KIMI", "RETROSPECTIVE_")):
                env.pop(name, None)
        env.update(adapter_env or {})
        result = subprocess.run(
            [sys.executable, str(self.entrypoint), operation, *args],
            cwd=self.project,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )
        self.calls.append(
            {"operation": operation, "args": list(args),
             "exit": result.returncode, "stdout": result.stdout.strip(), "stderr": result.stderr.strip()}
        )
        return self.calls[-1]

    def check(self, label, passed, detail=""):
        self.checks.append({"check": label, "verdict": "PASS" if passed else "FAIL", "detail": detail})
        return passed

    def run(self, expect_tree=None):
        qwen_env = {"QWEN_HOME": str(self.qwen_home), "QWEN_CODE_SESSION_ID": QWEN_CURRENT}
        claude_env = {"CLAUDE_HOME": str(self.claude_home)}

        if not self.entrypoint.is_file():
            self.check("entrypoint present in the installed copy", False, str(self.entrypoint))
            return False

        capabilities = {}
        for name, env in (("qwen", qwen_env), ("claude", claude_env)):
            answer = self.call("capabilities", ["--adapter", name], env)
            try:
                capabilities[name] = json.loads(answer["stdout"])
            except json.JSONDecodeError:
                capabilities[name] = {}
            self.check(
                "{} capabilities answered through the installed entrypoint".format(name),
                answer["exit"] == 0 and capabilities[name].get("adapter") == name,
                "exit {} adapter {}".format(answer["exit"], capabilities[name].get("adapter")),
            )

        current = self.call("current-session", ["--adapter", "qwen"], qwen_env)
        self.check(
            "Qwen current-session reads the identity its CLI exported",
            current["exit"] == 0 and json.loads(current["stdout"]).get("session_id") == QWEN_CURRENT,
        )

        claude_current = self.call("current-session", ["--adapter", "claude"], claude_env)
        self.check(
            "Claude current-session resolves to the newest synthetic transcript",
            claude_current["exit"] == 0 and json.loads(claude_current["stdout"]).get("session_id") == CLAUDE_SESSION,
        )

        notes = {}
        for name, env in (("qwen", qwen_env), ("claude", claude_env)):
            filed = self.call(
                "note",
                ["--adapter", name, "--text", NOTE_TEXT, "--context", NOTE_CONTEXT, "--approve"],
                env,
            )
            notes[name] = filed
            body = json.loads(filed["stdout"]) if filed["exit"] == 0 else {}
            expected = QWEN_CURRENT if name == "qwen" else CLAUDE_SESSION
            self.check(
                "{} note mode filed under the adapter's own session id".format(name),
                filed["exit"] == 0 and body.get("status") == "saved"
                and body.get("note", {}).get("session_id") == expected,
            )

        digests = {}
        for name, env, sessions in (
            ("qwen", qwen_env, QWEN_SESSIONS),
            ("claude", claude_env, [CLAUDE_SESSION]),
        ):
            digest = self.call("digest", ["--adapter", name, "--window", "14d", "--include-temp"], env)
            digests[name] = digest
            listed = all(session in digest["stdout"] for session in sessions)
            self.check(
                "{} retrospective digest found its seeded sessions".format(name),
                digest["exit"] == 0 and listed and "0 sessions" not in digest["stdout"],
                "sessions={}".format(sessions),
            )
            self.check("{} digest ran without a warning".format(name), not digest["stderr"], digest["stderr"][:160])

        read_back = self.call("notes", ["--adapter", "qwen"], qwen_env)
        inbox_text = (self.state / "inbox.jsonl").read_text(encoding="utf-8") if (self.state / "inbox.jsonl").exists() else ""
        self.check(
            "the isolated inbox holds exactly the two smoke notes",
            len([line for line in inbox_text.splitlines() if line.strip()]) == 2 and read_back["exit"] == 0,
        )

        home = str(Path.home())
        leaked = [call["operation"] for call in self.calls if home in call["stdout"] or home in call["stderr"]]
        self.check("no call printed a path inside the real home", not leaked, ",".join(leaked))

        moved = [
            name for name, before in self.protected_before.items()
            if state_fingerprint(name) != before
        ]
        self.check(
            "protected state folders are byte-identical to before the run",
            not moved,
            "changed: {}".format(", ".join(moved) or "none"),
        )

        install_tree = tree_hash(self.install)
        if expect_tree:
            self.check("installed copy matches the expected tree", install_tree == expect_tree,
                       "installed {}".format(install_tree))
        self.install_tree = install_tree
        return all(item["verdict"] == "PASS" for item in self.checks)

    def report(self, expect_tree, evidence=None):
        return {
            "measured_at": datetime.now(timezone.utc).isoformat(),
            "install": str(self.install),
            "install_tree": self.install_tree,
            "expected_tree": expect_tree,
            "evidence": evidence,
            "skill_files": sum(1 for item in self.install.rglob("*") if item.is_file()),
            "protected": self.protected_before,
            "checks": self.checks,
            "calls": [
                {key: value for key, value in call.items() if key != "stdout"}
                | {"stdout_chars": len(call["stdout"])}
                for call in self.calls
            ],
            "verdict": "PASS" if all(item["verdict"] == "PASS" for item in self.checks) else "FAIL",
        }

    def cleanup(self):
        shutil.rmtree(self.root, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="retro_smoke")
    parser.add_argument("--install", default=str(ROOT / "skills" / "retrospective"))
    parser.add_argument("--expect-tree", default=None)
    parser.add_argument(
        "--protect",
        action="append",
        default=None,
        help="a state folder that must come out byte-identical; repeatable. "
             "Naming one replaces the two documented defaults instead of adding to them.",
    )
    parser.add_argument("--json", action="store_true", help="print the record as JSON instead of a table")
    parser.add_argument("--out", default=str(ROOT / "labs" / "evals" / "results"))
    args = parser.parse_args(argv)
    protect = args.protect or [str(Path.home() / ".agents" / "retrospective"),
                               str(Path.home() / ".retrospective")]

    smoke = Smoke(install=args.install, protect=protect)
    now = datetime.now(timezone.utc)
    stamp = "{:%Y-%m-%dT%H%M%S}-{:06d}+0000".format(now, now.microsecond)
    directory = Path(args.out) / "post-install-smoke-{}".format(stamp)
    directory.mkdir(parents=True, exist_ok=True)
    evidence = str(directory / "smoke.json")
    try:
        passed = smoke.run(args.expect_tree)
        record = smoke.report(args.expect_tree, evidence)
    finally:
        smoke.cleanup()

    (directory / "smoke.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(record, indent=2, sort_keys=True))
    else:
        print("install: {}  tree {}".format(record["install"], record["install_tree"]))
        for item in record["checks"]:
            print("{:5} {}{}".format(item["verdict"], item["check"],
                                      "  ({})".format(item["detail"]) if item["detail"] else ""))
        print("\n{} of {} checks passed on {} calls".format(
            sum(1 for item in record["checks"] if item["verdict"] == "PASS"),
            len(record["checks"]), len(record["calls"])))
        print("evidence: {}".format(record["evidence"]))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
