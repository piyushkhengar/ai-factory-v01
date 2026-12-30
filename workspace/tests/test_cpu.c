#include <assert.h>
#include <stdio.h>
#include "../src/cpu.h"

int main(void) {
    CPU cpu;

    /* ===== MOVEQ Tests (existing, must still pass) ===== */

    /* --- Test M1: Negative immediate (imm = -1) --- */
    cpu.D[0] = 0;
    cpu.SR = 0;
    exec_moveq(&cpu, 0, -1);
    assert(cpu.D[0] == 0xFFFFFFFFU);
    assert((cpu.SR & SR_N) != 0);
    assert((cpu.SR & SR_Z) == 0);
    assert((cpu.SR & SR_V) == 0);
    assert((cpu.SR & SR_C) == 0);
    printf("Test M1 (moveq imm = -1): PASSED\n");

    /* --- Test M2: Most negative 8-bit (imm = -128) --- */
    cpu.D[1] = 0;
    cpu.SR = 0;
    exec_moveq(&cpu, 1, (int8_t)-128);
    assert(cpu.D[1] == 0xFFFFFF80U);
    assert((cpu.SR & SR_N) != 0);
    assert((cpu.SR & SR_Z) == 0);
    assert((cpu.SR & SR_V) == 0);
    assert((cpu.SR & SR_C) == 0);
    printf("Test M2 (moveq imm = -128): PASSED\n");

    /* --- Test M3: Positive immediate (imm = 1) --- */
    cpu.D[2] = 0;
    cpu.SR = 0;
    exec_moveq(&cpu, 2, 1);
    assert(cpu.D[2] == 1U);
    assert((cpu.SR & SR_N) == 0);
    assert((cpu.SR & SR_Z) == 0);
    assert((cpu.SR & SR_V) == 0);
    assert((cpu.SR & SR_C) == 0);
    printf("Test M3 (moveq imm = 1): PASSED\n");

    /* --- Test M4: Maximum positive 8-bit (imm = 127) --- */
    cpu.D[3] = 0;
    cpu.SR = 0;
    exec_moveq(&cpu, 3, 127);
    assert(cpu.D[3] == 127U);
    assert((cpu.SR & SR_N) == 0);
    assert((cpu.SR & SR_Z) == 0);
    assert((cpu.SR & SR_V) == 0);
    assert((cpu.SR & SR_C) == 0);
    printf("Test M4 (moveq imm = 127): PASSED\n");

    /* --- Test M5: Zero immediate (imm = 0) --- */
    cpu.D[4] = 0xDEADBEEFU;
    cpu.SR = SR_N | SR_V | SR_C;
    exec_moveq(&cpu, 4, 0);
    assert(cpu.D[4] == 0U);
    assert((cpu.SR & SR_N) == 0);
    assert((cpu.SR & SR_Z) != 0);
    assert((cpu.SR & SR_V) == 0);
    assert((cpu.SR & SR_C) == 0);
    printf("Test M5 (moveq imm = 0): PASSED\n");

    /* --- Test M6: Flags correctly cleared when overwriting with non-zero --- */
    cpu.D[5] = 0;
    cpu.SR = SR_N | SR_Z | SR_V | SR_C;
    exec_moveq(&cpu, 5, 42);
    assert(cpu.D[5] == 42U);
    assert((cpu.SR & SR_N) == 0);
    assert((cpu.SR & SR_Z) == 0);
    assert((cpu.SR & SR_V) == 0);
    assert((cpu.SR & SR_C) == 0);
    printf("Test M6 (moveq imm = 42, flags cleared): PASSED\n");

    /* --- Test M7: Negative small value (imm = -1, different reg) --- */
    cpu.D[7] = 0;
    cpu.SR = 0;
    exec_moveq(&cpu, 7, -1);
    assert(cpu.D[7] == 0xFFFFFFFFU);
    assert((cpu.SR & SR_N) != 0);
    assert((cpu.SR & SR_Z) == 0);
    printf("Test M7 (moveq imm = -1, reg 7): PASSED\n");

    /* ===== ADDQ Tests ===== */

    /* --- Test A1: Simple addition, no carry/overflow --- */
    cpu.D[0] = 0;
    cpu.SR = 0;
    exec_addq(&cpu, 0, 1);
    assert(cpu.D[0] == 1U);
    assert((cpu.SR & SR_N) == 0);
    assert((cpu.SR & SR_Z) == 0);
    assert((cpu.SR & SR_V) == 0);
    assert((cpu.SR & SR_C) == 0);
    assert((cpu.SR & SR_X) == 0);
    printf("Test A1 (addq D=0, imm=1 -> D=1, no flags): PASSED\n");

    /* --- Test A2: Carry set, wrap to zero ---
       D=0xFFFFFFFF, imm=1: unsigned overflow (C=1, X=1), result=0 (Z=1, N=0).
       V=0 because old is negative (bit31=1), so no signed overflow. */
    cpu.D[1] = 0xFFFFFFFFU;
    cpu.SR = 0;
    exec_addq(&cpu, 1, 1);
    assert(cpu.D[1] == 0U);
    assert((cpu.SR & SR_C) != 0);
    assert((cpu.SR & SR_X) != 0);
    assert((cpu.SR & SR_V) == 0);
    assert((cpu.SR & SR_N) == 0);
    assert((cpu.SR & SR_Z) != 0);
    printf("Test A2 (addq D=0xFFFFFFFF, imm=1 -> D=0, C=1, X=1, Z=1, V=0): PASSED\n");

    /* --- Test A3: Signed overflow without carry ---
       D=0x7FFFFFFF, imm=1: old is non-negative, result=0x80000000 is negative => V=1.
       No unsigned overflow since 0x7FFFFFFF + 1 < 0x1_0000_0000. */
    cpu.D[2] = 0x7FFFFFFFU;
    cpu.SR = 0;
    exec_addq(&cpu, 2, 1);
    assert(cpu.D[2] == 0x80000000U);
    assert((cpu.SR & SR_V) != 0);
    assert((cpu.SR & SR_N) != 0);
    assert((cpu.SR & SR_C) == 0);
    assert((cpu.SR & SR_X) == 0);
    assert((cpu.SR & SR_Z) == 0);
    printf("Test A3 (addq D=0x7FFFFFFF, imm=1 -> D=0x80000000, V=1, N=1, C=0): PASSED\n");

    /* --- Test A4: imm encoded as 0 means 8 --- */
    cpu.D[3] = 0;
    cpu.SR = 0;
    exec_addq(&cpu, 3, 0);
    assert(cpu.D[3] == 8U);
    assert((cpu.SR & SR_N) == 0);
    assert((cpu.SR & SR_Z) == 0);
    assert((cpu.SR & SR_V) == 0);
    assert((cpu.SR & SR_C) == 0);
    assert((cpu.SR & SR_X) == 0);
    printf("Test A4 (addq D=0, imm=0 -> D=8): PASSED\n");

    /* --- Test A5: Pre-set all flags, verify cleared when no overflow/carry --- */
    cpu.D[4] = 100U;
    cpu.SR = SR_X | SR_C | SR_V | SR_N | SR_Z;
    exec_addq(&cpu, 4, 5);
    assert(cpu.D[4] == 105U);
    assert((cpu.SR & SR_X) == 0);
    assert((cpu.SR & SR_C) == 0);
    assert((cpu.SR & SR_V) == 0);
    assert((cpu.SR & SR_N) == 0);
    assert((cpu.SR & SR_Z) == 0);
    printf("Test A5 (addq D=100, imm=5 -> D=105, all flags cleared): PASSED\n");

    /* --- Test A6: Carry with imm=8 (encoded as 0), wrapping to zero --- */
    cpu.D[5] = 0xFFFFFFF8U;
    cpu.SR = 0;
    exec_addq(&cpu, 5, 0);  /* 0 means 8 */
    assert(cpu.D[5] == 0U);
    assert((cpu.SR & SR_C) != 0);
    assert((cpu.SR & SR_X) != 0);
    assert((cpu.SR & SR_Z) != 0);
    assert((cpu.SR & SR_N) == 0);
    assert((cpu.SR & SR_V) == 0);  /* old is negative, no signed overflow */
    printf("Test A6 (addq D=0xFFFFFFF8, imm=0(8) -> D=0, C=1, X=1, Z=1, V=0): PASSED\n");

    /* --- Test A7: Signed overflow with imm=8 (encoded as 0) --- */
    cpu.D[6] = 0x7FFFFFF8U;
    cpu.SR = 0;
    exec_addq(&cpu, 6, 0);  /* 0 means 8, 0x7FFFFFF8 + 8 = 0x80000000 */
    assert(cpu.D[6] == 0x80000000U);
    assert((cpu.SR & SR_V) != 0);
    assert((cpu.SR & SR_N) != 0);
    assert((cpu.SR & SR_C) == 0);
    assert((cpu.SR & SR_X) == 0);
    assert((cpu.SR & SR_Z) == 0);
    printf("Test A7 (addq D=0x7FFFFFF8, imm=0(8) -> D=0x80000000, V=1, N=1): PASSED\n");

    /* --- Test A8: Verify imm=3 adds 3 --- */
    cpu.D[7] = 10U;
    cpu.SR = 0;
    exec_addq(&cpu, 7, 3);
    assert(cpu.D[7] == 13U);
    assert((cpu.SR & SR_C) == 0);
    assert((cpu.SR & SR_X) == 0);
    assert((cpu.SR & SR_V) == 0);
    assert((cpu.SR & SR_N) == 0);
    assert((cpu.SR & SR_Z) == 0);
    printf("Test A8 (addq D=10, imm=3 -> D=13): PASSED\n");

    /* --- Test A9: N flag set, no overflow, no carry --- */
    cpu.D[0] = 0x80000000U;
    cpu.SR = 0;
    exec_addq(&cpu, 0, 1);
    assert(cpu.D[0] == 0x80000001U);
    assert((cpu.SR & SR_N) != 0);
    assert((cpu.SR & SR_C) == 0);
    assert((cpu.SR & SR_X) == 0);
    assert((cpu.SR & SR_V) == 0);  /* old is negative, result is negative => no V */
    assert((cpu.SR & SR_Z) == 0);
    printf("Test A9 (addq D=0x80000000, imm=1 -> D=0x80000001, N=1, V=0): PASSED\n");

    /* --- Test A10: Z flag cleared when result is non-zero --- */
    cpu.D[2] = 0x100U;
    cpu.SR = SR_Z;
    exec_addq(&cpu, 2, 1);
    assert(cpu.D[2] == 0x101U);
    assert((cpu.SR & SR_Z) == 0);
    printf("Test A10 (addq D=0x100, imm=1 -> D=0x101, Z cleared): PASSED\n");

    /* --- Test A11: X and C always set/cleared together --- */
    cpu.D[0] = 0xFFFFFFFFU;
    cpu.SR = SR_X;  /* X set, C clear initially */
    exec_addq(&cpu, 0, 1);
    assert((cpu.SR & SR_X) != 0);
    assert((cpu.SR & SR_C) != 0);
    printf("Test A11 (X and C set together on carry): PASSED\n");

    cpu.D[0] = 100U;
    cpu.SR = SR_C;  /* C set, X clear initially */
    exec_addq(&cpu, 0, 1);
    assert((cpu.SR & SR_X) == 0);
    assert((cpu.SR & SR_C) == 0);
    printf("Test A12 (X and C cleared together on no carry): PASSED\n");

    printf("ALL TESTS PASSED\n");
    return 0;
}
