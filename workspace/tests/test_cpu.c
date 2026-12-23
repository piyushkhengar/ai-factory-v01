#include <assert.h>
#include <stdio.h>
#include "../src/cpu.h"

int main(void) {
    CPU cpu = {0};

    // Smoke test (will fail until implemented)
    exec_moveq(&cpu, 0, -1);
    assert(cpu.D[0] == 0xFFFFFFFF);
    assert((cpu.SR & SR_N) != 0);
    assert((cpu.SR & SR_Z) == 0);
    assert((cpu.SR & (SR_V | SR_C)) == 0);

    printf("ALL TESTS PASSED\n");
    return 0;
}
