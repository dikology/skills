#!/usr/bin/env python3
"""Report the retrospective Gate one column per Agent adapter.

The Gate cases live in `test_retrospective_gate.py`: one external-behavior matrix, instantiated
against the Claude, Qwen and Kimi profiles. This runs each adapter's column on its own and
prints the matrix beside one rate per adapter, because a Qwen pass says nothing about Kimi
(ADR-0002) and a shared green line would hide that.

    python3 labs/evals/retro_gate.py                    # the three fixture Gates
    python3 labs/evals/retro_gate.py --adapter kimi     # one adapter's evidence only
    python3 labs/evals/retro_gate.py --json             # machine-readable evidence
    python3 labs/evals/retro_gate.py --live             # add the opt-in native end-to-end check

`--live` spends real model sessions and needs a version-matched CLI on PATH (Kimi 2.7.2: set
`RETROSPECTIVE_KIMI_BINARY` when another build is on PATH). A live check that did not run is
reported as `—`, never as a pass. Costs nothing without it.
"""

import argparse
import io
import json
import os
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from labs.evals.run_evals import tree_hash  # noqa: E402
from labs.evals.test_retrospective_gate import ADAPTERS, GATE  # noqa: E402

NOT_RUN = "—"


class Recorder(unittest.TextTestResult):
    """One verdict per Gate case, so a subTest failure cannot hide under a passing test."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.verdicts = {}

    def stopTest(self, test):
        super().stopTest(test)
        self.verdicts.setdefault(case_name(test), "PASS")

    def addSubTest(self, test, subtest, err):
        if err is not None:
            verdict = "SKIP" if issubclass(err[0], unittest.SkipTest) else "FAIL"
            self.verdicts[case_name(test)] = verdict
        super().addSubTest(test, subtest, err)

    def addSuccess(self, test):
        super().addSuccess(test)
        self.verdicts[case_name(test)] = "PASS"

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.verdicts[case_name(test)] = "FAIL"

    def addError(self, test, err):
        super().addError(test, err)
        self.verdicts[case_name(test)] = "ERROR"

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.verdicts[case_name(test)] = "SKIP"


def case_name(test):
    """The Gate case a test node measures, without its adapter's class name."""
    return test.id().rsplit(".", 1)[-1]


def run_suite(suite):
    runner = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0, resultclass=Recorder)
    result = runner.run(suite)
    return result.verdicts


def fixture_cases(adapter):
    return unittest.TestLoader().loadTestsFromTestCase(GATE[adapter]["class"])


def live_case(adapter):
    """The adapter's own real-CLI check, or None when this harness has none."""
    module_name = GATE[adapter]["live"]
    if not module_name:
        return None
    module = __import__(module_name, fromlist=["*"])
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for name in dir(module):
        obj = getattr(module, name)
        if isinstance(obj, type) and issubclass(obj, unittest.TestCase):
            suite.addTests(loader.loadTestsFromTestCase(obj))
    return suite


def measure(adapter, live=False):
    """One adapter's column: its own Gate cases, plus its own live draws when asked for."""
    entry = {"fixture": run_suite(fixture_cases(adapter)), "live": {}}
    if not live:
        return entry
    suite = live_case(adapter)
    if suite is None:
        return entry
    name = GATE[adapter]["live_env"]
    previous = os.environ.get(name)
    os.environ[name] = "1"
    try:
        entry["live"] = run_suite(suite)
    finally:
        if previous is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = previous
    return entry


def totals(verdicts):
    counts = {"PASS": 0, "FAIL": 0, "ERROR": 0, "SKIP": 0}
    for verdict in verdicts.values():
        counts[verdict] = counts.get(verdict, 0) + 1
    counts["total"] = len(verdicts)
    return counts


def rate(verdicts):
    counts = totals(verdicts)
    if not counts["total"]:
        return "0/0 (nothing measured)"
    return f"{counts['PASS']}/{counts['total']} passed"


def case_rows(evidence):
    """Every Gate case, with one column of that adapter's own evidence."""
    cases = sorted({case for entry in evidence.values() for case in entry["fixture"]})
    return [
        {
            "case": case,
            **{
                adapter: entry["fixture"].get(case, NOT_RUN)
                for adapter, entry in evidence.items()
            },
        }
        for case in cases
    ]


def render(evidence, live=False):
    adapters = list(evidence)
    rows = case_rows(evidence)
    width = max([len("Gate case")] + [len(row["case"]) for row in rows])
    lines = [
        "retrospective Gate — one column per Agent adapter, measured on that adapter's own runs"
    ]
    header = f"{'Gate case'.ljust(width)}  " + "  ".join(name.ljust(6) for name in adapters)
    if live:
        header += "  " + "  ".join(f"{name + ' live':<11}" for name in adapters)
    lines.extend([header, "-" * len(header)])
    for row in rows:
        line = f"{row['case'].ljust(width)}  " + "  ".join(
            str(row[name]).ljust(6) for name in adapters
        )
        if live:
            line += "  " + "  ".join(
                (rate(evidence[name]["live"]) if evidence[name]["live"] else NOT_RUN).ljust(11)
                for name in adapters
            )
        lines.append(line)
    lines.append("")
    lines.append("fixture evidence")
    for name in adapters:
        lines.append(f"  {name:<7} {rate(evidence[name]['fixture'])}")
    if live:
        lines.append("live end-to-end evidence (separate draws, separate claim)")
        for name in adapters:
            lines.append(f"  {name:<7} {rate(evidence[name]['live']) if evidence[name]['live'] else NOT_RUN}")
    lines.append("")
    lines.append(
        "Each rate is that adapter's own evidence: no column here supports a claim about another."
    )
    return "\n".join(lines)


def every_adapter_passes(evidence, live=False):
    """True only when each adapter's own column measured its cases and passed all of them."""
    for entry in evidence.values():
        counts = totals(entry["fixture"])
        if not counts["total"] or counts["PASS"] != counts["total"]:
            # A column that measured nothing is not a pass either.
            return False
        if live and entry["live"]:
            drawn = totals(entry["live"])
            if drawn["PASS"] != drawn["total"]:
                return False
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(prog="retro_gate")
    parser.add_argument("--adapter", choices=ADAPTERS, action="append", dest="adapters")
    parser.add_argument("--live", action="store_true", help="also run the opt-in native end-to-end checks")
    parser.add_argument("--json", action="store_true", help="print the evidence as JSON instead of a table")
    parser.add_argument("--no-save", action="store_true", help="do not write the evidence record")
    args = parser.parse_args(argv)
    adapters = args.adapters or list(ADAPTERS)

    evidence = {adapter: measure(adapter, live=args.live) for adapter in adapters}
    record = {
        "skill": "retrospective",
        "candidate_tree": tree_hash(ROOT / "labs" / "retrospective"),
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "adapters": adapters,
        "live": args.live,
        "evidence": evidence,
        "totals": {
            adapter: {
                "fixture": totals(entry["fixture"]),
                "live": totals(entry["live"]) if entry["live"] else {},
            }
            for adapter, entry in evidence.items()
        },
    }
    if args.json:
        print(json.dumps(record, ensure_ascii=False, sort_keys=True, indent=2))
    else:
        print(render(evidence, live=args.live))
    if not args.no_save:
        directory = (
            Path(__file__).parent
            / "results"
            / f"retro-gate-{record['measured_at'].replace(':', '').replace('.', '-')}"
        )
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "gate.json").write_text(
            json.dumps(record, ensure_ascii=False, sort_keys=True, indent=2), encoding="utf-8"
        )
        if not args.json:
            print(f"evidence: {directory / 'gate.json'}")
    return 0 if every_adapter_passes(evidence, live=args.live) else 1


if __name__ == "__main__":
    sys.exit(main())
