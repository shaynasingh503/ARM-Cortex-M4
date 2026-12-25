#ifndef NVIC_H
#define NVIC_H

#include <stdbool.h>
#include <stdint.h>

/* STM32F407 external IRQ numbers are 0..81; priority uses the upper 4 bits. */
bool nvic_enable_irq(uint8_t irq_number, uint8_t priority);
bool nvic_disable_irq(uint8_t irq_number);

#endif
