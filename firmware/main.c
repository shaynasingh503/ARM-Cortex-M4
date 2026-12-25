#include <stdint.h>
#include "i2c.h"
#include "stm32f407.h"
#include "nvic.h"
#include "spi.h"
#include "timer.h"
#include "uart.h"

#define LED_PIN 12u
#define GPIOD_CLOCK_ENABLE (1u << 3)
#define USART2_IRQ_NUMBER 38u

static void enter_fail_safe(void)
{
    /* Turn off the status LED, then wait rather than continuing half-initialized. */
    GPIOD_BSRR = 1u << (LED_PIN + 16u);
    for (;;) {
        __asm volatile("wfi");
    }
}

static bool write_hex24(uint32_t value)
{
    static const char digits[] = "0123456789ABCDEF";
    char message[] = "SPI_ADC_RAW=000000\r\n";
    for (uint32_t digit = 0u; digit < 6u; ++digit) {
        uint32_t shift = (5u - digit) * 4u;
        message[12u + digit] = digits[(value >> shift) & 0xFu];
    }
    return uart2_write_string(message);
}

int main(void)
{
    uint8_t bmp180_id = 0u;
    uint8_t adc_bytes[3] = {0u, 0u, 0u};
    /* Enable the clock for GPIO port D. */
    RCC_AHB1ENR |= GPIOD_CLOCK_ENABLE;

    /* Set PD12 mode bits to 01: general-purpose output. */
    GPIOD_MODER = (GPIOD_MODER & ~(3u << (LED_PIN * 2u)))
                | (1u << (LED_PIN * 2u));

    /* Turn on the Discovery board's green LED (PD12). */
    GPIOD_ODR |= (1u << LED_PIN);

    /* Configure USART2 at 115200 baud and announce successful initialization. */
    if (!uart2_init(115200u) || !uart2_write_string("GPIO_READY\r\nUART_READY\r\n")) {
        enter_fail_safe();
    }

    /* Probe the modeled BMP180's chip-ID register through bare-metal I2C. */
    if (i2c1_init() && i2c1_read_register(0x77u, 0xD0u, &bmp180_id)
        && bmp180_id == 0x55u) {
        (void)uart2_write_string("BMP180_READY\r\n");
    } else {
        (void)uart2_write_string("BMP180_MISSING\r\n");
    }

    if (spi1_init()) {
        spi1_select(true);
        bool spi_ok = spi1_transfer(0u, &adc_bytes[0])
                   && spi1_transfer(0u, &adc_bytes[1])
                   && spi1_transfer(0u, &adc_bytes[2]);
        spi1_select(false);
        if (spi_ok) {
            uint32_t sample = ((uint32_t)adc_bytes[0] << 10u)
                            | ((uint32_t)adc_bytes[1] << 2u)
                            | ((uint32_t)adc_bytes[2] & 0x3u);
            (void)uart2_write_string("SPI_ADC_READY\r\n");
            (void)write_hex24(sample);
        } else {
            (void)uart2_write_string("SPI_ADC_ERROR\r\n");
        }
    }

    if (!nvic_enable_irq(USART2_IRQ_NUMBER, 0x90u)
        || !timer2_init_interrupt(9999u, 100u)) {
        enter_fail_safe();
    }

    /* Sleep between events; TIM2 and USART2 wake the core through the NVIC. */
    for (;;) {
        __asm volatile("wfi");
    }
}
