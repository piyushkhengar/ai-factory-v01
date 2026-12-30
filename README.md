# AI Factory v0.1

A minimal, local, "dark factory" experiment for turning structured software specifications into verified C11 code—running entirely on Apple Silicon with an open-weight model and a deterministic test oracle.

The target domain for this proving ground is retro CPU emulation (starting with Motorola 68000 instructions), chosen because instruction sets have unambiguous specs and cheap, bit-exact verification.

## Core Principles
- **Separation of concerns:** The factory machinery (`factory/`) is read-only to the agent; generated code is strictly confined to `workspace/`.
- **Closed-loop verification:** Code is never accepted on faith. Every attempt runs through `factory/verify.sh` (strict compilation under `-Wall -Wextra -Werror` plus unit tests) until it passes or hits a hard retry cap.
- **First-principles learning:** Built incrementally from scratch using local inference (no paid APIs, no model training pipelines) to understand agent orchestration, guardrails, and failure modes firsthand.

## Project Structure
- `factory/` — `planner.py` (goal-to-spec generator), `orchestrator.py` (build–test–critic loop), and `verify.sh` (pass/fail oracle).
- `specs/` — Structured Markdown work orders defining scope, technical contracts, and acceptance criteria.
- `workspace/` — Isolated target project where the agent writes code and tests (overridable via `--workspace`).
- `runs/` — Local flight-recorder logs (responses, verify outputs, critic reviews, `summary.json`) per run (gitignored).
- `DESIGN.md` — Architecture notes and agent guardrails.

## Roadmap
1. **Spec & Workspace Foundation** — Repo boundaries, work order template (`specs/001_move_immediate.md`), starter C11 fixture, and `verify.sh` pass/fail oracle.
2. **Local Inference Setup** — Pinned open-weight coding model (`qwen3.8:27b`) running locally via Ollama.
3. **Core Build–Test–Fix Loop** — `factory/orchestrator.py` reads a spec, edits files within `workspace/`, runs `verify.sh`, feeds errors back into the model, and enforces retry/timeout caps.
4. **Multi-Role Review & Observability** — Separate Critic pass inspecting `git diff` against the spec, plus structured `summary.json` saved to `runs/`.
5. **Goal-Driven Planner & Decoupled Workspace** — `factory/planner.py` generates incremental specs from a high-level goal (`--run`, `--loop`), with `--workspace` and `--specs` flags to target external repos.

## Usage
```bash
# Run verification oracle directly
./factory/verify.sh

# Run orchestrator on a single spec
python3 factory/orchestrator.py specs/001_move_immediate.md

# Plan next spec from a goal (and optionally run/loop)
python3 factory/planner.py "Implement m68k ADDQ and ADDI" --loop
```
