#!/usr/bin/env python3
"""Goal-driven spec generator for AI Factory v0.1."""

import argparse
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKSPACE = ROOT / "workspace"
BUILD_ROOT = (WORKSPACE / "build").resolve()
SPECS_DIR = ROOT / "specs"
ORCHESTRATOR = ROOT / "factory" / "orchestrator.py"

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen3.8:27b"
TIMEOUT_SEC = 120
MAX_SPECS = 10

PLANNER_SYSTEM_PROMPT = """You are a principal systems architect in an automated AI factory.
Given a high-level goal, the list of existing specs, and the current workspace/ files, decide the NEXT small, self-contained incremental work order.

If the high-level goal is already fully implemented and tested in workspace/, output ONLY:
GOAL_COMPLETE

Otherwise, output ONLY a single new Markdown specification wrapped in exact tags:

<spec filename="002_short_name.md">
# Spec 002: <Title>
Target Architecture: <architecture if applicable>

## Scope
...

## Technical Contract
...

## Acceptance Criteria
...
</spec>

Rules:
- Pick the next sequential 3-digit number based on existing specs.
- Keep each spec small enough to be implemented and verified in one orchestrator run.
- Keep modules small and cohesive; when a new feature represents a distinct responsibility or an existing file grows large, specify separate source and test files and update the build configuration as needed.
- Do not repeat work already covered by existing specs.
"""


def call_ollama(messages: list[dict], timeout: float) -> str:
    payload = {
        "model": MODEL,
        "stream": False,
        "messages": messages,
    }
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["message"]["content"]


def build_planner_prompt(goal: str) -> str:
    specs = sorted(SPECS_DIR.glob("*.md"))
    spec_summaries = []
    for s in specs:
        spec_summaries.append(f"## {s.name}\n{s.read_text(encoding='utf-8')}")

    workspace_files = []
    for path in sorted(WORKSPACE.rglob("*")):
        if not path.is_file():
            continue
        if path.resolve().is_relative_to(BUILD_ROOT):
            continue
        rel = path.relative_to(ROOT).as_posix()
        workspace_files.append(f"## {rel}\n{path.read_text(encoding='utf-8')}")

    specs_block = "\n\n".join(spec_summaries) if spec_summaries else "(none)"
    ws_block = "\n\n".join(workspace_files) if workspace_files else "(empty)"

    return (
        f"# High-Level Goal\n{goal}\n\n"
        f"# Existing Specs\n{specs_block}\n\n"
        f"# Current Workspace\n{ws_block}\n"
    )


def extract_and_write_spec(response: str) -> Path | None:
    if response.strip().upper().startswith("GOAL_COMPLETE"):
        return None

    match = re.search(
        r'<spec\s+filename="([^"]+)">\s*(.*?)\s*</spec>', response, re.DOTALL
    )
    if not match:
        raise ValueError("Planner did not output GOAL_COMPLETE or a <spec filename=\"...\"> block.")

    filename = Path(match.group(1).strip()).name
    if not filename.endswith(".md"):
        filename += ".md"

    target = (SPECS_DIR / filename).resolve()
    if not target.is_relative_to(SPECS_DIR.resolve()):
        raise ValueError(f"Invalid spec filename: {filename}")
    if target.exists():
        raise ValueError(f"Spec already exists: {filename}")

    target.write_text(match.group(2).strip() + "\n", encoding="utf-8")
    return target


def plan_next(goal: str) -> Path | None:
    messages = [
        {"role": "system", "content": PLANNER_SYSTEM_PROMPT},
        {"role": "user", "content": build_planner_prompt(goal)},
    ]
    response = call_ollama(messages, timeout=TIMEOUT_SEC)
    return extract_and_write_spec(response)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate next spec from a high-level goal.")
    parser.add_argument("goal", help="High-level goal description (or path to a goal .md file).")
    parser.add_argument("--run", action="store_true", help="Run orchestrator.py on the generated spec.")
    parser.add_argument("--loop", action="store_true", help="Keep planning and running until GOAL_COMPLETE.")
    args = parser.parse_args()

    goal_path = Path(args.goal)
    goal = goal_path.read_text(encoding="utf-8").strip() if goal_path.is_file() else args.goal

    iterations = MAX_SPECS if args.loop else 1
    for i in range(1, iterations + 1):
        print(f"\n=== Planner Iteration {i}/{iterations} | Model: {MODEL} ===")
        try:
            spec_path = plan_next(goal)
        except Exception as exc:
            print(f"[ERROR] Planner failed: {exc}")
            return 1

        if spec_path is None:
            print("[DONE] Planner reports GOAL_COMPLETE.")
            return 0

        print(f"[SPEC] Generated: {spec_path.relative_to(ROOT)}")

        if args.run or args.loop:
            proc = subprocess.run([sys.executable, str(ORCHESTRATOR), str(spec_path)], cwd=str(ROOT))
            if proc.returncode != 0:
                print(f"[STOP] Orchestrator failed on {spec_path.name}.")
                return proc.returncode

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
