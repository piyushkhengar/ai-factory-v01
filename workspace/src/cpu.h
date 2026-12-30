// Motorola 68000 (m68k) minimal CPU state

#ifndef CPU_H
#define CPU_H

#include <stdint.h>

#define SR_C (1 << 0)
#define SR_V (1 << 1)
#define SR_Z (1 << 2)
#define SR_N (1 << 3)
#define SR_X (1 << 4)

typedef struct {
    uint32_t D[8];
    uint16_t SR;
} CPU;

void exec_moveq(CPU *cpu, uint8_t reg, int8_t imm);
void exec_addq(CPU *cpu, uint8_t reg, uint8_t imm);

#endif
