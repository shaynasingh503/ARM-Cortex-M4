#include "stm32f407.h"
#include "uart.h"

#define GPIOA_CLOCK_ENABLE (1u << 0)
#define USART2_CLOCK_ENABLE (1u << 17)
#define USART_SR_RXNE (1u << 5)
#define USART_SR_TXE  (1u << 7)
#define USART_CR1_RE  (1u << 2)
#define USART_CR1_TE  (1u << 3)
#define USART_CR1_RXNEIE (1u << 5)
#define USART_CR1_UE  (1u << 13)
#define USART2_IRQ_NUMBER 38u
#define UART_WAIT_LIMIT 1000000u

volatile uint32_t uart2_rx_count;
volatile uint8_t uart2_last_rx_byte;

static void uart2_set_gpio_alternate_function(void)
{
    /* Enable GPIOA clock. PA2 and PA3 each need mode bits 10 (alternate). */
    RCC_AHB1ENR |= GPIOA_CLOCK_ENABLE;
    GPIOA_MODER = (GPIOA_MODER & ~((3u << (2u * 2u)) | (3u << (3u * 2u))))
                | (2u << (2u * 2u)) | (2u << (3u * 2u));

    /* AF7 routes USART2_TX/RX to pins PA2 and PA3. */
    GPIOA_AFRL = (GPIOA_AFRL & ~((0xFu << (2u * 4u)) | (0xFu << (3u * 4u))))
               | (7u << (2u * 4u)) | (7u << (3u * 4u));
}

bool uart2_init(uint32_t baud_rate)
{
    uint32_t divisor;
    if (baud_rate == 0u || baud_rate > STM32_CLOCK_HZ) {
        return false;
    }

    uart2_set_gpio_alternate_function();
    RCC_APB1ENR |= USART2_CLOCK_ENABLE;

    /* With oversampling by 16 and 16 MHz PCLK, BRR is round(PCLK / baud). */
    divisor = (STM32_CLOCK_HZ + (baud_rate / 2u)) / baud_rate;
    USART2_CR1 = 0u;
    USART2_CR2 = 0u;
    USART2_CR3 = 0u;
    USART2_BRR = divisor;
    uart2_rx_count = 0u;
    uart2_last_rx_byte = 0u;
    USART2_CR1 = USART_CR1_UE | USART_CR1_TE | USART_CR1_RE | USART_CR1_RXNEIE;
    return true;
}

bool uart2_write_byte(uint8_t byte)
{
    uint32_t wait = UART_WAIT_LIMIT;
    while ((USART2_SR & USART_SR_TXE) == 0u && wait != 0u) {
        --wait;
    }
    if (wait == 0u) {
        return false;
    }
    USART2_DR = byte;
    return true;
}

bool uart2_write_string(const char *text)
{
    if (text == 0) {
        return false;
    }
    while (*text != '\0') {
        if (!uart2_write_byte((uint8_t)*text)) {
            return false;
        }
        ++text;
    }
    return true;
}

void USART2_IRQHandler(void)
{
    uint32_t status = USART2_SR;
    if ((status & USART_SR_RXNE) != 0u) {
        uart2_last_rx_byte = (uint8_t)USART2_DR;
        ++uart2_rx_count;
        /* A full-line acknowledgement makes RX interrupts observable in tests. */
        (void)uart2_write_string("RX_OK\r\n");
    }
}
