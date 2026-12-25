#include <stdio.h>
#include "gpio.h"

static int failures;

#define CHECK(condition) do { \
    if (!(condition)) { \
        fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #condition); \
        ++failures; \
    } \
} while (0)

int main(void)
{
    VirtualGpioRegisters gpio;
    bool high = true;

    virtual_gpio_reset(&gpio);
    CHECK(gpio.MODE == 0u && gpio.OUT == 0u && gpio.IN == 0u);
    CHECK(gpio_configure_output(&gpio, 3u) == GPIO_OK);
    CHECK((gpio.MODE & (1u << 3)) != 0u);
    CHECK(gpio_write(&gpio, 3u, true) == GPIO_OK);
    CHECK(gpio_read(&gpio, 3u, &high) == GPIO_OK && high);
    CHECK(gpio_write(&gpio, 3u, false) == GPIO_OK);
    CHECK(gpio_read(&gpio, 3u, &high) == GPIO_OK && !high);
    CHECK(gpio_configure_output(&gpio, VGPIO_PIN_COUNT) == GPIO_INVALID_PIN);
    CHECK(gpio_write(&gpio, 255u, true) == GPIO_INVALID_PIN);
    CHECK(gpio_read(&gpio, 0u, 0) == GPIO_INVALID_PIN);

    if (failures != 0) {
        fprintf(stderr, "%d GPIO check(s) failed\n", failures);
        return 1;
    }
    puts("GPIO validation passed (reset, configure, set/clear, bounds)");
    return 0;
}
