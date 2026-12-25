#ifndef GPIO_H
#define GPIO_H

#include <stdbool.h>
#include <stdint.h>
#include "virtual_gpio.h"

typedef enum {
    GPIO_OK = 0,
    GPIO_INVALID_PIN
} GpioStatus;

GpioStatus gpio_configure_output(VirtualGpioRegisters *regs, uint8_t pin);
GpioStatus gpio_write(VirtualGpioRegisters *regs, uint8_t pin, bool high);
GpioStatus gpio_read(const VirtualGpioRegisters *regs, uint8_t pin, bool *high);

#endif
