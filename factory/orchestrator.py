#!/usr/bin/env python3
"""Minimal closed-loop build-test-fix orchestrator for AI Factory v0.1."""

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKSPACE = ROOT / "workspace"
VERIFY_SCRIPT = ROOT / "factory" / "verify.sh"
DEFAULT_SPEC = ROOT / "specs" / "001_move_immediate.md"
RUNS_DIR = ROOT / "runs"

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen3.8:27b"
MAX_ATTEMPTS = 5
TIMEOUT_SEC = 900

# Physical boundary: only files inside workspace/ (excluding workspace/build/) may be written.
WORKSPACE_ROOT = WORKSPACE.resolve()
BUILD_ROOT = (WORKSPACE / "build").resolve()

SYSTEM_PROMPT = """You are a precise C11 systems engineer working inside an automated AI factory.
You will be given a technical specification and the current contents of workspace/.

Output ONLY the full contents of the files you are creating or editing, wrapped in exact XML-style tags like this:

<file path="workspace/src/example.c">
...complete file...
</file>

Rules:
- You may create or edit any file inside workspace/ (except workspace/build/).
- Never attempt to modify factory/ or specs/.
- Keep modules small and cohesive; when a new feature represents a distinct responsibility or an existing file grows large, split it into separate source and test files and update the build configuration as needed.
- Follow the spec exactly. Code must compile cleanly with -Wall -Wextra -Werror -std=c11.
- Do not include markdown code fences (```) inside the <file> tags.
- On follow-up attempts, only output <file> blocks for files you are creating or modifying; omit unchanged files.
"""

CRITIC_SYSTEM_PROMPT = """You are a strict C11 code reviewer in an automated AI factory.
You will be given a technical specification and a git diff of changes made to workspace/.

Verify that:
1. The implementation satisfies every requirement and edge case in the specification.
2. The unit tests meaningfully cover the specification.
3. There are no unintended changes, hacks, or missing error/edge-case handling.

Respond starting with either:
APPROVED: <brief one-line confirmation>
or:
CHANGES_REQUESTED:
- <concise, actionable issue 1>
- <concise, actionable issue 2>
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
    with urllib.request.urlopen(req, timeout=min(timeout, 120.0)) as resp:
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


def extract_and_apply_files(
    response: str, workspace_root: Path, build_root: Path
) -> list[str]:
    """Parse <file path="...">...</file> blocks and write only paths inside workspace/."""
    pattern = re.compile(r'<file\s+path="([^"]+)">\s*(.*?)\s*</file>', re.DOTALL)
    updated = []

    for rel_path, content in pattern.findall(response):
        rel_path = rel_path.strip()
        # Support both "workspace/..." relative to ROOT and paths relative to workspace_root
        if rel_path.startswith("workspace/"):
            rel_sub = rel_path[len("workspace/"):]
        else:
            rel_sub = rel_path
        target = (workspace_root / rel_sub).resolve()
        if not target.is_relative_to(workspace_root) or target.is_relative_to(build_root):
            print(f"  [guardrail] Ignored out-of-scope file: {rel_path}")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content.rstrip() + "\n", encoding="utf-8")
        updated.append(target.relative_to(workspace_root).as_posix())

    return updated


def run_verify(workspace_root: Path) -> tuple[bool, str]:
    env = os.environ.copy()
    env["FACTORY_WORKSPACE"] = str(workspace_root)
    proc = subprocess.run(
        [str(VERIFY_SCRIPT)],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
    )
    output = (proc.stdout + "\n" + proc.stderr).strip()
    return proc.returncode == 0, output


def get_workspace_diff(workspace_root: Path) -> str:
    # Stage intent-to-add so newly created (untracked) files appear in git diff.
    subprocess.run(
        ["git", "add", "-N", "."],
        cwd=str(workspace_root),
        capture_output=True,
        text=True,
    )
    proc = subprocess.run(
        ["git", "diff"],
        cwd=str(workspace_root),
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def run_critic(spec_text: str, diff_text: str, timeout: float) -> tuple[bool, str]:
    """Review the workspace diff against the spec using Ollama."""
    messages = [
        {"role": "system", "content": CRITIC_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"# Specification\n{spec_text}\n\n"
                f"# Git Diff (workspace/)\n```diff\n{diff_text}\n```\n"
            ),
        },
    ]
    verdict = call_ollama(messages, timeout=timeout).strip()
    approved = verdict.upper().startswith("APPROVED")
    return approved, verdict


def write_summary(
    run_dir: Path,
    *,
    run_id: str,
    spec_path: Path,
    status: str,
    attempts: int,
    elapsed_sec: float,
    updated_files: list[str],
    critic_verdict: str | None = None,
) -> None:
    summary = {
        "run_id": run_id,
        "spec": (
            spec_path.relative_to(ROOT).as_posix()
            if spec_path.is_relative_to(ROOT)
            else spec_path.as_posix()
        ),
        "model": MODEL,
        "status": status,
        "attempts": attempts,
        "elapsed_sec": round(elapsed_sec, 2),
        "updated_files": updated_files,
        "critic_verdict": critic_verdict,
    }
    (run_dir / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )


def build_initial_prompt(spec_path: Path, workspace_root: Path, build_root: Path) -> str:
    spec = spec_path.read_text(encoding="utf-8")
    sections = [f"# Work Order\n{spec}"]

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
        sections.append(f"# Current workspace/{rel}\n{content}")

    sections.append("Implement the specification and add comprehensive unit tests.")
    return "\n\n".join(sections) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Closed-loop build-test-critic orchestrator.")
    parser.add_argument("spec", nargs="?", default=str(DEFAULT_SPEC), help="Path to spec .md file.")
    parser.add_argument("--workspace", default=str(WORKSPACE), help="Path to target workspace directory.")
    args = parser.parse_args()

    spec_path = Path(args.spec).resolve()
    workspace_root = Path(args.workspace).resolve()
    build_root = (workspace_root / "build").resolve()

    if not spec_path.exists():
        print(f"Spec not found: {spec_path}")
        return 1
    if not workspace_root.is_dir():
        print(f"Workspace not found: {workspace_root}")
        return 1

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    print(f"=== AI Factory Run: {run_id} | Model: {MODEL} | Spec: {spec_path.name} ===")

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_initial_prompt(spec_path, workspace_root, build_root)},
    ]

    start_time = time.monotonic()
    last_updated: list[str] = []
    last_critic: str | None = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        elapsed = time.monotonic() - start_time
        remaining = TIMEOUT_SEC - elapsed
        if remaining <= 0:
            print(f"\n[STOP] Wall-clock timeout ({TIMEOUT_SEC}s) reached.")
            write_summary(
                run_dir,
                run_id=run_id,
                spec_path=spec_path,
                status="timeout",
                attempts=attempt - 1,
                elapsed_sec=elapsed,
                updated_files=last_updated,
                critic_verdict=last_critic,
            )
            return 1

        print(f"\n--- Attempt {attempt}/{MAX_ATTEMPTS} ---")
        try:
            response = call_ollama(messages, timeout=remaining)
        except Exception as exc:
            print(f"[ERROR] Ollama request failed: {exc}")
            (run_dir / f"attempt_{attempt}_error.txt").write_text(str(exc), encoding="utf-8")
            write_summary(
                run_dir,
                run_id=run_id,
                spec_path=spec_path,
                status="error",
                attempts=attempt,
                elapsed_sec=time.monotonic() - start_time,
                updated_files=last_updated,
                critic_verdict=last_critic,
            )
            return 1

        (run_dir / f"attempt_{attempt}_response.txt").write_text(response, encoding="utf-8")
        messages.append({"role": "assistant", "content": response})

        updated = extract_and_apply_files(response, workspace_root, build_root)
        if not updated:
            feedback = (
                "No valid <file path=\"...\"> blocks found for files inside workspace/. "
                "Please output the full files using those exact tags."
            )
            print(f"  [parse] {feedback}")
            messages.append({"role": "user", "content": feedback})
            continue

        last_updated = updated
        print(f"  [edit] Updated: {', '.join(updated)}")
        passed, verify_out = run_verify(workspace_root)
        (run_dir / f"attempt_{attempt}_verify.txt").write_text(verify_out, encoding="utf-8")

        if not passed:
            print("  [FAIL] verify.sh failed. Feeding errors back to model...")
            messages.append({
                "role": "user",
                "content": (
                    f"Verification failed with the following output:\n\n{verify_out}\n\n"
                    "Fix the issue and return the complete updated <file> blocks."
                ),
            })
            continue

        print(f"  [PASS] verify.sh exited 0 on attempt {attempt}. Running critic review...")
        remaining = TIMEOUT_SEC - (time.monotonic() - start_time)
        if remaining <= 0:
            print(f"\n[STOP] Wall-clock timeout ({TIMEOUT_SEC}s) reached before critic review.")
            write_summary(
                run_dir,
                run_id=run_id,
                spec_path=spec_path,
                status="timeout",
                attempts=attempt,
                elapsed_sec=time.monotonic() - start_time,
                updated_files=last_updated,
                critic_verdict=last_critic,
            )
            return 1

        diff_text = get_workspace_diff(workspace_root)
        spec_text = spec_path.read_text(encoding="utf-8")
        try:
            approved, verdict = run_critic(spec_text, diff_text, timeout=remaining)
        except Exception as exc:
            print(f"[ERROR] Critic request failed: {exc}")
            (run_dir / f"attempt_{attempt}_critic_error.txt").write_text(str(exc), encoding="utf-8")
            write_summary(
                run_dir,
                run_id=run_id,
                spec_path=spec_path,
                status="error",
                attempts=attempt,
                elapsed_sec=time.monotonic() - start_time,
                updated_files=last_updated,
                critic_verdict=last_critic,
            )
            return 1
        last_critic = verdict
        (run_dir / f"attempt_{attempt}_critic.txt").write_text(verdict, encoding="utf-8")

        if approved:
            elapsed = time.monotonic() - start_time
            print(f"  [CRITIC] Approved ({elapsed:.1f}s).")
            write_summary(
                run_dir,
                run_id=run_id,
                spec_path=spec_path,
                status="passed",
                attempts=attempt,
                elapsed_sec=elapsed,
                updated_files=last_updated,
                critic_verdict=verdict,
            )
            completed_file = spec_path.parent / ".completed"
            existing = set(completed_file.read_text(encoding="utf-8").splitlines()) if completed_file.exists() else set()
            if spec_path.name not in existing:
                with completed_file.open("a", encoding="utf-8") as f:
                    f.write(f"{spec_path.name}\n")
            print(f"  [logs] Saved to {run_dir.relative_to(ROOT)}")
            return 0

        print("  [CRITIC] Changes requested. Feeding review back to model...")
        messages.append({
            "role": "user",
            "content": (
                f"verify.sh passed, but the code review flagged issues:\n\n{verdict}\n\n"
                "Address the review feedback and return the complete updated <file> blocks."
            ),
        })

    elapsed = time.monotonic() - start_time
    write_summary(
        run_dir,
        run_id=run_id,
        spec_path=spec_path,
        status="max_attempts",
        attempts=MAX_ATTEMPTS,
        elapsed_sec=elapsed,
        updated_files=last_updated,
        critic_verdict=last_critic,
    )
    print(f"\n[STOP] Reached max attempts ({MAX_ATTEMPTS}). Logs saved to {run_dir.relative_to(ROOT)}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
