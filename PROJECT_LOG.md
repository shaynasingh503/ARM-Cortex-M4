# Project implementation log

This log records files changed, reproducible commands, and observed outcomes. “Passed” means the command or interaction was actually run and observed. Core implementation stages were completed on 2026-12-14; the desktop dashboard was added on 2026-12-16; the local four-view website was added on 2026-12-17.

## Project status

The core virtual MCU implementation and requested extension stages are implemented. ARM firmware builds successfully, host argument checks pass, and all three Renode Robot tests pass. GDB connection/breakpoint behavior and interactive UART receive were manually exercised. The user shared a screenshot confirming the Renode GUI analyzer displays LED and timer messages. The BMP180 transaction succeeds in Renode despite warnings from its partially modeled I2C peripheral; this does not establish physical electrical timing.

## Stage results

| Stage | Implementation and validation | Result |
|---|---|---|
| 1. GPIO in Renode | Existing firmware configures PD12. Renode GPIO output register at `0x40020C14` showed bit 12 high. The Robot test observes `LED_OFF` and `LED_ON`; monitor property `sysbus.gpioPortD.UserLED State` was queried and returned `True` during execution. | Passed |
| 2. Bare-metal UART | USART2 on PA2/PA3, 115200 baud, bounded transmit wait, receive interrupt and acknowledgement. Renode observed BRR `0x8B`, CR1 `0x202C`; injected ASCII `P` with `sysbus.usart2 WriteChar 80` and observed `RX_OK`. | Passed |
| 3. Timer | TIM2 uses PSC `9999`, ARR `99` for 100 ms on the Renode 10 MHz timer model. ISR toggles the LED and emits status. Register and periodic output assertions passed. | Passed |
| 4. NVIC/interrupts | Vector table dispatches TIM2 IRQ 28 and USART2 IRQ 38. Robot integration assertions observed both IRQ enable bits and received the UART ISR acknowledgement. Earlier timer ISR observation reached 16 ticks after 1.5 seconds. | Passed |
| 5. Automated peripheral validation | Robot Framework suite covers core integration, BMP180 I2C, and AD4011 SPI. Final run: all 3 tests passed. | Passed |
| 6. Integration/error handling | Host checks cover invalid UART, timer, NVIC, I2C, and SPI inputs; firmware uses bounded waits and fail-safe handling. Final host checks passed. | Passed |
| 7. Build/run instructions | README contains build, headless run, visual demo, tests, monitor, and GDB steps; VS Code tasks provide build/run/test/debug entry points. | Complete |
| 8. README/architecture | README includes a Mermaid component diagram and memory-mapped peripheral summary. | Complete |
| 9. Virtual LED demo | TIM2 ISR sends `LED_OFF`/`LED_ON`; Robot observed both. The monitor LED property was also queried. `renode/demo.resc` opens a USART2 analyzer for a GUI demo. | Functional checks passed; user screenshot confirmed the GUI analyzer displays the LED messages |
| 10. Interactive UART | UART receive ISR counts received bytes and prints `RX_OK`; both direct byte injection and Robot UART input were observed. | Passed |
| 11. I2C sensor | I2C1 register-level driver accesses virtual BMP180 address `0x77`, register `0xD0`, and expects chip ID `0x55`. Robot observed `BMP180_READY` and checked the configured pin/control registers. | Functional Renode transaction passed; see model limitation below |
| 12. SPI peripheral | SPI1 transfers three bytes from virtual AD4011; Robot set its input to 1.0 V and verified converted voltage within 0.00005 V. | Passed |
| 13. GDB debug | Renode GDB server on port 3333 accepted ARM GDB; breakpoint at `main` hit at `0x08000294`; PC/SP and GPIO register were inspected. | Passed |
| 14. Expanded tests | Final host validation and all 3 Renode Robot cases rerun after implementation changes. | Passed |
| 15. Virtual Microcontroller Dashboard | Added a Tkinter desktop UI for LED, UART, BMP180/I2C, AD4011/SPI voltage, timer heartbeat, and recent event data; dashboard sends UART byte `P` over a local socket. | Live Renode messages and `RX_OK` verified over socket; user screenshot exposed file-backend read traceback, which prompted replacement with TCP |
| 16. Four-view local website | Added virtual hardware, live telemetry/charts/UART, live register viewer, and automated test report views. Website controls Renode start/pause/reset/stop, ADC source, and UART input. | HTTP API verified live telemetry, 16 core + 21 peripheral registers, UART RX, and 2.0 V ADC update. Pause/resume/stop calls returned successfully. Web test flow parsed 3 actual PASS results. |

## Files created or changed

- `include/stm32f407.h`: added STM32F407 RCC/GPIO/I2C/SPI register addresses and volatile register access definitions.
- `include/i2c.h`, `src/i2c.c`: added I2C1 setup, bounded polling, register read, and BMP180 ID check.
- `include/spi.h`, `src/spi.c`: added SPI1 setup and bounded full-duplex transfers.
- `firmware/main.c`: initializes UART/timer/sensor drivers, reports demo state, decodes and prints ADC sample, and handles initialization errors.
- `src/timer.c`: timer interrupt toggles PD12 and emits LED state lines in addition to the one-second tick.
- `tests/test_driver_errors.c`: expanded invalid argument coverage to I2C and SPI.
- `scripts/build.ps1`, `scripts/test-host.ps1`: include the new drivers in ARM and host builds.
- `tests/renode_peripherals.robot`: added LED/UART checks, BMP180 I2C test, and 1.0 V AD4011 SPI test.
- `renode/board.resc`: defines the STM32F4 Discovery board, BMP180 and AD4011 models, ADC channel, and 1.0 V source.
- `renode/run.resc`: headless firmware execution entry point.
- `renode/demo.resc`: GUI demo entry point with USART2 analyzer.
- `renode/gdb.resc`, `scripts/run-gdb.ps1`: Renode GDB server and ARM GDB client setup.
- `scripts/dashboard.py`: free Tkinter dashboard that launches Renode, reads live UART over a local TCP socket, decodes ADC voltage, and sends a UART test byte.
- `web/index.html`, `web/style.css`, `web/app.js`: responsive four-view local website with hardware schematic, live charts/console, register bit view, and test reports.
- `web/server.py`: standard-library HTTP API and Renode/TCP UART controller, register reader, ADC control, UART input, and Robot XML report parser.
- `.gitignore`: ignores Python bytecode generated while checking/running the dashboard.
- `.vscode/tasks.json`: added visual demo, GDB server, and GDB client tasks alongside build and validation tasks.
- `README.md`: full setup, architecture diagram, commands, peripheral summary, Renode model note, and learning guide link.
- `docs/STUDY_GUIDE.md`: beginner walkthrough from reset and memory mapping through tests and GDB.
- `PROJECT_LOG.md`: this implementation history and evidence record.

Existing host GPIO sources (`src/gpio.c`, `src/virtual_gpio.c`), their headers/tests, linker script, startup/vector table, and CMake configuration were retained from the existing project and inspected. They were not recreated.

## Commands run and observed outcomes

- `powershell -ExecutionPolicy Bypass -File .\scripts\build.ps1` — passed on final source; ARM ELF size reported text 3344 bytes, data 0 bytes, BSS 12 bytes.
- `powershell -ExecutionPolicy Bypass -File .\scripts\test-host.ps1` — passed: `GPIO validation passed (reset, configure, set/clear, bounds)` and `Driver error checks passed (UART, timer, NVIC, I2C, SPI bounds)`.
- `renode-test .\tests\renode_peripherals.robot` — first sandbox attempt could not acquire `the Renode user configuration lock`; no tests started on that attempt. Rerun with approved access to Renode's user config completed: all 3 tests `OK`, `Tests finished successfully :)`.
- Headless demo verification command `renode --console --disable-gui --execute 'include @renode/demo.resc; ...'` — initially blocked before starting by the AppData config-lock permission error. The user subsequently ran the GUI task and shared a screenshot with the USART analyzer showing repeated `LED_ON`, `LED_OFF`, and `TICK` messages.
- `$null = Get-Content .vscode/tasks.json -Raw | ConvertFrom-Json` — passed; VS Code tasks file parsed as valid JSON.
- `sysbus.usart2 WriteChar 80` in Renode — manually injected ASCII `P`; UART output showed `RX_OK`.
- `sysbus.gpioPortD.UserLED State` in Renode — returned `True` while LED was on.
- Renode monitor read at `0x40020C14` — observed GPIO-D output bit 12 high in the initial GPIO verification.
- GDB session: `target remote :3333`, `break main`, `continue`, `info registers pc sp`, `x/wx 0x40020C14`, `detach`, `quit` — connected; breakpoint hit at `main` (`0x08000294`); PC/SP and GPIO register were readable.
- Earlier staged checks read USART2 BRR/CR1, TIM2 PSC/ARR/CR1/DIER and NVIC masks/priorities; values and timer interrupt count are recorded in the stage history above.
- `python -m pip install --user -r requirements-test.txt` — initially blocked by sandbox network restrictions; with approved network access, dependencies installed. Existing packages were not reinstalled for the final run.
- `python -m py_compile scripts/dashboard.py` — passed after the TCP socket fix.
- `$null = Get-Content .vscode/tasks.json -Raw | ConvertFrom-Json` — passed after adding the dashboard task.
- Renode file-backend exploration — live UART data was captured, but reading the open capture file from Python later produced the traceback shown in the user's screenshot. The file backend was removed from the dashboard.
- Renode TCP socket integration check using `CreateServerSocketTerminal`, `connector Connect`, then Python `socket.create_connection` — passed after final changes; received `GPIO_READY`, `UART_READY`, `BMP180_READY`, `SPI_ADC_READY`, `SPI_ADC_RAW=009B26`, `LED_OFF`, `LED_ON`; sent byte `P` over the socket and received `RX_OK`.
- `python -m py_compile web/server.py scripts/dashboard.py` — passed.
- `node --check web/app.js` — passed.
- Python `HTMLParser` parsed `web/index.html` — passed.
- Local HTTP API integration — passed: served website; started Renode; read live core and peripheral registers; sent UART `P` and received `RX_OK`; changed ADC input to 2.0 V and observed 1.99999 V after firmware restart.
- Website **Run all tests** integration — first attempt could not launch `renode-test.bat` via Python. Updated backend to call Renode's installed `run_tests.py` with the wrapper's arguments. Retry passed: GPIO/UART/TIM2/NVIC integration, BMP180 I2C, and AD4011 SPI all `PASS` (3 passed, 0 failed, exit code 0).
- Robot report route — first HTTP request returned 404 because report files are at project root and web assets are in `web/`; added explicit `/report.html` and `/log.html` serving routes. Final loopback HTTP check passed: `/`, `/style.css`, `/app.js`, `/report.html`, and `/log.html` each returned 200.
- Live Renode control check — website backend `pause`, `resume`, and `stop` methods were called against a running Renode session and returned successfully.

## Simulator limitation and remaining learning tasks

Renode's installed STM32F4 platform uses a partially modeled STM32F1 I2C peripheral. It logs warnings for some GPIO open-drain and I2C CCR/TRISE/ACK register bits; some timing-register readback assertions were therefore removed. The BMP180 chip-ID transaction itself passed. Treat this as functional virtual validation, not proof of physical I2C timing or hardware compatibility. No physical board was used.

The optional portfolio publication was not performed. To finish the learning goal, the learner should work through `docs/STUDY_GUIDE.md`, explain each driver in their own words, and try the suggested one-change-at-a-time exercises. The project implementation is complete at the virtual-demo scope documented in README; DMA, clock-tree reconfiguration, sensor compensation, and additional peripherals remain optional extensions.
