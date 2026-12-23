#include <assert.h>
#include <stdio.h>
#include "../src/cpu.h"

int main(void) {
    CPU cpu;

    /* --- Test 1: Negative immediate (imm = -1) --- */
    cpu.D[0] = 0;
    cpu.SR = 0;
    exec_moveq(&cpu, 0, -1);
    assert(cpu.D[0] == 0xFFFFFFFFU);
    assert((cpu.SR & SR_N) != 0);
    assert((cpu.SR & SR_Z) == 0);
    assert((cpu.SR & SR_V) == 0);
    assert((cpu.SR & SR_C) == 0);
    printf("Test 1 (imm = -1): PASSED\n");

    /* --- Test 2: Most negative 8-bit (imm = -128) --- */
    cpu.D[1] = 0;
    cpu.SR = 0;
    exec_moveq(&cpu, 1, (int8_t)-128);
    assert(cpu.D[1] == 0xFFFFFF80U);
    assert((cpu.SR & SR_N) != 0);
    assert((cpu.SR & SR_Z) == 0);
    assert((cpu.SR & SR_V) == 0);
    assert((cpu.SR & SR_C) == 0);
    printf("Test 2 (imm = -128): PASSED\n");

    /* --- Test 3: Positive immediate (imm = 1) --- */
    cpu.D[2] = 0;
    cpu.SR = 0;
    exec_moveq(&cpu, 2, 1);
    assert(cpu.D[2] == 1U);
    assert((cpu.SR & SR_N) == 0);
    assert((cpu.SR & SR_Z) == 0);
    assert((cpu.SR & SR_V) == 0);
    assert((cpu.SR & SR_C) == 0);
    printf("Test 3 (imm = 1): PASSED\n");

    /* --- Test 4: Maximum positive 8-bit (imm = 127) --- */
    cpu.D[3] = 0;
    cpu.SR = 0;
    exec_moveq(&cpu, 3, 127);
    assert(cpu.D[3] == 127U);
    assert((cpu.SR & SR_N) == 0);
    assert((cpu.SR & SR_Z) == 0);
    assert((cpu.SR & SR_V) == 0);
    assert((cpu.SR & SR_C) == 0);
    printf("Test 4 (imm = 127): PASSED\n");

    /* --- Test 5: Zero immediate (imm = 0) --- */
    cpu.D[4] = 0xDEADBEEFU;
    cpu.SR = SR_N | SR_V | SR_C;  /* pre-set flags that must be cleared */
    exec_moveq(&cpu, 4, 0);
    assert(cpu.D[4] == 0U);
    assert((cpu.SR & SR_N) == 0);
    assert((cpu.SR & SR_Z) != 0);
    assert((cpu.SR & SR_V) == 0);
    assert((cpu.SR & SR_C) == 0);
    printf("Test 5 (imm = 0): PASSED\n");

    /* --- Test 6: Flags correctly cleared when overwriting with non-zero --- */
    cpu.D[5] = 0;
    cpu.SR = SR_N | SR_Z | SR_V | SR_C;  /* all flags set */
    exec_moveq(&cpu, 5, 42);
    assert(cpu.D[5] == 42U);
    assert((cpu.SR & SR_N) == 0);
    assert((cpu.SR & SR_Z) == 0);
    assert((cpu.SR & SR_V) == 0);
    assert((cpu.SR & SR_C) == 0);
    printf("Test 6 (imm = 42, flags cleared): PASSED\n");

    /* --- Test 7: Negative small value (imm = -1, different reg) --- */
    cpu.D[7] = 0;
    cpu.SR = 0;
    exec_moveq(&cpu, 7, -1);
    assert(cpu.D[7] == 0xFFFFFFFFU);
    assert((cpu.SR & SR_N) != 0);
    assert((cpu.SR & SR_Z) == 0);
    printf("Test 7 (imm = -1, reg 7): PASSED\n");

    printf("ALL TESTS PASSED\n");
    return 0;
}
