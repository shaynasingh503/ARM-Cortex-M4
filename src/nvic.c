#include "stm32f407.h"
#include "nvic.h"

#define STM32F407_EXTERNAL_IRQ_COUNT 82u

bool nvic_enable_irq(uint8_t irq_number, uint8_t priority)
{
    uint32_t register_index;
    uint32_t irq_mask;

    if (irq_number >= STM32F407_EXTERNAL_IRQ_COUNT) {
        return false;
    }

    register_index = irq_number / 32u;
    irq_mask = 1u << (irq_number % 32u);

    /* Renode's STM32F4 model implements four priority bits in bits 7:4. */
    REG8(NVIC_IPR_BASE + irq_number) = priority & 0xF0u;
    REG32(NVIC_ICPR_BASE + (register_index * 4u)) = irq_mask;
    REG32(NVIC_ISER_BASE + (register_index * 4u)) = irq_mask;
#if defined(__arm__) || defined(__thumb__)
    __asm volatile("dsb\n\tisb" ::: "memory");
#endif
    return true;
}

bool nvic_disable_irq(uint8_t irq_number)
{
    uint32_t register_index;
    uint32_t irq_mask;

    if (irq_number >= STM32F407_EXTERNAL_IRQ_COUNT) {
        return false;
    }
    register_index = irq_number / 32u;
    irq_mask = 1u << (irq_number % 32u);
    /* ICER shares the same address as ISER plus 0x80 bytes. */
    REG32(NVIC_ISER_BASE + 0x80u + (register_index * 4u)) = irq_mask;
    return true;
}
