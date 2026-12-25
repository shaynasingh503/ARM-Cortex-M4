#ifndef VIRTUAL_GPIO_H
#define VIRTUAL_GPIO_H

#include <stdint.h>

/* A compact virtual register block: one 32-bit field per pin, 16 pins. */
typedef struct {
    volatile uint32_t MODE;
    volatile uint32_t OUT;
    volatile uint32_t IN;
} VirtualGpioRegisters;

enum { VGPIO_PIN_COUNT = 16 };

void virtual_gpio_reset(VirtualGpioRegisters *regs);
void virtual_gpio_write_output(VirtualGpioRegisters *regs, uint32_t value);

#endif
