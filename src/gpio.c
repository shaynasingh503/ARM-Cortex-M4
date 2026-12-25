#include "gpio.h"

static bool valid_pin(uint8_t pin)
{
    return pin < VGPIO_PIN_COUNT;
}

GpioStatus gpio_configure_output(VirtualGpioRegisters *regs, uint8_t pin)
{
    if (regs == 0 || !valid_pin(pin)) {
        return GPIO_INVALID_PIN;
    }
    regs->MODE |= (uint32_t)1u << pin;
    return GPIO_OK;
}

GpioStatus gpio_write(VirtualGpioRegisters *regs, uint8_t pin, bool high)
{
    uint32_t mask;
    if (regs == 0 || !valid_pin(pin)) {
        return GPIO_INVALID_PIN;
    }
    mask = (uint32_t)1u << pin;
    if (high) {
        virtual_gpio_write_output(regs, regs->OUT | mask);
    } else {
        virtual_gpio_write_output(regs, regs->OUT & ~mask);
    }
    return GPIO_OK;
}

GpioStatus gpio_read(const VirtualGpioRegisters *regs, uint8_t pin, bool *high)
{
    if (regs == 0 || high == 0 || !valid_pin(pin)) {
        return GPIO_INVALID_PIN;
    }
    *high = ((regs->IN >> pin) & 1u) != 0u;
    return GPIO_OK;
}
