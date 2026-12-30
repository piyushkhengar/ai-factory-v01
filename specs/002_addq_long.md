# Spec 002: Implement ADDQ.L #n, Dn (Add Small Immediate to Data Register, Long Size)
Target Architecture: Motorola 68000 (m68k)

## Scope
Implement decoding-free execution of the `ADDQ.L #n, Dn` instruction where `n` is a 3-bit unsigned immediate (1–8). The operation adds `n` to `cpu->D[dn]` and updates the X, C, V, N, and Z condition-code flags in `cpu->SR`. Only the `.L` (32-bit long) size and data-register destination are in scope; `.B`, `.W`, and address-register targets are deferred to later specs.

Allowed files (edit only):
- `workspace/src/cpu.c`
- `workspace/src/cpu.h`
- `workspace/tests/test_cpu.c`

Do NOT modify `Makefile`, `factory/`, or anything outside `workspace/`.

## Technical Contract

Add the following to `cpu.h`:
```c
void exec_addq(CPU *cpu, uint8_t reg, uint8_t imm);
```

Semantics of `exec_addq`:
- `reg` selects `cpu->D[reg]` (0–7).
- `imm` holds the 3-bit immediate value 1–8 (bits [2:0] of the opcode's `dddd` field; a value of 0 is treated as 8, matching m68k hardware).
- Compute: `result = cpu->D[reg] + imm` (32-bit unsigned addition).
- Store `result` back into `cpu->D[reg]`.

Flags updated in `cpu->SR`:
- **X (extend)** and **C (carry)**: set together if a carry out of bit 31 occurred (i.e., unsigned overflow: `old + imm > 0xFFFFFFFF`). Both X and C are always set or cleared together for ADDQ.
- **V (overflow)**: set if signed overflow occurred. Signed overflow when both `old` and `imm` are non-negative but `result` is negative, OR both are negative but `result` is non-negative. Since `imm` is 1–8 (always non-negative in 32-bit interpretation), V is set iff `old` is non-negative (bit 31 == 0) AND `result` is negative (bit 31 == 1).
- **N**: set if `result` bit 31 == 1, else cleared.
- **Z**: set if `result == 0`, else cleared.
- Flags not mentioned (none here for ADDQ.L) are left unchanged.

Note: `SR_X` and `SR_C` bits must be defined. Add `#define SR_X (1 << 4)` to `cpu.h` (bit 4 of SR; C is bit 0, V is bit 1, Z is bit 2, N is bit 3, X is bit 4 per m68k SR layout).

## Acceptance Criteria
1. `make build && ./build/test_cpu` exits with code `0` and prints `ALL TESTS PASSED`.
2. Zero compiler warnings under `-Wall -Wextra -Werror`.
3. Unit tests in `test_cpu.c` cover at minimum:
   - Simple addition with no carry/overflow (e.g., D=0, imm=1 → D=1, all flags clear).
   - Carry set (e.g., D=0xFFFFFFFF, imm=1 → D=0, C=1, X=1, V=1, Z=1).
   - Signed overflow without carry (e.g., D=0x7FFFFFFF, imm=1 → D=0x80000000, V=1, N=1, C=0).
   - `imm` encoded as 0 meaning 8 (e.g., D=0, imm=0 → D=8).
   - Flags correctly cleared when no overflow/carry (pre-set X,C,V,N,Z then verify cleared).
   - Existing MOVEQ tests still pass unchanged.

## Guardrails
- Max attempts: `5`
- Timeout: `120s`
