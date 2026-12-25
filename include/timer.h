#ifndef TIMER_H
#define TIMER_H

#include <stdbool.h>
#include <stdint.h>

/* Configure TIM2 for a 100 ms update using its 10 MHz Renode input clock. */
bool timer2_init_polling(uint16_t prescaler, uint32_t auto_reload);
bool timer2_init_interrupt(uint16_t prescaler, uint32_t auto_reload);
bool timer2_update_pending(void);
void timer2_clear_update(void);
void TIM2_IRQHandler(void);

extern volatile uint32_t timer2_tick_count;

#endif
