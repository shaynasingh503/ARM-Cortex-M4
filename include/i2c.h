#ifndef I2C_H
#define I2C_H

#include <stdbool.h>
#include <stdint.h>

/* Blocking I2C1 master API using PB6/PB7 at standard-mode 100 kHz. */
bool i2c1_init(void);
bool i2c1_read_register(uint8_t seven_bit_address, uint8_t reg, uint8_t *value);

#endif
