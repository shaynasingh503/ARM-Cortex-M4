#ifndef STM32F407_H
#define STM32F407_H

#include <stdint.h>

/* Volatile accesses are required for memory-mapped hardware registers. */
#define REG32(address) (*(volatile uint32_t *)(uintptr_t)(address))
#define REG8(address)  (*(volatile uint8_t *)(uintptr_t)(address))

/* Reset clock tree uses a 16 MHz HSI clock for the initial examples. */
#define STM32_CLOCK_HZ 16000000u

#define RCC_AHB1ENR REG32(0x40023830u)
#define RCC_APB1ENR REG32(0x40023840u)
#define RCC_APB2ENR REG32(0x40023844u)

#define GPIOA_BASE 0x40020000u
#define GPIOA_MODER REG32(GPIOA_BASE + 0x00u)
#define GPIOA_AFRL  REG32(GPIOA_BASE + 0x20u)
#define GPIOA_BSRR REG32(GPIOA_BASE + 0x18u)

#define GPIOB_BASE 0x40020400u
#define GPIOB_MODER REG32(GPIOB_BASE + 0x00u)
#define GPIOB_OTYPER REG32(GPIOB_BASE + 0x04u)
#define GPIOB_AFRL REG32(GPIOB_BASE + 0x20u)

#define GPIOD_BASE 0x40020C00u
#define GPIOD_MODER REG32(GPIOD_BASE + 0x00u)
#define GPIOD_ODR   REG32(GPIOD_BASE + 0x14u)
#define GPIOD_BSRR  REG32(GPIOD_BASE + 0x18u)

#define USART2_BASE 0x40004400u
#define USART2_SR   REG32(USART2_BASE + 0x00u)
#define USART2_DR   REG32(USART2_BASE + 0x04u)
#define USART2_BRR  REG32(USART2_BASE + 0x08u)
#define USART2_CR1  REG32(USART2_BASE + 0x0Cu)
#define USART2_CR2  REG32(USART2_BASE + 0x10u)
#define USART2_CR3  REG32(USART2_BASE + 0x14u)

#define I2C1_BASE 0x40005400u
#define I2C1_CR1  REG32(I2C1_BASE + 0x00u)
#define I2C1_CR2  REG32(I2C1_BASE + 0x04u)
#define I2C1_OAR1 REG32(I2C1_BASE + 0x08u)
#define I2C1_DR   REG32(I2C1_BASE + 0x10u)
#define I2C1_SR1  REG32(I2C1_BASE + 0x14u)
#define I2C1_SR2  REG32(I2C1_BASE + 0x18u)
#define I2C1_CCR  REG32(I2C1_BASE + 0x1Cu)
#define I2C1_TRISE REG32(I2C1_BASE + 0x20u)

#define SPI1_BASE 0x40013000u
#define SPI1_CR1 REG32(SPI1_BASE + 0x00u)
#define SPI1_CR2 REG32(SPI1_BASE + 0x04u)
#define SPI1_SR  REG32(SPI1_BASE + 0x08u)
#define SPI1_DR  REG32(SPI1_BASE + 0x0Cu)

#define TIM2_BASE 0x40000000u
#define TIM2_CR1  REG32(TIM2_BASE + 0x00u)
#define TIM2_DIER REG32(TIM2_BASE + 0x0Cu)
#define TIM2_SR   REG32(TIM2_BASE + 0x10u)
#define TIM2_EGR  REG32(TIM2_BASE + 0x14u)
#define TIM2_CNT  REG32(TIM2_BASE + 0x24u)
#define TIM2_PSC  REG32(TIM2_BASE + 0x28u)
#define TIM2_ARR  REG32(TIM2_BASE + 0x2Cu)

/* Cortex-M4 NVIC: enable, pending-clear, and priority register regions. */
#define NVIC_ISER_BASE 0xE000E100u
#define NVIC_ICPR_BASE 0xE000E280u
#define NVIC_IPR_BASE  0xE000E400u

#endif
