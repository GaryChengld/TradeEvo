"""Run IRACS test modules and record the outcome of every individual test (Audit 001 A05: evidence is a recorded PASS, not a reference).

Writes a JSON record {platform, python, head, modules, tests: {"file::Class::method": "PASS"|"FAIL"|"ERROR"|"SKIP"}, totals}.
Records from several platforms (Windows, WSL) are merged by the matrix generator: a test counts when it PASSED on some platform and
FAILED or ERRORED on none.

Usage: python run_ir011_test_record.py OUT_JSON MODULE [MODULE ...]   (run from strategies/iracs/tests)
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import unittest
from pathlib import Path


class Recorder(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.record: dict[str, str] = {}

    @staticmethod
    def key(test) -> str:
        module, cls, method = test.id().rsplit(".", 2)[-3:]
        return f"{module}.py::{cls}::{method}"

    def addSuccess(self, test):
        super().addSuccess(test)
        self.record[self.key(test)] = "PASS"

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.record[self.key(test)] = "FAIL"

    def addError(self, test, err):
        super().addError(test, err)
        tid = test.id()
        if tid.startswith("unittest.loader") or not isinstance(test, unittest.TestCase) or " (" in tid:
            module = re.findall(r"test_ir011\w*", tid)
            self.record[f"{module[0] if module else tid}.py::SETUP"] = "ERROR"   # import or fixture error: the module is unproven
        else:
            self.record[self.key(test)] = "ERROR"

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.record[self.key(test)] = "SKIP"


def main(out: str, *modules: str) -> int:
    start = time.time()
    sys.path.insert(0, os.getcwd())
    suite = unittest.defaultTestLoader.loadTestsFromNames(modules)
    runner = unittest.TextTestRunner(resultclass=Recorder, verbosity=1)
    result = runner.run(suite)
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "status", "--porcelain", "--", "../src", "../tests", "../tools", "../config"],
                                capture_output=True, text=True).stdout.strip())
    totals = {s: sum(v == s for v in result.record.values()) for s in ("PASS", "FAIL", "ERROR", "SKIP")}
    record = {"schema": "IRACS-IR011-TEST-PASS-RECORD-1", "platform": sys.platform, "python": sys.version.split()[0], "head": head,
              "implementation_paths_modified_since_head": dirty, "modules": list(modules), "seconds": round(time.time() - start, 1),
              "totals": totals, "tests": dict(sorted(result.record.items()))}
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, "x", encoding="utf-8") as handle:      # create-only: each run is a new record
        json.dump(record, handle, indent=1, sort_keys=True)
        handle.write("\n")
    print(json.dumps({"out": out, "totals": totals, "seconds": record["seconds"]}))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
