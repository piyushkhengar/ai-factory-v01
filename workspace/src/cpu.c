#include "cpu.h"

void exec_moveq(CPU *cpu, uint8_t reg, int8_t imm) {
    /* Sign-extend 8-bit signed imm to 32-bit */
    int32_t val = (int32_t)imm;
    uint32_t uval = (uint32_t)val;

    /* Store result in data register */
    cpu->D[reg] = uval;

    /* Clear V and C unconditionally */
    cpu->SR &= ~(uint16_t)(SR_V | SR_C);

    /* Set N flag: bit 31 of the 32-bit result */
    if (uval & 0x80000000U) {
        cpu->SR |= (uint16_t)SR_N;
    } else {
        cpu->SR &= ~(uint16_t)SR_N;
    }

    /* Set Z flag: result is zero */
    if (uval == 0U) {
        cpu->SR |= (uint16_t)SR_Z;
    } else {
        cpu->SR &= ~(uint16_t)SR_Z;
    }
}

void exec_addq(CPU *cpu, uint8_t reg, uint8_t imm) {
    uint32_t old = cpu->D[reg];
    /* 3-bit immediate: 0 encodes as 8, matching m68k hardware */
    uint32_t im = (imm == 0U) ? 8U : (uint32_t)(imm & 0x7U);
    uint32_t result = old + im;

    /* Store result back */
    cpu->D[reg] = result;

    /* X and C: set together on unsigned overflow (carry out of bit 31) */
    if (result < old) {
        cpu->SR |= (uint16_t)(SR_X | SR_C);
    } else {
        cpu->SR &= ~(uint16_t)(SR_X | SR_C);
    }

    /* V: signed overflow. Since imm is always 1..8 (non-negative in 32-bit),
       overflow occurs iff old is non-negative AND result is negative. */
    if (old < 0x80000000U && result >= 0x80000000U) {
        cpu->SR |= (uint16_t)SR_V;
    } else {
        cpu->SR &= ~(uint16_t)SR_V;
    }

    /* N: bit 31 of result */
    if (result & 0x80000000U) {
        cpu->SR |= (uint16_t)SR_N;
    } else {
        cpu->SR &= ~(uint16_t)SR_N;
    }

    /* Z: result is zero */
    if (result == 0U) {
        cpu->SR |= (uint16_t)SR_Z;
    } else {
        cpu->SR &= ~(uint16_t)SR_Z;
    }
}
