#!/usr/bin/env python3
"""Minimal closed-loop build-test-fix orchestrator for AI Factory v0.1."""

import json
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
TIMEOUT_SEC = 120

# Physical boundary: only these files may be overwritten by the agent.
ALLOWED_FILES = [
    WORKSPACE / "src" / "cpu.c",
    WORKSPACE / "tests" / "test_cpu.c",
]

SYSTEM_PROMPT = """You are a precise C11 systems engineer working inside an automated AI factory.
You will be given a technical specification, read-only header context, and the current contents of editable files.

Output ONLY the full updated contents of the files you are editing, wrapped in exact XML-style tags like this:

<file path="workspace/src/cpu.c">
...complete C file...
</file>

<file path="workspace/tests/test_cpu.c">
...complete C file...
</file>

Rules:
- Only edit workspace/src/cpu.c and workspace/tests/test_cpu.c.
- Follow the spec exactly. Code must compile cleanly with -Wall -Wextra -Werror -std=c11.
- Do not include markdown code fences (```) inside the <file> tags.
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


def extract_and_apply_files(response: str) -> list[str]:
    """Parse <file path="...">...</file> blocks and write only allowlisted paths."""
    pattern = re.compile(r'<file\s+path="([^"]+)">\s*(.*?)\s*</file>', re.DOTALL)
    allowed_rel = {p.relative_to(ROOT).as_posix(): p for p in ALLOWED_FILES}
    updated = []

    for rel_path, content in pattern.findall(response):
        rel_path = rel_path.strip()
        if rel_path not in allowed_rel:
            print(f"  [guardrail] Ignored out-of-scope file: {rel_path}")
            continue
        target = allowed_rel[rel_path]
        target.write_text(content.rstrip() + "\n", encoding="utf-8")
        updated.append(rel_path)

    return updated


def run_verify() -> tuple[bool, str]:
    proc = subprocess.run(
        [str(VERIFY_SCRIPT)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    output = (proc.stdout + "\n" + proc.stderr).strip()
    return proc.returncode == 0, output


def build_initial_prompt(spec_path: Path) -> str:
    spec = spec_path.read_text(encoding="utf-8")
    cpu_h = (WORKSPACE / "src" / "cpu.h").read_text(encoding="utf-8")
    cpu_c = (WORKSPACE / "src" / "cpu.c").read_text(encoding="utf-8")
    test_c = (WORKSPACE / "tests" / "test_cpu.c").read_text(encoding="utf-8")

    return f"""# Work Order
{spec}

# Read-Only Context: workspace/src/cpu.h
{cpu_h}

# Current workspace/src/cpu.c
{cpu_c}

# Current workspace/tests/test_cpu.c
{test_c}

Implement the specification and add unit tests covering positive, negative, and zero values for imm.
"""


def main() -> int:
    spec_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SPEC
    if not spec_path.exists():
        print(f"Spec not found: {spec_path}")
        return 1

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    print(f"=== AI Factory Run: {run_id} | Model: {MODEL} | Spec: {spec_path.name} ===")

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_initial_prompt(spec_path)},
    ]

    start_time = time.monotonic()

    for attempt in range(1, MAX_ATTEMPTS + 1):
        elapsed = time.monotonic() - start_time
        remaining = TIMEOUT_SEC - elapsed
        if remaining <= 0:
            print(f"\n[STOP] Wall-clock timeout ({TIMEOUT_SEC}s) reached.")
            return 1

        print(f"\n--- Attempt {attempt}/{MAX_ATTEMPTS} ---")
        try:
            response = call_ollama(messages, timeout=remaining)
        except Exception as exc:
            print(f"[ERROR] Ollama request failed: {exc}")
            (run_dir / f"attempt_{attempt}_error.txt").write_text(str(exc), encoding="utf-8")
            return 1

        (run_dir / f"attempt_{attempt}_response.txt").write_text(response, encoding="utf-8")
        messages.append({"role": "assistant", "content": response})

        updated = extract_and_apply_files(response)
        if not updated:
            feedback = (
                "No valid <file path=\"...\"> blocks found for allowed files "
                "(workspace/src/cpu.c, workspace/tests/test_cpu.c). Please output the full files using those exact tags."
            )
            print(f"  [parse] {feedback}")
            messages.append({"role": "user", "content": feedback})
            continue

        print(f"  [edit] Updated: {', '.join(updated)}")
        passed, verify_out = run_verify()
        (run_dir / f"attempt_{attempt}_verify.txt").write_text(verify_out, encoding="utf-8")

        if passed:
            print(f"  [PASS] verify.sh exited 0 on attempt {attempt} ({time.monotonic() - start_time:.1f}s).")
            print(f"  [logs] Saved to {run_dir.relative_to(ROOT)}")
            return 0

        print("  [FAIL] verify.sh failed. Feeding errors back to model...")
        messages.append({
            "role": "user",
            "content": (
                f"Verification failed with the following output:\n\n{verify_out}\n\n"
                "Fix the issue and return the complete updated <file> blocks."
            ),
        })

    print(f"\n[STOP] Reached max attempts ({MAX_ATTEMPTS}). Logs saved to {run_dir.relative_to(ROOT)}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
