#!/usr/bin/env python3
"""Goal-driven spec generator for AI Factory v0.1."""

import argparse
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKSPACE = ROOT / "workspace"
BUILD_ROOT = (WORKSPACE / "build").resolve()
SPECS_DIR = ROOT / "specs"
ORCHESTRATOR = ROOT / "factory" / "orchestrator.py"

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen3.8:27b"
TIMEOUT_SEC = 300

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
- Keep each spec small enough to be implemented and verified in one orchestrator run: target ~50-150 lines of new/modified code and at most 1-2 source files plus 1 test file.
- Cover at most ONE cohesive capability (e.g., 1-3 closely related functions, endpoints, or handlers) per spec. Never bundle multiple distinct subsystems, modes, or operation families into a single spec.
- Include at most 3-5 focused unit test cases per spec.
- Keep the Technical Contract and Acceptance Criteria 100% internally consistent. Never guess or invent unverified constants, schemas, or encodings; if a spec relies on exact values, keep the surface area minimal and verify that every example matches the contract.
- Keep modules small and cohesive; when a new feature represents a distinct responsibility or an existing file grows large, specify separate source and test files and update the build configuration as needed.
- Do not repeat work already covered by existing specs.
"""


def call_ollama(messages: list[dict], timeout: float) -> str:
    payload = {
        "model": MODEL,
        "stream": True,
        "messages": messages,
    }
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.monotonic()
    chunks = []
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        for raw_line in resp:
            if time.monotonic() - t0 > timeout:
                raise TimeoutError("timed out")
            line = raw_line.decode("utf-8").strip()
            if not line:
                continue
            chunk = json.loads(line)
            msg = chunk.get("message", {})
            thinking = msg.get("thinking")
            if thinking:
                print(thinking, end="", flush=True)
            content = msg.get("content")
            if content:
                print(content, end="", flush=True)
                chunks.append(content)
            if chunk.get("done"):
                break
    elapsed = time.monotonic() - t0
    print(f"\n  [ollama] {elapsed:.1f}s")
    return "".join(chunks)


def build_planner_prompt(goal: str, specs_dir: Path, workspace_root: Path, build_root: Path) -> str:
    specs = sorted(specs_dir.glob("*.md"))
    spec_summaries = []
    for s in specs:
        spec_summaries.append(f"## {s.name}\n{s.read_text(encoding='utf-8')}")

    workspace_files = []
    for path in sorted(workspace_root.rglob("*")):
        if not path.is_file():
            continue
        resolved = path.resolve()
        if resolved.is_relative_to(build_root) or ".git" in resolved.parts:
            continue
        rel = path.relative_to(workspace_root).as_posix()
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        workspace_files.append(f"## workspace/{rel}\n{content}")

    specs_block = "\n\n".join(spec_summaries) if spec_summaries else "(none)"
    ws_block = "\n\n".join(workspace_files) if workspace_files else "(empty)"

    return (
        f"# High-Level Goal\n{goal}\n\n"
        f"# Existing Specs\n{specs_block}\n\n"
        f"# Current Workspace\n{ws_block}\n"
    )


def extract_and_write_spec(response: str, specs_dir: Path) -> Path | None:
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

    specs_dir.mkdir(parents=True, exist_ok=True)
    target = (specs_dir / filename).resolve()
    if not target.is_relative_to(specs_dir.resolve()):
        raise ValueError(f"Invalid spec filename: {filename}")
    if target.exists():
        raise ValueError(f"Spec already exists: {filename}")

    target.write_text(match.group(2).strip() + "\n", encoding="utf-8")
    return target


def plan_next(goal: str, specs_dir: Path, workspace_root: Path, build_root: Path) -> Path | None:
    messages = [
        {"role": "system", "content": PLANNER_SYSTEM_PROMPT},
        {"role": "user", "content": build_planner_prompt(goal, specs_dir, workspace_root, build_root)},
    ]
    response = call_ollama(messages, timeout=TIMEOUT_SEC)
    return extract_and_write_spec(response, specs_dir)


def find_next_uncompleted_spec(specs_dir: Path) -> Path | None:
    """Return the first .md spec in specs_dir not recorded in .completed."""
    completed_file = specs_dir / ".completed"
    completed = set(completed_file.read_text(encoding="utf-8").splitlines()) if completed_file.exists() else set()
    for spec_path in sorted(specs_dir.glob("*.md")):
        if spec_path.name not in completed:
            return spec_path
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate next spec from a high-level goal.")
    parser.add_argument("goal", help="High-level goal description (or path to a goal .md file).")
    parser.add_argument("--workspace", default=str(WORKSPACE), help="Path to target workspace directory.")
    parser.add_argument("--specs", default=str(SPECS_DIR), help="Path to specs directory.")
    parser.add_argument("--run", action="store_true", help="Run orchestrator.py on the generated spec.")
    parser.add_argument("--loop", action="store_true", help="Keep planning and running until GOAL_COMPLETE.")
    args = parser.parse_args()

    workspace_root = Path(args.workspace).resolve()
    build_root = (workspace_root / "build").resolve()
    specs_dir = Path(args.specs).resolve()

    goal_path = Path(args.goal)
    goal = goal_path.read_text(encoding="utf-8").strip() if goal_path.is_file() else args.goal

    i = 0
    while True:
        i += 1
        print(f"\n=== Planner Iteration {i} | Model: {MODEL} ===")
        spec_path = find_next_uncompleted_spec(specs_dir) if (args.run or args.loop) else None
        if spec_path is not None:
            print(f"[SPEC] Resuming unimplemented: {spec_path}")
        else:
            try:
                spec_path = plan_next(goal, specs_dir, workspace_root, build_root)
            except Exception as exc:
                print(f"[ERROR] Planner failed: {exc}")
                return 1

            if spec_path is None:
                print("[DONE] Planner reports GOAL_COMPLETE.")
                return 0

            print(f"[SPEC] Generated: {spec_path}")

        if args.run or args.loop:
            proc = subprocess.run(
                [sys.executable, str(ORCHESTRATOR), str(spec_path), "--workspace", str(workspace_root)],
                cwd=str(ROOT),
            )
            if proc.returncode != 0:
                print(f"[STOP] Orchestrator failed on {spec_path.name}.")
                return proc.returncode

        if not args.loop:
            break

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
