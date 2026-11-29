#!/usr/bin/env python3
"""Run trigger evaluation for a skill description.

Tests whether a skill's description causes Claude to trigger (read the skill)
for a set of queries. Outputs results as JSON.
"""

import argparse
import json
import os
import select
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import nullcontext
from pathlib import Path

from scripts.utils import parse_skill_md


def find_project_root() -> Path:
    """Find the project root by walking up from cwd looking for .claude/.

    Mimics how Claude Code discovers its project root, so the command file
    we create ends up where claude -p will look for it.
    """
    current = Path.cwd()
    for parent in [current, *current.parents]:
        if (parent / ".claude").is_dir():
            return parent
    return current


def load_eval_set(path: Path) -> list[dict]:
    """Resolve optional fixture directories relative to the eval set file."""
    eval_set = json.loads(path.read_text())
    for item in eval_set:
        if "fixture" in item:
            fixture = (path.parent / item["fixture"]).resolve()
            if not fixture.is_dir():
                raise ValueError(f"Fixture directory does not exist: {fixture}")
            item["fixture"] = str(fixture)
    return eval_set


def run_single_query(
    query: str,
    skill_name: str,
    skill_description: str,
    timeout: int,
    project_root: str,
    model: str | None = None,
    fixture: str | None = None,
) -> bool:
    """Evaluate a query, with a fresh working copy when it uses a fixture."""
    workspace = tempfile.TemporaryDirectory() if fixture else nullcontext(project_root)
    with workspace as query_root:
        if fixture:
            shutil.copytree(fixture, query_root, dirs_exist_ok=True)
        return _run_cli(query, skill_name, skill_description, timeout, query_root, model)


def _run_cli(
    query: str,
    skill_name: str,
    skill_description: str,
    timeout: int,
    project_root: str,
    model: str | None,
) -> bool:
    unique_id = uuid.uuid4().hex[:8]
    clean_name = f"{skill_name}-skill-{unique_id}"
    project_commands_dir = Path(project_root) / ".claude" / "commands"
    command_file = project_commands_dir / f"{clean_name}.md"

    try:
        project_commands_dir.mkdir(parents=True, exist_ok=True)
        # Use YAML block scalar to avoid breaking on quotes in description
        indented_desc = "\n  ".join(skill_description.split("\n"))
        command_content = (
            f"---\n"
            f"description: |\n"
            f"  {indented_desc}\n"
            f"---\n\n"
            f"# {skill_name}\n\n"
            f"This skill handles: {skill_description}\n"
        )
        command_file.write_text(command_content)

        cmd = [
            "claude",
            "-p", query,
            "--output-format", "stream-json",
            "--verbose",
            "--include-partial-messages",
        ]
        if model:
            cmd.extend(["--model", model])

        # Remove CLAUDECODE env var to allow nesting claude -p inside a
        # Claude Code session. The guard is for interactive terminal conflicts;
        # programmatic subprocess usage is safe.
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}

        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            cwd=project_root,
            env=env,
        )

        deadline = time.monotonic() + timeout
        buffer = b""
        pending: dict[int, tuple[str, str, dict]] = {}

        def matches(tool_name: str, tool_input: dict) -> bool:
            if tool_name == "Skill":
                return (tool_input.get("skill") or "").rsplit(":", 1)[-1] == clean_name
            if tool_name == "Read":
                return Path(tool_input.get("file_path") or "").name == command_file.name
            return False

        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([process.stdout], [], [], remaining)[0]:
                    raise TimeoutError(f"Claude CLI timed out after {timeout}s")

                chunk = os.read(process.stdout.fileno(), 8192)
                lines = (buffer + chunk).split(b"\n")
                buffer = lines.pop() if chunk else b""

                for line in lines:
                    try:
                        event = json.loads(line)
                    except (ValueError, UnicodeDecodeError):
                        continue
                    if not isinstance(event, dict):
                        continue

                    if event.get("type") == "stream_event":
                        stream = event["event"]
                        kind = stream.get("type")
                        index = stream.get("index", 0)
                        if kind == "content_block_start":
                            block = stream["content_block"]
                            name = block.get("name")
                            if block.get("type") == "tool_use" and name in ("Skill", "Read"):
                                pending[index] = (name, "", block.get("input", {}))
                        elif kind == "content_block_delta" and index in pending:
                            delta = stream["delta"]
                            if delta.get("type") == "input_json_delta":
                                name, partial, initial = pending[index]
                                pending[index] = (name, partial + delta["partial_json"], initial)
                        elif kind == "content_block_stop" and index in pending:
                            name, partial, initial = pending.pop(index)
                            try:
                                tool_input = json.loads(partial) if partial else initial
                            except ValueError:
                                continue
                            if isinstance(tool_input, dict) and matches(name, tool_input):
                                return True
                        elif kind == "message_stop":
                            pending.clear()

                    elif event.get("type") == "assistant":
                        for item in event["message"].get("content", []):
                            if item.get("type") == "tool_use" and matches(
                                item.get("name"), item.get("input", {})
                            ):
                                return True

                    elif event.get("type") == "result":
                        if event.get("is_error") or event.get("subtype") != "success":
                            raise RuntimeError(f"Claude CLI returned an error result ({event.get('subtype')})")
                        return False

                if not chunk:
                    status = process.wait(timeout=max(0, deadline - time.monotonic()))
                    raise RuntimeError(f"Claude CLI ended without a result (exit status {status})")
        except subprocess.TimeoutExpired as error:
            raise TimeoutError(f"Claude CLI timed out after {timeout}s") from error
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()
            process.stdout.close()
    finally:
        if command_file.exists():
            command_file.unlink()


def run_eval(
    eval_set: list[dict],
    skill_name: str,
    description: str,
    num_workers: int,
    timeout: int,
    project_root: Path,
    runs_per_query: int = 1,
    trigger_threshold: float = 0.5,
    model: str | None = None,
) -> dict:
    """Run the full eval set and return results."""
    results = []
    query_triggers: list[list[bool]] = [[] for _ in eval_set]
    query_errors: list[list[dict]] = [[] for _ in eval_set]

    with ProcessPoolExecutor(max_workers=num_workers) as executor:
        future_to_info = {}
        for query_idx, item in enumerate(eval_set):
            for run_idx in range(runs_per_query):
                future = executor.submit(
                    run_single_query,
                    item["query"],
                    skill_name,
                    description,
                    timeout,
                    str(project_root),
                    model,
                    item.get("fixture"),
                )
                future_to_info[future] = (query_idx, run_idx)

        for future in as_completed(future_to_info):
            query_idx, run_idx = future_to_info[future]
            error = future.exception()
            if error is None:
                query_triggers[query_idx].append(future.result())
                continue
            kind = "timeout" if isinstance(error, TimeoutError) else "error"
            query_errors[query_idx].append({
                "run": run_idx + 1,
                "type": kind,
                "message": str(error),
            })

    for query_idx, item in enumerate(eval_set):
        triggers = query_triggers[query_idx]
        errors = sorted(query_errors[query_idx], key=lambda error: error["run"])
        trigger_rate = sum(triggers) / len(triggers) if triggers else None
        should_trigger = item["should_trigger"]
        did_pass = None
        if not errors and trigger_rate is not None:
            did_pass = (trigger_rate >= trigger_threshold) == should_trigger
        results.append({
            "query": item["query"],
            "should_trigger": should_trigger,
            "trigger_rate": trigger_rate,
            "triggers": sum(triggers),
            "runs": len(triggers),
            "errors": errors,
            "pass": did_pass,
        })
        if "fixture" in item:
            results[-1]["fixture"] = item["fixture"]

    passed = sum(r["pass"] is True for r in results)
    failed = sum(r["pass"] is False for r in results)
    total = len(results)

    return {
        "skill_name": skill_name,
        "description": description,
        "results": results,
        "summary": {
            "total": total,
            "passed": passed,
            "failed": failed,
            "incomplete": total - passed - failed,
        },
    }


def main():
    parser = argparse.ArgumentParser(description="Run trigger evaluation for a skill description")
    parser.add_argument("--eval-set", required=True, help="Path to eval set JSON file")
    parser.add_argument("--skill-path", required=True, help="Path to skill directory")
    parser.add_argument("--description", default=None, help="Override description to test")
    parser.add_argument("--num-workers", type=int, default=10, help="Number of parallel workers")
    parser.add_argument("--timeout", type=int, default=30, help="Timeout per query in seconds")
    parser.add_argument("--runs-per-query", type=int, default=3, help="Number of runs per query")
    parser.add_argument("--trigger-threshold", type=float, default=0.5, help="Trigger rate threshold")
    parser.add_argument("--model", default=None, help="Model to use for claude -p (default: user's configured model)")
    parser.add_argument("--verbose", action="store_true", help="Print progress to stderr")
    args = parser.parse_args()

    eval_set = load_eval_set(Path(args.eval_set))
    skill_path = Path(args.skill_path)

    if not (skill_path / "SKILL.md").exists():
        print(f"Error: No SKILL.md found at {skill_path}", file=sys.stderr)
        sys.exit(1)

    name, original_description, _ = parse_skill_md(skill_path)
    description = args.description or original_description
    project_root = find_project_root()

    if args.verbose:
        print(f"Evaluating: {description}", file=sys.stderr)

    output = run_eval(
        eval_set=eval_set,
        skill_name=name,
        description=description,
        num_workers=args.num_workers,
        timeout=args.timeout,
        project_root=project_root,
        runs_per_query=args.runs_per_query,
        trigger_threshold=args.trigger_threshold,
        model=args.model,
    )

    if args.verbose:
        summary = output["summary"]
        print(f"Results: {summary['passed']}/{summary['total']} passed", file=sys.stderr)
        for r in output["results"]:
            status = "INCOMPLETE" if r["pass"] is None else "PASS" if r["pass"] else "FAIL"
            rate_str = f"{r['triggers']}/{r['runs']}"
            print(f"  [{status}] rate={rate_str} expected={r['should_trigger']}: {r['query'][:70]}", file=sys.stderr)

    print(json.dumps(output, indent=2))
    if output["summary"]["incomplete"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
