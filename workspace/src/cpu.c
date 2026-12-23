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
