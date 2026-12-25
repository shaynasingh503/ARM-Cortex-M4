#include <stdio.h>
#include "i2c.h"
#include "nvic.h"
#include "spi.h"
#include "stm32f407.h"
#include "timer.h"
#include "uart.h"

int main(void)
{
    uint8_t value = 0u;
    /* Invalid arguments return before a memory-mapped register is touched. */
    if (uart2_init(0u)) {
        fputs("FAIL: zero UART baud was accepted\n", stderr);
        return 1;
    }
    if (uart2_init(STM32_CLOCK_HZ + 1u)) {
        fputs("FAIL: UART baud above its input clock was accepted\n", stderr);
        return 1;
    }
    if (uart2_write_string(0)) {
        fputs("FAIL: null UART string was accepted\n", stderr);
        return 1;
    }
    if (timer2_init_polling(1u, 0u) || timer2_init_interrupt(1u, 0u)) {
        fputs("FAIL: zero timer period was accepted\n", stderr);
        return 1;
    }
    if (nvic_enable_irq(82u, 0u) || nvic_disable_irq(82u)) {
        fputs("FAIL: out-of-range NVIC interrupt was accepted\n", stderr);
        return 1;
    }
    if (i2c1_read_register(0x80u, 0xD0u, &value)
        || i2c1_read_register(0x77u, 0xD0u, 0)) {
        fputs("FAIL: invalid I2C address/output pointer was accepted\n", stderr);
        return 1;
    }
    if (spi1_transfer(0u, 0)) {
        fputs("FAIL: null SPI receive pointer was accepted\n", stderr);
        return 1;
    }

    puts("Driver error checks passed (UART, timer, NVIC, I2C, SPI bounds)");
    return 0;
}
