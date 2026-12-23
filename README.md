# AI Factory v0.1

A minimal, local, "dark factory" experiment for turning structured software specifications into verified C11 code—running entirely on Apple Silicon with an open-weight model and a deterministic test oracle.

The target domain for this proving ground is retro CPU emulation (starting with Motorola 68000 instructions), chosen because instruction sets have unambiguous specs and cheap, bit-exact verification.

## Core Principles
- **Separation of concerns:** The factory machinery (`factory/`) is read-only to the agent; generated code is strictly confined to `workspace/`.
- **Closed-loop verification:** Code is never accepted on faith. Every attempt runs through `factory/verify.sh` (strict compilation under `-Wall -Wextra -Werror` plus unit tests) until it passes or hits a hard retry cap.
- **First-principles learning:** Built incrementally from scratch using local inference (no paid APIs, no model training pipelines) to understand agent orchestration, guardrails, and failure modes firsthand.

## Project Structure
- `factory/` — Orchestrator loop, system prompts, and `verify.sh` verification oracle.
- `specs/` — Structured Markdown work orders defining scope, technical contracts, and acceptance criteria.
- `workspace/` — Isolated C11 project where the agent writes code and tests.
- `runs/` — Local flight-recorder logs (prompts, compiler/test outputs, diffs) per run (gitignored).
- `DESIGN.md` — Architecture notes and agent guardrails.

## Roadmap
1. **Spec & Workspace Foundation** *(current)* — Define the repo boundaries, work order template (`specs/001_move_immediate.md`), starter C11 fixture, and working `verify.sh` pass/fail oracle.
2. **Local Inference Setup** — Run a pinned open-weight coding model locally (e.g., via Ollama) and benchmark throughput and reliability on C tasks.
3. **Core Build–Test–Fix Loop** — Implement `factory/orchestrator.py` to read a spec, edit files within `workspace/`, run `verify.sh`, feed errors back into the model, and enforce hard retry and timeout caps.
4. **Multi-Role Review & Observability** — Add a separate critique pass inspecting the final `git diff` against the spec, plus structured per-run summaries saved to `runs/`.
5. **Ticket Decomposition & Queue Runner** — Accept one high-level spec, break it into ordered sub-tickets, and execute them autonomously on isolated branches.

## Running the Verification Oracle
```bash
./factory/verify.sh
