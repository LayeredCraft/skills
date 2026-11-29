import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.improve_description import improve_description
from scripts.run_eval import load_eval_set, run_eval, run_single_query

FAKE_CLAUDE = """#!/usr/bin/env python3
import json
import sys
import time
from pathlib import Path

def emit(event_type, **fields):
    print(json.dumps({"type": event_type, **fields}), flush=True)

def stream(event_type, **fields):
    emit("stream_event", event={"type": event_type, **fields})

name = next(Path(".claude/commands").glob("*.md")).stem
query = sys.argv[sys.argv.index("-p") + 1]
if query == "timeout":
    time.sleep(10)
elif query == "exit":
    sys.exit(2)
elif query == "error":
    emit("result", subtype="error_during_execution", is_error=True)
elif query == "stream":
    stream("content_block_start", index=0, content_block={"type": "tool_use", "name": "Bash"})
    stream("content_block_stop", index=0)
    stream("message_stop")
    stream("content_block_start", index=0, content_block={"type": "tool_use", "name": "Skill"})
    arguments = json.dumps({"skill": name})
    for fragment in (arguments[:17], arguments[17:]):
        stream("content_block_delta", index=0, delta={"type": "input_json_delta", "partial_json": fragment})
    stream("content_block_stop", index=0)
elif query == "review" or (query == "fixture" and Path("plan.md").exists()):
    if query == "fixture":
        Path("plan.md").unlink()
    emit("assistant", message={"content": [
        {"type": "tool_use", "name": "Read", "input": {"file_path": "Rules.csproj"}},
        {"type": "tool_use", "name": "Skill", "input": {"skill": name}},
    ]})
    emit("result", subtype="success")
else:
    stream("content_block_start", index=0, content_block={
        "type": "tool_use", "name": "Read", "input": {"file_path": "Rules.csproj"},
    })
    stream("content_block_stop", index=0)
    stream("message_stop")
    emit("result", subtype="success")
"""


class TriggerEvalTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        fake_claude = self.root / "claude"
        fake_claude.write_text(FAKE_CLAUDE)
        fake_claude.chmod(0o755)
        self.enterContext(patch.dict(os.environ, PATH=f"{self.root}{os.pathsep}{os.environ['PATH']}"))

    def query(self, name, timeout=3):
        return run_single_query(name, "example", "Example skill", timeout, str(self.root))

    def test_reads_after_other_tools_and_before_normal_result(self):
        self.assertTrue(self.query("stream"))
        self.assertTrue(self.query("review"))
        self.assertFalse(self.query("miss"))
        self.assertEqual(list((self.root / ".claude/commands").glob("*.md")), [])

    def test_cli_errors_and_timeout_are_not_misses(self):
        with self.assertRaisesRegex(RuntimeError, "without a result"):
            self.query("exit")
        with self.assertRaisesRegex(RuntimeError, "error result"):
            self.query("error")
        with self.assertRaises(TimeoutError):
            self.query("timeout", 0.1)

    def test_fixtures_are_resolved_and_copied_per_run(self):
        fixture = self.root / "context"
        fixture.mkdir()
        (fixture / "plan.md").write_text("Plan")
        eval_path = self.root / "eval.json"
        eval_path.write_text(json.dumps([
            {"query": "fixture", "should_trigger": True, "fixture": "context"},
            {"query": "fixture", "should_trigger": False},
        ]))
        result = run_eval(load_eval_set(eval_path), "example", "Example skill", 2, 3, self.root, runs_per_query=2)
        self.assertEqual([item["triggers"] for item in result["results"]], [2, 0])
        self.assertEqual(result["summary"], {"total": 2, "passed": 2, "failed": 0, "incomplete": 0})
        self.assertTrue((fixture / "plan.md").exists())

    def test_failed_negative_query_is_incomplete(self):
        result = run_eval(
            [{"query": "error", "should_trigger": False}],
            "example", "Example skill", 1, 3, self.root,
        )
        case = result["results"][0]
        self.assertIsNone(case["pass"])
        self.assertIsNone(case["trigger_rate"])
        self.assertEqual(case["errors"][0]["type"], "error")
        self.assertEqual(result["summary"]["incomplete"], 1)
        with self.assertRaisesRegex(ValueError, "incomplete trigger evaluations"):
            improve_description("example", "", "Example skill", result, [], "unused")


if __name__ == "__main__":
    unittest.main()
