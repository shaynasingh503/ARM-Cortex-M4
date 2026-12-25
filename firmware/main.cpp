#include <cstdint>

extern "C" {
#include "stm32f407.h"
#include "nvic.h"
#include "timer.h"
#include "uart.h"
}

// Stateless board support for the STM32F4 Discovery green LED.
class DiscoveryLed final {
public:
    static void initialize()
    {
        RCC_AHB1ENR |= 1u << 3u;
        GPIOD_MODER = (GPIOD_MODER & ~(3u << 24u)) | (1u << 24u);
        GPIOD_BSRR = 1u << 12u;
    }
};

int main()
{
    DiscoveryLed::initialize();
    if (uart2_init(115200u) && uart2_write_string("CPP_READY\r\n") &&
        nvic_enable_irq(38u, 0x90u) && timer2_init_interrupt(9999u, 100u)) {
        for (;;) {
            __asm volatile("wfi");
        }
    }

    GPIOD_BSRR = 1u << 28u;
    for (;;) {
        __asm volatile("wfi");
    }
}
