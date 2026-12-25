#include <stdint.h>

extern uint32_t _estack;
extern uint32_t _sidata;
extern uint32_t _sdata;
extern uint32_t _edata;
extern uint32_t _sbss;
extern uint32_t _ebss;
extern int main(void);
void Reset_Handler(void);
void Default_Handler(void);
void TIM2_IRQHandler(void);
void USART2_IRQHandler(void);

__attribute__((section(".isr_vector"), used))
const uintptr_t vector_table[16 + 82] = {
    [0] = (uintptr_t)&_estack,
    [1] = (uintptr_t)Reset_Handler,
    [2] = (uintptr_t)Default_Handler, /* NMI */
    [3] = (uintptr_t)Default_Handler, /* HardFault */
    [4] = (uintptr_t)Default_Handler, /* MemManage */
    [5] = (uintptr_t)Default_Handler, /* BusFault */
    [6] = (uintptr_t)Default_Handler, /* UsageFault */
    [11] = (uintptr_t)Default_Handler, /* SVCall */
    [12] = (uintptr_t)Default_Handler, /* Debug monitor */
    [14] = (uintptr_t)Default_Handler, /* PendSV */
    [15] = (uintptr_t)Default_Handler, /* SysTick */
    [16 + 28] = (uintptr_t)TIM2_IRQHandler,
    [16 + 38] = (uintptr_t)USART2_IRQHandler,
};

void Reset_Handler(void)
{
    uint32_t *source = &_sidata;
    for (uint32_t *destination = &_sdata; destination < &_edata; ++destination) {
        *destination = *source++;
    }
    for (uint32_t *destination = &_sbss; destination < &_ebss; ++destination) {
        *destination = 0u;
    }

    (void)main();
    for (;;) {
        __asm volatile("wfi");
    }
}

void Default_Handler(void)
{
    for (;;) {
        __asm volatile("wfi");
    }
}
