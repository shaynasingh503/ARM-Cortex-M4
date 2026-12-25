#include "stm32f407.h"
#include "nvic.h"
#include "timer.h"
#include "uart.h"

#define TIM2_CLOCK_ENABLE (1u << 0)
#define TIM_CR1_CEN (1u << 0)
#define TIM_SR_UIF (1u << 0)
#define TIM_EGR_UG (1u << 0)
#define TIM_DIER_UIE (1u << 0)
#define TIM2_IRQ_NUMBER 28u
#define USART2_IRQ_NUMBER 38u

volatile uint32_t timer2_tick_count;

bool timer2_init_polling(uint16_t prescaler, uint32_t auto_reload)
{
    if (auto_reload == 0u) {
        return false;
    }

    /* Enable the APB1 clock gate, then program the prescaler and period. */
    RCC_APB1ENR |= TIM2_CLOCK_ENABLE;
    TIM2_CR1 = 0u;
    TIM2_DIER = 0u; /* Polling stage: do not request an interrupt yet. */
    TIM2_PSC = prescaler;
    TIM2_ARR = auto_reload - 1u;
    TIM2_CNT = 0u;
    TIM2_EGR = TIM_EGR_UG; /* Latch PSC/ARR values into the timer. */
    TIM2_SR = 0u;          /* Clear the update flag produced by UG. */
    TIM2_CR1 = TIM_CR1_CEN;
    return true;
}

bool timer2_init_interrupt(uint16_t prescaler, uint32_t auto_reload)
{
    if (auto_reload == 0u) {
        return false;
    }

    RCC_APB1ENR |= TIM2_CLOCK_ENABLE;
    TIM2_CR1 = 0u;
    TIM2_DIER = 0u;
    TIM2_PSC = prescaler;
    TIM2_ARR = auto_reload - 1u;
    TIM2_CNT = 0u;
    TIM2_EGR = TIM_EGR_UG;
    TIM2_SR = 0u;
    timer2_tick_count = 0u;

    /* TIM2 is external interrupt 28 on Cortex-M4; enable it before CEN. */
    if (!nvic_enable_irq(TIM2_IRQ_NUMBER, 0x80u)) {
        return false;
    }
    TIM2_DIER = TIM_DIER_UIE;
    TIM2_CR1 = TIM_CR1_CEN;
    return true;
}

bool timer2_update_pending(void)
{
    return (TIM2_SR & TIM_SR_UIF) != 0u;
}

void timer2_clear_update(void)
{
    /* STM32 timer status flags clear when software writes zero to the bit. */
    TIM2_SR &= ~TIM_SR_UIF;
}

void TIM2_IRQHandler(void)
{
    if ((TIM2_SR & TIM_SR_UIF) != 0u) {
        timer2_clear_update();
        ++timer2_tick_count;

        /* Blink the onboard green LED once per timer update. */
        if ((GPIOD_ODR & (1u << 12u)) != 0u) {
            GPIOD_BSRR = 1u << (12u + 16u);
            (void)uart2_write_string("LED_OFF\r\n");
        } else {
            GPIOD_BSRR = 1u << 12u;
            (void)uart2_write_string("LED_ON\r\n");
        }

        /* A short serial heartbeat gives Renode tests an observable IRQ result. */
        if ((timer2_tick_count % 10u) == 0u) {
            (void)uart2_write_string("TICK\r\n");
        }
    }
}
