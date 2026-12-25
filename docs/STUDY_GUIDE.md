# Study guide: understand the virtual Cortex-M4

This guide is a path through the existing implementation. Read one layer, run it, then explain it in your own words before moving on. The code is complete enough to demonstrate the peripherals, but understanding is something you build by tracing and modifying it yourself.

## 1. Start with the two different GPIO projects

There are two GPIO examples in this repository:

- `src/gpio.c` and `src/virtual_gpio.c` are a small **host-only model**. They run on the PC and test basic register-like behavior.
- `firmware/main.c` and `src/timer.c` access the STM32F407 memory map and run on Renode's **Cortex-M4 virtual board**.

The host model is useful for basic C testing. Only the second path is ARM firmware.

## 2. Follow the path from reset to `main`

Read these files in order:

1. `linker/stm32f407.ld`: find `FLASH`, `RAM`, `_estack`, and `.isr_vector`.
2. `firmware/startup.c`: find the vector table, `Reset_Handler`, `.data` copy, and `.bss` clear.
3. `firmware/main.c`: find the calls that configure each peripheral.
4. `renode/board.resc`: find the board, BMP180 and AD4011 models, input voltage, and ELF load.
5. `renode/run.resc`: find the `start` command.

Try explaining why a Cortex-M needs an initial stack pointer and reset vector before it can execute C code.

## 3. Learn memory-mapped registers and bit operations

Open `include/stm32f407.h`. `REG32(address)` creates a 32-bit volatile access at a fixed address. The `volatile` qualifier tells the compiler that each read/write may affect hardware and must actually happen.

For a register bit `n`:

- Set it: `reg |= (1u << n)`.
- Clear it: `reg &= ~(1u << n)`.
- Test it: `(reg & (1u << n)) != 0u`.

Trace one example in `src/uart.c`: the code enables GPIOA's clock, selects alternate-function mode for PA2/PA3, and writes AF7 into the alternate-function register.

## 4. Observe GPIO and the timer

In VS Code, choose **Terminal → Run Task → Run visual Renode demo**. Watch the USART2 analyzer for `LED_OFF`, `LED_ON`, and `TICK`.

In the Renode monitor, inspect the actual virtual LED model:

```text
sysbus.gpioPortD.UserLED State
```

It returns `True` or `False`. Read GPIO D's output register with `sysbus ReadDoubleWord 0x40020C14`; bit 12 is PD12. `src/timer.c` handles TIM2 updates, changes PD12 through BSRR, and increments `timer2_tick_count`. Read `TIM2_IRQHandler` and trace why IRQ 28 leads to that function in `firmware/startup.c`.

## 5. Try UART receive yourself

At the Renode monitor prompt, inject one ASCII byte into the emulated USART2 receiver:

```text
sysbus.usart2 WriteChar 80
```

Decimal 80 is the letter `P`. The UART analyzer should show `RX_OK`. Then inspect `USART2_IRQHandler` in `src/uart.c`: it reads the received data register, stores the byte/count, and sends the acknowledgement. `tests/renode_peripherals.robot` performs the same interaction automatically.

## 6. Trace the sensor buses

### I2C1 and BMP180

Read `src/i2c.c` and follow `i2c1_read_register`:

1. START and send the 7-bit address with the write bit.
2. Write the sensor register address.
3. Send a repeated START and the address with the read bit.
4. Read one byte and issue STOP.

Firmware reads BMP180 register `0xD0`; the virtual device answers `0x55`. `BMP180 I2C Chip ID` in the Robot suite verifies this transaction. The Renode I2C model emits a warning for some unmodeled register bits; the project log records this limitation.

### SPI1 and AD4011

Read `src/spi.c`. The driver configures PA5/PA6/PA7 for SPI1, PA4 for chip select, then waits for TXE and RXNE around each byte. Renode's AD4011 model returns a 3-byte sample. The Robot suite sets its analog input to 1.0 V and checks the decoded value is within 0.00005 V.

Try changing the `Volts 1.0` line in `renode/board.resc` to `Volts 2.0`, rebuild/run the Robot suite, and confirm the reported sample changes accordingly. Restore 1.0 V afterwards if you want the checked-in test expectation to pass.

## 7. Run and read the tests

Run:

```powershell
renode-test .\tests\renode_peripherals.robot
powershell -ExecutionPolicy Bypass -File .\scripts\test-host.ps1
```

The Robot file has separate tests for core GPIO/UART/TIM2/NVIC, BMP180 I2C, and AD4011 SPI. Read the assertions next to the driver behavior they cover. The host test program checks that invalid parameters are rejected before code touches a peripheral register.

Ask yourself for each test: What could go wrong if this assertion were removed? Which C function causes the observed output or register value?

## 8. Use GDB to inspect execution

In two VS Code terminals:

1. Run **Terminal → Run Task → Start Renode GDB server**.
2. Run **Terminal → Run Task → Connect ARM GDB**.

At the GDB prompt:

```text
target remote :3333
break main
continue
info registers pc sp
step
x/wx 0x40023830
```

At `main`, the PC should point into the ELF's code and SP should be in RAM. `step` advances one source/assembly instruction when debug symbols are available. `x/wx` reads one 32-bit word at the RCC GPIO clock register address.

## 9. Explore the live desktop dashboard

In VS Code, run **Terminal → Run Task → Open Virtual Microcontroller Dashboard**, then click **Start simulation** in its window. The dashboard starts Renode and connects to USART2 over a local TCP socket terminal. Match a card to its source: LED lines come from `TIM2_IRQHandler`, BMP180 status and the ADC sample come from `main`, and the timer count advances on `TICK` heartbeat messages. The displayed voltage is decoded from the AD4011 sample using the same reference voltage and full-scale count as the Robot test. Click **Send UART P** to send byte `P` into USART2 and observe the receive ISR acknowledgement. Stop the simulation before closing the dashboard.

## 10. Open the four-view website

Run **Terminal → Run Task → Open Virtual ARM Cortex-M4 Website**. The browser loads from `web/`; `web/server.py` starts the local HTTP API and controls Renode. The backend connects to USART2 over a local TCP socket before it starts the CPU, so it can capture the boot messages. The web views consume that same live data: the board diagram and charts show the LED/ADC, the UART console shows actual firmware lines, and the register viewer reads core/peripheral values from the Renode monitor. **Run all tests** stops the live session first, invokes `renode-test`, then displays test states parsed from Robot Framework's XML output.

Change the ADC input in the Hardware view and apply it; the backend sets the virtual AD4011 source and restarts firmware because the current `main` samples the ADC once at boot. The PA0 button is explicitly marked unconfigured. Temperature and pressure are not displayed as readings because current firmware only checks BMP180 ID `0x55`. These are useful examples of distinguishing a virtual board drawing from behavior implemented in firmware.

## 11. Modify one thing at a time

Good exercises after you can explain the code:

- Change the timer period by changing its prescaler/auto-reload arguments, then update the expected heartbeat behavior.
- Change UART baud rate and recompute BRR from the input clock.
- Change the I2C register from chip ID `0xD0` to another BMP180 register and explain the result before running it.
- Change the ADC input voltage and compare the measured value with the expected ADC counts.
- Temporarily pass an invalid baud rate or IRQ number and verify the driver rejects it.
- Set a breakpoint inside `TIM2_IRQHandler` and inspect the LED output before and after the BSRR write.

After every modification, rebuild and run the relevant test. Record what you expected, what happened, and why in your own notes.
