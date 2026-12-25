#include "stm32f407.h"
#include "spi.h"

#define GPIOA_CLOCK_ENABLE (1u << 0)
#define SPI1_CLOCK_ENABLE (1u << 12)
#define SPI_CR1_MSTR (1u << 2)
#define SPI_CR1_SPE (1u << 6)
#define SPI_CR1_SSI (1u << 8)
#define SPI_CR1_SSM (1u << 9)
#define SPI_SR_RXNE (1u << 0)
#define SPI_SR_TXE (1u << 1)
#define SPI_WAIT_LIMIT 1000000u
#define SPI1_CS_PIN 4u

static bool wait_for_status(uint32_t mask)
{
    uint32_t wait = SPI_WAIT_LIMIT;
    while ((SPI1_SR & mask) == 0u && wait != 0u) {
        --wait;
    }
    return wait != 0u;
}

bool spi1_init(void)
{
    RCC_AHB1ENR |= GPIOA_CLOCK_ENABLE;

    /* PA4 output (chip select), PA5-PA7 alternate-function mode. */
    GPIOA_MODER = (GPIOA_MODER & ~((3u << 8u) | (3u << 10u)
                                 | (3u << 12u) | (3u << 14u)))
                | (1u << 8u) | (2u << 10u) | (2u << 12u) | (2u << 14u);
    /* AF5 selects SPI1 on SCK, MISO and MOSI pins PA5, PA6 and PA7. */
    GPIOA_AFRL = (GPIOA_AFRL & ~((0xFu << 20u) | (0xFu << 24u) | (0xFu << 28u)))
               | (5u << 20u) | (5u << 24u) | (5u << 28u);
    GPIOA_BSRR = 1u << SPI1_CS_PIN; /* Deselect the ADC while configuring SPI. */

    RCC_APB2ENR |= SPI1_CLOCK_ENABLE;
    SPI1_CR1 = 0u;
    SPI1_CR2 = 0u;
    /* Software NSS, internal select high, master, fPCLK/2, 8-bit full duplex. */
    SPI1_CR1 = SPI_CR1_MSTR | SPI_CR1_SSM | SPI_CR1_SSI | SPI_CR1_SPE;
    return true;
}

void spi1_select(bool selected)
{
    /* BSRR lower half sets an output; upper half resets it. */
    GPIOA_BSRR = selected ? (1u << (SPI1_CS_PIN + 16u))
                          : (1u << SPI1_CS_PIN);
}

bool spi1_transfer(uint8_t transmitted, uint8_t *received)
{
    if (received == 0 || !wait_for_status(SPI_SR_TXE)) {
        return false;
    }

    SPI1_DR = transmitted;
    if (!wait_for_status(SPI_SR_RXNE)) {
        return false;
    }
    *received = (uint8_t)SPI1_DR;
    return true;
}
