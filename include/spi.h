#ifndef SPI_H
#define SPI_H

#include <stdbool.h>
#include <stdint.h>

/* SPI1 uses PA5=SCK, PA6=MISO, PA7=MOSI and PA4 as active-low chip select. */
bool spi1_init(void);
void spi1_select(bool selected);
bool spi1_transfer(uint8_t transmitted, uint8_t *received);

#endif
