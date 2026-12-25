#include "stm32f407.h"
#include "i2c.h"

#define GPIOB_CLOCK_ENABLE (1u << 1)
#define I2C1_CLOCK_ENABLE (1u << 21)
#define I2C_CR1_PE (1u << 0)
#define I2C_CR1_START (1u << 8)
#define I2C_CR1_STOP (1u << 9)
#define I2C_CR1_ACK (1u << 10)
#define I2C_SR1_SB (1u << 0)
#define I2C_SR1_ADDR (1u << 1)
#define I2C_SR1_BTF (1u << 2)
#define I2C_SR1_RXNE (1u << 6)
#define I2C_SR1_TXE (1u << 7)
#define I2C_SR1_AF (1u << 10)
#define I2C_WAIT_LIMIT 1000000u

static bool wait_for_flag(uint32_t mask)
{
    uint32_t wait = I2C_WAIT_LIMIT;
    while ((I2C1_SR1 & mask) == 0u && wait != 0u) {
        if ((I2C1_SR1 & I2C_SR1_AF) != 0u) {
            I2C1_SR1 &= ~I2C_SR1_AF;
            return false;
        }
        --wait;
    }
    return wait != 0u;
}

static void clear_address_flag(void)
{
    /* On STM32 I2C, reading SR1 followed by SR2 clears ADDR. */
    volatile uint32_t unused = I2C1_SR1;
    unused = I2C1_SR2;
    (void)unused;
}

static bool start_with_address(uint8_t address, bool read)
{
    I2C1_CR1 |= I2C_CR1_START;
    if (!wait_for_flag(I2C_SR1_SB)) {
        return false;
    }

    /* The 7-bit sensor address occupies bits 7:1; bit 0 selects R/W. */
    I2C1_DR = ((uint32_t)address << 1u) | (read ? 1u : 0u);
    if (!wait_for_flag(I2C_SR1_ADDR)) {
        return false;
    }
    return true;
}

bool i2c1_init(void)
{
    /* I2C1 SCL/SDA are PB6/PB7 on alternate function 4, open-drain. */
    RCC_AHB1ENR |= GPIOB_CLOCK_ENABLE;
    GPIOB_MODER = (GPIOB_MODER & ~((3u << 12u) | (3u << 14u)))
                | (2u << 12u) | (2u << 14u);
    GPIOB_OTYPER |= (1u << 6u) | (1u << 7u);
    GPIOB_AFRL = (GPIOB_AFRL & ~((0xFu << 24u) | (0xFu << 28u)))
               | (4u << 24u) | (4u << 28u);

    RCC_APB1ENR |= I2C1_CLOCK_ENABLE;
    I2C1_CR1 = 0u;
    I2C1_CR2 = 16u;       /* Peripheral clock frequency in MHz. */
    I2C1_OAR1 = 1u << 14u; /* Required reserved bit is kept high. */
    I2C1_CCR = 80u;       /* 16 MHz / (2 * 80) = 100 kHz standard mode. */
    I2C1_TRISE = 17u;      /* 1 MHz rise-time limit + 1 for 16 MHz PCLK. */
    I2C1_CR1 = I2C_CR1_PE;
    return true;
}

bool i2c1_read_register(uint8_t seven_bit_address, uint8_t reg, uint8_t *value)
{
    if (seven_bit_address > 0x7Fu || value == 0) {
        return false;
    }

    I2C1_CR1 |= I2C_CR1_ACK;
    if (!start_with_address(seven_bit_address, false)) {
        goto fail;
    }
    clear_address_flag();

    if (!wait_for_flag(I2C_SR1_TXE)) {
        goto fail;
    }
    I2C1_DR = reg;
    if (!wait_for_flag(I2C_SR1_BTF)) {
        goto fail;
    }

    /* Repeated START changes from sending the register address to reading. */
    if (!start_with_address(seven_bit_address, true)) {
        goto fail;
    }
    I2C1_CR1 &= ~I2C_CR1_ACK; /* A one-byte read ends with a NACK. */
    clear_address_flag();
    I2C1_CR1 |= I2C_CR1_STOP;
    if (!wait_for_flag(I2C_SR1_RXNE)) {
        goto fail;
    }

    *value = (uint8_t)I2C1_DR;
    I2C1_CR1 |= I2C_CR1_ACK; /* Restore ACK for the next transaction. */
    return true;

fail:
    I2C1_CR1 |= I2C_CR1_STOP;
    I2C1_SR1 &= ~I2C_SR1_AF;
    I2C1_CR1 |= I2C_CR1_ACK;
    return false;
}
