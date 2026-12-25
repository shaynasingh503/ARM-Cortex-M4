#include <cstdint>
#include <cstdio>

extern "C" {
#include "gpio.h"
}

int main()
{
    VirtualGpioRegisters registers{};
    constexpr std::uint8_t pin = 12;
    bool high = false;

    virtual_gpio_reset(&registers);
    if (gpio_configure_output(&registers, pin) != GPIO_OK ||
        gpio_write(&registers, pin, true) != GPIO_OK ||
        gpio_read(&registers, pin, &high) != GPIO_OK || !high) {
        std::fputs("C++ GPIO set validation failed\n", stderr);
        return 1;
    }

    if (gpio_write(&registers, pin, false) != GPIO_OK ||
        gpio_read(&registers, pin, &high) != GPIO_OK || high ||
        gpio_configure_output(&registers, VGPIO_PIN_COUNT) != GPIO_INVALID_PIN) {
        std::fputs("C++ GPIO clear or bounds validation failed\n", stderr);
        return 1;
    }

    std::puts("C++ GPIO validation passed");
    return 0;
}
