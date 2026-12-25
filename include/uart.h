#ifndef UART_H
#define UART_H

#include <stdbool.h>
#include <stdint.h>

/* USART2 uses PA2/PA3 and its reset clock is 16 MHz. */
bool uart2_init(uint32_t baud_rate);
bool uart2_write_byte(uint8_t byte);
bool uart2_write_string(const char *text);
void USART2_IRQHandler(void);

extern volatile uint32_t uart2_rx_count;
extern volatile uint8_t uart2_last_rx_byte;

#endif
