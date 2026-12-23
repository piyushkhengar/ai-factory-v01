# Ticket 001: Implement MOVE.L #imm, Dn (Immediate to Data Register)
- **Target Architecture:** Motorola 68000 (m68k)
- **Reference Manual:** M68000 Family Programmer's Reference Manual

## Objective
Implement decoding and execution for a 32-bit immediate move into a data register (Dn), updating the N and Z condition flags and clearing V and C.

## Allowed Files (Scope)
- `workspace/src/cpu.c` (edit)
- `workspace/tests/test_cpu.c` (edit)
*(Do NOT modify `Makefile`, `cpu.h`, or anything outside `workspace/`.)*

## Technical Contract
- Function signature: `void exec_moveq(CPU *cpu, uint8_t reg, int8_t imm);`
- Sign-extend `imm` (8-bit signed) to 32-bit signed/unsigned and store in `cpu->D[reg]`.
- Flags in `cpu->SR`:
  - `N`: set if result bit 31 is 1, else cleared.
  - `Z`: set if result == 0, else cleared.
  - `V`: always cleared (0).
  - `C`: always cleared (0).

## Acceptance Criteria
1. `./factory/verify.sh` exits with code `0`.
2. Zero compiler warnings under `-Wall -Wextra -Werror`.
3. Unit tests in `test_cpu.c` cover positive, negative, and zero values for `imm`.

## Guardrails
- Max attempts: `5`
- Timeout: `120s`
