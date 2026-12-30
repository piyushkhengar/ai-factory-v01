# AI Factory v0.1 — Design & Architecture

## Goal
Build a minimal, local, "dark AI factory" on an Apple Silicon MacBook Pro (M3 Max, 36 GB RAM) using an open-weight model (e.g., via Ollama) and an open-source/lightweight harness—no model training pipelines. Target domain: retro emulation (C).

## Build Order (M1–M4 first)
- **M1: Spec & Repo Template** — Strict Markdown work orders and isolated C workspace.
- **M2: Local Inference Engine** — Ollama/llama.cpp running locally with a pinned coding model.
- **M3: Deterministic Sandbox & Gate** — `factory/verify.sh` compiling with `-Wall -Wextra -Werror` and returning clean pass/fail output.
- **M4: Core Harness** — Unattended loop: Load Spec → Edit Code in `workspace/` → Run `verify.sh` → Inspect Errors → Retry (capped).
- **M5–M6 (Later):** Critic/reviewer pass, structured run logging, and multi-ticket queue decomposer.

## Repo Layout & Boundaries
- `factory/` — Read-only to the agent (orchestrator, `verify.sh`, prompts).
- `specs/` — Structured input work orders (e.g., `001_move_immediate.md`).
- `runs/` — Flight recorder logs per run (prompts, tool calls, compiler/test outputs, diffs).
- `workspace/` — The *only* directory the agent may edit.

## Guardrails
- `factory/` and `specs/` are read-only to the coding agent; writes are confined to `--workspace` (excluding `build/`).
- Hard max retry budget (`MAX_ATTEMPTS = 5`) and wall-clock timeout (`TIMEOUT_SEC = 600`) per run.
- Always run `verify.sh` and the Critic review pass before accepting changes.
