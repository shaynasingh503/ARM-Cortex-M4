#include "virtual_gpio.h"

void virtual_gpio_reset(VirtualGpioRegisters *regs)
{
    if (regs == 0) {
        return;
    }
    regs->MODE = 0u;
    regs->OUT = 0u;
    regs->IN = 0u;
}

void virtual_gpio_write_output(VirtualGpioRegisters *regs, uint32_t value)
{
    if (regs == 0) {
        return;
    }
    regs->OUT = value;
    /* Loopback makes output state observable in this simple virtual board. */
    regs->IN = value;
}
