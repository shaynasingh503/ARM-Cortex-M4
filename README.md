# Virtual ARM Cortex-M4 — bare-metal drivers and validation

This project builds Embedded C firmware for an STM32F407 Cortex-M4 and runs it on Renode's virtual STM32F4 Discovery board. Drivers access memory-mapped registers directly; the firmware does not use Arduino libraries or STM32 HAL.

## Languages

- **Embedded C (C11)** — bare-metal firmware, startup code, and peripheral drivers.
- **C++ (C++11 or newer)** — host-side GPIO validation linked against the C driver library in `tests/test_gpio.cpp`.
- **Python** — local dashboard and simulation control.
- **HTML, CSS, and JavaScript** — browser dashboard.

The Cortex-M4 firmware is compiled as C. The C++ test runs on the host through CMake and CTest.

The board firmware drives the PD12 LED with TIM2 interrupts, writes and receives on USART2, reads a BMP180 chip ID over I2C1, and samples a modeled AD4011 ADC over SPI1. A free local website provides hardware, telemetry, register, and test report views. A separate Tkinter desktop dashboard is also included.

## Result screenshots

### Virtual microcontroller dashboard

The Tkinter dashboard displays the firmware event stream and peripheral status. The screenshot captures the dashboard while its status cards are still waiting for telemetry.

![Virtual microcontroller dashboard](docs/images/dashboard.png)

### Renode UART output

The Renode monitor and USART2 analyzer show the running firmware's LED transitions and timer heartbeat messages.

![Renode monitor and USART2 output](docs/images/renode-uart.png)

## Live demonstration

The live dashboard runs locally with Renode and the ARM GNU Toolchain installed and available on PATH. GitHub displays the screenshots above, and visitors can run the simulation after cloning the repository.

From the project directory in PowerShell, build the firmware and start the website.

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build.ps1
python web/server.py
```

Open `http://127.0.0.1:8765` if the browser does not open automatically. Select **Start**, then **Live dashboard** to watch UART messages and timer updates. Send ASCII text using the serial monitor to exercise UART receive. The **Test reports** view can run the Renode validation suite when its dependencies are installed.

Press **Ctrl+C** in the server terminal to stop the demonstration. GitHub Pages alone cannot run the Renode process or the Python backend.

During a local verification run, Renode reported a ready BMP180, 10 timer ticks, an ADC reading of approximately 0.99998 V, and one received UART byte after sending `P`.

## Project structure

```text
ARM Cortex - M4/
├── .vscode/tasks.json             # Build, demos, website, tests, and GDB tasks
├── docs/STUDY_GUIDE.md            # Walkthrough to learn the implementation
├── firmware/
│   ├── main.c                     # Initializes peripherals and runs the demo
│   └── startup.c                  # Vector table and C data/BSS initialization
├── include/
│   ├── stm32f407.h               # Register addresses and volatile access macros
│   ├── uart.h, timer.h, nvic.h   # UART, timer, and interrupt APIs
│   ├── i2c.h, spi.h              # I2C and SPI APIs
│   └── gpio.h, virtual_gpio.h    # Host-only GPIO teaching model
├── linker/stm32f407.ld           # Flash, RAM, vector, and section placement
├── renode/
│   ├── board.resc                # Virtual board plus BMP180 and AD4011 models
│   ├── run.resc                  # Headless board execution
│   ├── demo.resc                 # GUI demo with USART2 analyzer
│   └── gdb.resc                  # Renode GDB server
├── scripts/
│   ├── build.ps1                 # ARM cross-compilation
│   ├── dashboard.py              # Live peripheral dashboard (Tkinter)
│   ├── run-gdb.ps1               # Start the ARM GDB client
│   └── test-host.ps1             # Host GPIO and invalid-input checks
├── web/
│   ├── index.html                # Four-view local project website
│   ├── style.css                 # Responsive offline styling
│   ├── app.js                    # Views, charts, controls, and reports
│   └── server.py                 # Local API, Renode controller, UART bridge
├── src/                           # Register-level drivers
├── tests/
│   ├── renode_peripherals.robot  # Core, BMP180 I2C, and AD4011 SPI tests
│   ├── test_gpio.c               # Host virtual GPIO checks
│   └── test_driver_errors.c      # Invalid-argument checks
├── requirements-test.txt         # Free Python test dependencies
└── PROJECT_LOG.md                # Changes, commands, test results, remaining tasks
```

## Architecture

```mermaid
flowchart LR
    C[Embedded C firmware] -->|ARM GNU compiler| ELF[firmware.elf]
    ELF -->|Renode board script| MCU[STM32F407 Cortex-M4]
    MCU --> GPIO[GPIO D / PD12 LED]
    MCU --> UART[USART2 / PA2 TX, PA3 RX]
    MCU --> TIM[TIM2]
    MCU --> I2C[I2C1 / PB6-PB7]
    MCU --> SPI[SPI1 / PA4-PA7]
    I2C --> BMP[BMP180 virtual sensor]
    SPI --> ADC[AD4011 virtual ADC]
    TIM --> NVIC[NVIC IRQ 28]
    UART --> NVIC2[NVIC IRQ 38]
    NVIC --> ISR[C interrupt handlers]
    NVIC2 --> ISR
    ISR --> GPIO
    ISR --> UART
    Web[Browser website] <-->|Local HTTP API| Python[Python standard-library server]
    Python -->|TCP UART| MCU
    Python -->|Live register reads| MCU
    Python -->|Run suite / parse XML| RF[Robot Framework]
    RF -->|Peripheral assertions| MCU
    GDB[ARM GDB] -->|GDB remote protocol| MCU
```

## Set up and build in VS Code

Open the project folder in VS Code (`code .` from PowerShell in this directory). The terminal commands below use tools installed at no cost: Renode, ARM GNU Toolchain, Python, and Robot Framework.

Install the free test dependencies once:

```powershell
python -m pip install --user -r requirements-test.txt
```

Build the ARM ELF:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build.ps1
```

This compiles the startup, firmware, and drivers for `-mcpu=cortex-m4 -mthumb`, creating `build/firmware.elf` and `build/firmware.map`. In VS Code, use **Terminal → Run Build Task → Build Cortex-M4 firmware**.

The linker puts code and the vector table in flash at `0x08000000` and RAM at `0x20000000`. Reset copies `.data`, clears `.bss`, then calls `main`.

## Run and observe the virtual MCU

For a text-only Renode session:

```powershell
renode --console --disable-gui --execute 'include @renode/run.resc'
```

For the graphical demo, use **Terminal → Run Task → Run visual Renode demo**. It opens Renode with the USART2 analyzer; the UART output includes `GPIO_READY`, `UART_READY`, `BMP180_READY`, the AD4011 sample, `LED_ON`/`LED_OFF`, and `TICK`.

For a live peripheral dashboard, use **Terminal → Run Task → Open Virtual Microcontroller Dashboard**. The Python/Tkinter window starts Renode when you click **Start simulation** and connects to USART2 through Renode's local TCP socket terminal. It displays the LED state, UART status, BMP180/I2C, AD4011/SPI, measured ADC voltage, timer heartbeat count, and recent events. Click **Send UART P** to exercise the USART2 receive interrupt; the dashboard should show `RX OK`. Close other Renode sessions first because Renode locks its user configuration while a session is running. Tkinter is included with most Windows Python installations; no dashboard pip package is needed.

### Open the four-view project website

In VS Code, choose **Terminal → Run Task → Open Virtual ARM Cortex-M4 Website**. This builds the firmware, starts the local Python server, and opens `http://127.0.0.1:8765`. It uses Python's standard library and browser HTML/CSS/JavaScript; no extra packages or external network requests are needed.

- **Virtual hardware:** board diagram and live PD12 LED state. Change the ADC input and apply it to restart the firmware. PA0 is marked as unconfigured; PD13–PD15 are not driven by this firmware.
- **Live dashboard:** firmware UART text, LED transitions, timer heartbeat, BMP180 detection, and AD4011 voltage. UART input can be sent from the page. The ADC is sampled at firmware boot. The firmware checks BMP180 chip ID `0x55` but does not yet sample temperature or pressure.
- **Register viewer:** click **Read registers** to query live Cortex-M4 core registers and memory-mapped peripheral registers. The core pauses briefly during the snapshot and resumes if it was running.
- **Test reports:** click **Run all tests** to run the Robot Framework suite and show results parsed from the generated XML. The website stops its Renode process before running tests to avoid a Renode configuration lock conflict.

The website binds to `127.0.0.1`, so it is available only on this computer. Stop the server with **Ctrl+C** in its VS Code terminal. The website shows current test results only; stored test history and PDF export are not implemented.

The Renode monitor can read the modeled LED state directly:

```text
sysbus.gpioPortD.UserLED State
```

It returns `True` or `False`. The LED is wired to PD12 in Renode's STM32F4 Discovery board model. You can also inspect GPIO's output register at `0x40020C14`.

### Try interactive UART receive

At the Renode monitor prompt, send ASCII `P` (decimal byte 80) into USART2:

```text
sysbus.usart2 WriteChar 80
```

The USART2 receive interrupt handles it and the analyzer should show `RX_OK`. To send `PING`, send bytes `80`, `73`, `78`, and `71` one at a time. The firmware acknowledges each received byte.

Type `quit` in the Renode monitor to close the simulation.

## Run the automated tests

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build.ps1
renode-test .\tests\renode_peripherals.robot
powershell -ExecutionPolicy Bypass -File .\scripts\test-host.ps1
```

Or choose **Terminal → Run Task → Run Renode peripheral tests** and **Run host GPIO validation**. The Renode suite has separate cases for GPIO/UART/TIM2/NVIC integration, BMP180 I2C chip-ID access, and AD4011 SPI voltage sampling. It verifies the configured 1.0 V input within 0.00005 V. The host suite checks GPIO behavior and rejects invalid UART, timer, NVIC, I2C, and SPI arguments.

Renode writes `robot_output.xml`, `log.html`, and `report.html` in the project root. Generated reports, firmware, and Renode logs are ignored by Git.

## Debug with GDB

Run these tasks in two VS Code terminals:

1. **Terminal → Run Task → Start Renode GDB server** starts the simulated board and waits on TCP port 3333.
2. **Terminal → Run Task → Connect ARM GDB** starts `arm-none-eabi-gdb` with the ELF symbols.

At the GDB prompt, connect and stop at `main`:

```text
target remote :3333
break main
continue
info registers pc sp
x/wx 0x40020C14
```

`continue` begins emulation when the server uses `autostartEmulation=true`. `break main` pauses before peripheral initialization; step over instructions or set a breakpoint in `TIM2_IRQHandler` to inspect the LED update. Renode's [GDB guide](https://renode.readthedocs.io/en/latest/debugging/gdb.html) explains the remote protocol and virtual-time behavior.

## Drivers and register map

| Peripheral | Address / pins | What the driver does |
|---|---|---|
| GPIOA/GPIOD | `0x40020000` / `0x40020C00` | USART alternate functions; PD12 LED output toggled by BSRR |
| RCC AHB1ENR | `0x40023830` | Enables GPIO clocks |
| RCC APB1ENR | `0x40023840` | Enables USART2, TIM2, and I2C1 clocks |
| RCC APB2ENR | `0x40023844` | Enables SPI1 clock |
| USART2 | `0x40004400`, PA2/PA3 AF7 | 115200 baud; bounded TX wait and RX interrupt acknowledgement |
| TIM2 | `0x40000000` | PSC 9999 and ARR 99 produce a 100 ms update on Renode's 10 MHz timer model |
| NVIC | `0xE000E100`, `0xE000E280`, `0xE000E400` | Range-checked IRQ enable/disable and priority setup |
| I2C1 | `0x40005400`, PB6/PB7 AF4 | Standard-mode register access to BMP180 address `0x77`, chip ID register `0xD0` |
| SPI1 | `0x40013000`, PA4-PA7 | Full-duplex 8-bit transfer to the AD4011 virtual ADC |

`include/stm32f407.h` uses `volatile` pointers so the compiler emits actual bus accesses. The vector table routes external IRQ 28 to `TIM2_IRQHandler` and IRQ 38 to `USART2_IRQHandler`.

## Renode model limits

Renode supplies the CPU, memory, GPIO, UART, timer, and sensor models; this project does not simulate transistor-level electronics or validate a physical board. The installed STM32F4 platform currently uses Renode's `STM32F1_I2C` model for I2C1. It logs warnings for some GPIO open-drain and I2C CCR/TRISE/ACK bits as unhandled, even though the BMP180 chip-ID transaction succeeds in the integration test. Treat the I2C timing as a functional demonstration, not an electrical timing measurement. The SPI ADC test validates sensor data through the Renode model.

The timer prescaler is based on the 10 MHz input configured in the Renode platform. Change it if the modeled timer clock changes. Other unimplemented extensions include DMA, clock-tree reconfiguration, I2C temperature compensation, and more STM32 peripherals.

## Learn the code

Use [docs/STUDY_GUIDE.md](docs/STUDY_GUIDE.md) to trace reset to `main`, then study each driver from its header through its C implementation and Renode test. [PROJECT_LOG.md](PROJECT_LOG.md) records implementation changes, commands, observed results, and remaining learning tasks.
