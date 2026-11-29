"""Checks for the per-adapter Gate report: every rate names its own adapter and its denominator.

These are the AC-9 checks for issue #35: evidence is reported separately for Claude, Qwen and
Kimi, so no adapter's column may borrow another's verdict.
"""

import io
import json
import unittest
from contextlib import redirect_stdout

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from labs.evals import retro_gate


def recording_suite():
    """A deliberately mixed suite for the recorder, built inside a function so discovery
    cannot collect it: two of its cases are meant to fail."""

    class RecordingTest(unittest.TestCase):
        def test_passes(self):
            pass

        @unittest.skip("the check is opt-in")
        def test_skips(self):
            pass

        def test_fails(self):
            self.assertEqual("saved", "skipped")

        def test_one_subtest_failure_fails_the_case(self):
            for index in range(2):
                with self.subTest(index=index):
                    self.assertEqual(index, 0)

    return RecordingTest


class GateReportTest(unittest.TestCase):
    def evidence(self, **columns):
        return {name: {"fixture": verdicts, "live": {}} for name, verdicts in columns.items()}

    def rates(self, out, section):
        """adapter -> rate, read back out of one section of the report, padding aside."""
        found = {}
        for line in out.split(section)[1].splitlines():
            parts = line.strip().split()
            if len(parts) >= 2 and parts[0] in retro_gate.ADAPTERS:
                found.setdefault(parts[0], " ".join(parts[1:]))
        return found

    def record(self, test_class):
        return retro_gate.run_suite(unittest.TestLoader().loadTestsFromTestCase(test_class))

    def test_verdicts_are_recorded_per_case(self):
        verdicts = self.record(recording_suite())

        self.assertEqual(
            verdicts,
            {
                "test_passes": "PASS",
                "test_skips": "SKIP",
                "test_fails": "FAIL",
                "test_one_subtest_failure_fails_the_case": "FAIL",
            },
        )

    def test_rate_names_the_denominator(self):
        verdicts = {"a": "PASS", "b": "PASS", "c": "FAIL", "d": "SKIP"}

        self.assertEqual(retro_gate.rate(verdicts), "2/4 passed")
        self.assertEqual(retro_gate.rate({}), "0/0 (nothing measured)")
        self.assertEqual(retro_gate.totals(verdicts), {"PASS": 2, "FAIL": 1, "ERROR": 0, "SKIP": 1, "total": 4})

    def test_a_short_column_is_never_read_as_another_adapter_result(self):
        evidence = self.evidence(
            claude={"shared": "PASS", "claude_only": "PASS"},
            qwen={"shared": "PASS"},
            kimi={"shared": "FAIL"},
        )

        rows = retro_gate.case_rows(evidence)

        self.assertEqual([row["case"] for row in rows], ["claude_only", "shared"])
        self.assertEqual(rows[0], {"case": "claude_only", "claude": "PASS", "qwen": "—", "kimi": "—"})
        self.assertEqual(rows[1]["kimi"], "FAIL")

    def test_render_keeps_one_column_and_one_rate_per_adapter(self):
        evidence = self.evidence(
            claude={"note_mode": "PASS", "issue_boundary": "PASS"},
            qwen={"note_mode": "PASS", "issue_boundary": "FAIL"},
            kimi={"note_mode": "PASS"},
        )

        out = retro_gate.render(evidence)

        rates = self.rates(out, "fixture evidence")

        self.assertIn("issue_boundary", out)
        self.assertEqual(rates["claude"], "2/2 passed")
        self.assertEqual(rates["qwen"], "1/2 passed")
        self.assertEqual(rates["kimi"], "1/1 passed")
        self.assertIn("no column here supports a claim about another", out)
        # Kimi never measured that case, so its cell stays empty rather than borrowing a verdict.
        rows = {row["case"]: row for row in retro_gate.case_rows(evidence)}
        self.assertEqual(rows["issue_boundary"]["qwen"], "FAIL")
        self.assertEqual(rows["issue_boundary"]["claude"], "PASS")
        self.assertEqual(rows["issue_boundary"]["kimi"], retro_gate.NOT_RUN)

    def test_one_short_adapter_stops_the_report_from_passing(self):
        self.assertTrue(
            retro_gate.every_adapter_passes(self.evidence(claude={"a": "PASS"}, qwen={"b": "PASS"}))
        )
        self.assertFalse(
            retro_gate.every_adapter_passes(self.evidence(claude={"a": "PASS"}, qwen={"b": "FAIL"}))
        )
        self.assertFalse(
            retro_gate.every_adapter_passes(self.evidence(claude={"a": "PASS"}, kimi={}))
        )
        self.assertFalse(
            retro_gate.every_adapter_passes(
                {"claude": {"fixture": {"a": "PASS"}, "live": {"live_session": "SKIP"}}}, live=True
            )
        )

    def test_live_evidence_stays_in_its_own_column(self):
        evidence = self.evidence(
            claude={"note_mode": "PASS"},
            qwen={"note_mode": "PASS", "issue_boundary": "FAIL"},
        )
        evidence["qwen"]["live"] = {"live_session": "PASS"}

        out = retro_gate.render(evidence, live=True)

        self.assertIn("qwen live", out)
        self.assertIn("claude live", out)
        self.assertIn("live end-to-end evidence", out)
        row = next(line for line in out.splitlines() if line.startswith("issue_boundary"))
        cells = row.split()
        self.assertEqual(cells[1], retro_gate.NOT_RUN)  # Claude never measured this case
        self.assertEqual(cells[2], "FAIL")              # and does not borrow Qwen's verdict
        live_rates = self.rates(out, "live end-to-end evidence")
        self.assertEqual(live_rates["claude"], retro_gate.NOT_RUN)
        self.assertEqual(live_rates["qwen"], "1/1 passed")

    def test_main_reports_and_exits_nonzero_on_one_short_adapter(self):
        evidence = self.evidence(claude={"a": "PASS"}, qwen={"a": "FAIL"}, kimi={"a": "PASS"})
        original = retro_gate.measure
        retro_gate.measure = lambda adapter, live=False: evidence[adapter]
        self.addCleanup(setattr, retro_gate, "measure", original)
        buffer = io.StringIO()

        with redirect_stdout(buffer):
            code = retro_gate.main(["--no-save"])

        self.assertEqual(code, 1)
        self.assertEqual(self.rates(buffer.getvalue(), "fixture evidence")["qwen"], "0/1 passed")

    def test_live_checks_are_separate_suites_and_never_invented(self):
        self.assertEqual(sorted(retro_gate.ADAPTERS), ["claude", "kimi", "qwen"])
        self.assertIsNone(retro_gate.GATE["claude"]["live"])
        self.assertIsNone(retro_gate.live_case("claude"))
        self.assertEqual(retro_gate.live_case("qwen").countTestCases(), 1)
        self.assertEqual(retro_gate.GATE["qwen"]["live_env"], "RETROSPECTIVE_QWEN_LIVE")

    def test_json_evidence_names_the_bytes_it_measured(self):
        evidence = self.evidence(claude={"a": "PASS"})
        original = retro_gate.measure
        retro_gate.measure = lambda adapter, live=False: evidence[adapter]
        self.addCleanup(setattr, retro_gate, "measure", original)
        buffer = io.StringIO()

        with redirect_stdout(buffer):
            code = retro_gate.main(["--adapter", "claude", "--json", "--no-save"])

        self.assertEqual(code, 0)
        record = json.loads(buffer.getvalue())
        self.assertEqual(record["adapters"], ["claude"])
        self.assertEqual(record["totals"]["claude"]["fixture"]["PASS"], 1)
        self.assertEqual(len(record["candidate_tree"]), 64)
        self.assertEqual(record["skill"], "retrospective")


if __name__ == "__main__":
    unittest.main()
