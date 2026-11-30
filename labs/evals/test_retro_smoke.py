"""Checks for the post-install smoke report: what it may claim, and what it must not touch.

These are the AC-1/2/3 checks for issue #37. A smoke check is the only evidence that a copy
sitting in someone's skills folder actually answers when it is called, so these tests hold it to
the same bar the rest of the harness keeps: a verdict per check, the record written where it is
found again, the installed bytes named, and no real retrospective state harmed on the way.
"""

import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from labs.evals import retro_smoke
from labs.evals.run_evals import tree_hash

STABLE = retro_smoke.ROOT / "skills" / "retrospective"


class SmokeTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)
        self.out = self.root / "results"
        self.protected = self.root / "state"
        self.runs = 0

    def run_smoke(self, install, expect_tree=None):
        self.runs += 1
        out = self.out / "run-{}".format(self.runs)
        argv = ["--install", str(install), "--out", str(out), "--protect", str(self.protected)]
        if expect_tree:
            argv += ["--expect-tree", expect_tree]
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = retro_smoke.main(argv)
        records = sorted(out.glob("post-install-smoke-*/smoke.json"))
        self.assertEqual(1, len(records), "one record per run, under a directory named for its moment")
        return code, json.loads(records[0].read_text(encoding="utf-8")), buffer.getvalue()

    def test_a_working_install_passes_every_check_and_names_its_tree(self):
        install = self.root / "install"
        shutil.copytree(STABLE, install)
        code, record, printed = self.run_smoke(install)
        self.assertEqual(0, code, printed)
        self.assertEqual("PASS", record["verdict"])
        self.assertEqual(tree_hash(STABLE), record["install_tree"])
        self.assertTrue(record["checks"], "a report with no checks proves nothing")
        self.assertTrue(all(item["verdict"] == "PASS" for item in record["checks"]), record["checks"])
        self.assertTrue(Path(record["evidence"]).is_file())

    def test_note_and_retrospective_are_both_answered_through_the_installed_entrypoint(self):
        install = self.root / "install"
        shutil.copytree(STABLE, install)
        _, record, _ = self.run_smoke(install)
        operations = {(call["operation"], tuple(call["args"])) for call in record["calls"]}
        for adapter in ("qwen", "claude"):
            self.assertIn(("note", ("--adapter", adapter, "--text", retro_smoke.NOTE_TEXT,
                                    "--context", retro_smoke.NOTE_CONTEXT, "--approve")), operations)
            self.assertIn(("digest", ("--adapter", adapter, "--window", "14d", "--include-temp")), operations)

    def test_the_protected_folders_are_recorded_whether_or_not_they_exist(self):
        install = self.root / "install"
        shutil.copytree(STABLE, install)
        self.protected.mkdir()
        (self.protected / "inbox.md").write_text("a real note\n", encoding="utf-8")
        absent = self.root / "never-created"
        self.runs += 1
        out = self.out / "run-{}".format(self.runs)
        argv = ["--install", str(install), "--out", str(out),
                "--protect", str(self.protected), "--protect", str(absent)]
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = retro_smoke.main(argv)
        self.assertEqual(0, code, buffer.getvalue())
        record = json.loads(next(out.glob("post-install-smoke-*/smoke.json")).read_text(encoding="utf-8"))
        self.assertEqual({str(self.protected), str(absent)}, set(record["protected"]))
        self.assertEqual("absent", record["protected"][str(absent)])
        self.assertNotEqual("absent", record["protected"][str(self.protected)])

    def test_protected_state_that_moves_fails_the_run(self):
        install = self.root / "install"
        shutil.copytree(STABLE, install)
        self.protected.mkdir()
        (self.protected / "inbox.md").write_text("a real note\n", encoding="utf-8")
        smoke = retro_smoke.Smoke(install, [self.protected])
        try:
            # The baseline this run recorded, replaced by one the folder no longer answers to:
            # this is what a run that cleared or rewrote real state looks like from the inside.
            smoke.protected_before[str(self.protected)] = "0" * 64
            self.assertFalse(smoke.run())
            moved = [item for item in smoke.checks if "protected state" in item["check"]]
            self.assertEqual(["FAIL"], [item["verdict"] for item in moved])
            self.assertIn(str(self.protected), moved[0]["detail"])
        finally:
            smoke.cleanup()

    def test_an_install_without_an_entrypoint_is_reported_not_raised(self):
        install = self.root / "half-an-install"
        (install / "scripts").mkdir(parents=True)
        code, record, printed = self.run_smoke(install)
        self.assertEqual(1, code, printed)
        self.assertEqual("FAIL", record["verdict"])
        self.assertIn("entrypoint present", json.dumps(record["checks"]))

    def test_the_expected_tree_is_only_asserted_when_the_caller_names_one(self):
        install = self.root / "install"
        shutil.copytree(STABLE, install)
        _, record, _ = self.run_smoke(install)
        self.assertNotIn("installed copy matches the expected tree", json.dumps(record["checks"]))
        self.assertIsNone(record["expected_tree"])
        self.assertEqual("PASS", record["verdict"])

        code, record, printed = self.run_smoke(install, expect_tree="0" * 64)
        self.assertEqual(1, code, printed)
        self.assertEqual("FAIL", record["verdict"])
        self.assertEqual("0" * 64, record["expected_tree"])
        self.assertEqual(["FAIL"], [item["verdict"] for item in record["checks"]
                                    if item["check"] == "installed copy matches the expected tree"])

    def test_fingerprint_of_a_folder_tracks_its_contents(self):
        folder = self.root / "tracked"
        folder.mkdir()
        self.assertEqual(state := retro_smoke.state_fingerprint(folder), retro_smoke.state_fingerprint(folder))
        (folder / "reviewed.txt").write_text("one line\n", encoding="utf-8")
        self.assertNotEqual(state, retro_smoke.state_fingerprint(folder))
        self.assertEqual("absent", retro_smoke.state_fingerprint(self.root / "missing"))


if __name__ == "__main__":
    unittest.main()
