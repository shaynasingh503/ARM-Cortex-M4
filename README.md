# ARM Cortex-M4 | Embedded Systems

Bare-metal **Embedded C** and **C++** projects for the STM32F407 Cortex-M4, validated on the virtual STM32F4 Discovery board in Renode.

## Skills and technologies

| Area | Implementation |
|---|---|
| Embedded C | Startup code, interrupt handlers, register-level peripheral drivers |
| C++ | Bare-metal LED and UART application using a C++ board-support class |
| Microcontroller | ARM Cortex-M4, STM32F407 |
| Peripherals | GPIO, USART2, TIM2, NVIC, I2C1, SPI1 |
| Tools | ARM GNU Toolchain, Renode, GDB, CMake, CTest |

## Demonstrations

- **Embedded C firmware** — blinks the PD12 LED with timer interrupts, communicates over USART2, reads the BMP180 chip ID over I2C, and samples a modeled AD4011 ADC over SPI.
- **Embedded C++ firmware** — initializes the Discovery LED through a C++ class and uses the C drivers for UART and timer interrupts. The example prints `CPP_READY`, followed by LED transitions and timer heartbeats.
- **Host validation** — C and C++ GPIO tests and C driver argument checks.

## Architecture

```mermaid
flowchart TD
    C[Embedded C application<br/>firmware/main.c]
    CPP[Embedded C++ application<br/>firmware/main.cpp]
    C --> GCC[ARM GNU Toolchain]
    CPP --> GCC
    Drivers[C peripheral drivers<br/>src/]
    Startup[C startup and vector table<br/>firmware/startup.c]
    Drivers --> GCC
    Startup --> GCC
    GCC --> ELF[ARM firmware ELF]
    ELF --> Renode[Renode STM32F407 virtual board]
    Renode --> CPU[ARM Cortex-M4 CPU]
    CPU --> GPIO[GPIO D / PD12 LED]
    CPU --> UART[USART2 / PA2 and PA3]
    CPU --> TIM[TIM2 timer]
    CPU --> I2C[I2C1 / PB6 and PB7]
    CPU --> SPI[SPI1 / PA4–PA7]
    I2C --> BMP[BMP180 virtual sensor]
    SPI --> ADC[AD4011 virtual ADC]
    TIM --> NVIC[NVIC interrupt controller]
    UART --> NVIC
    NVIC --> ISR[C interrupt handlers]
    ISR --> GPIO
    ISR --> UART
    GDB[ARM GDB] -. optional debugging .-> Renode
```

The C and C++ applications are built separately. Both use the C startup code and peripheral drivers. The C application also exercises I2C and SPI sensor models. TIM2 and USART2 interrupts are routed through the NVIC to the C handlers.

## Results

### Renode UART demonstration

The USART2 analyzer shows LED transitions and timer heartbeat messages from the C firmware.

![Renode USART2 output](docs/images/renode-uart.png)

### Earlier dashboard prototype

This archived screenshot shows the earlier dashboard prototype during startup. Its dashboard implementation is not included in this repository.

![Earlier virtual microcontroller dashboard](docs/images/dashboard.png)

## Build and run

Install the ARM GNU Toolchain and Renode, and make them available on PATH. From the project directory in PowerShell, build and run the C firmware.

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build.ps1
renode --execute 'include @renode/demo.resc'
```

For the C++ firmware, use the separate build and Renode demo.

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build-cpp.ps1
renode --execute 'include @renode/cpp-demo.resc'
```

The USART2 analyzer displays firmware messages as the simulation runs. In the Renode monitor, `sysbus.usart2 WriteChar 80` sends ASCII P and the receive interrupt responds with `RX_OK`.

## Validation

Run the host C and C++ tests with CMake and a host C/C++ compiler.

```powershell
cmake -S . -B build/host
cmake --build build/host
ctest --test-dir build/host --output-on-failure
```

For the C firmware's peripheral integration tests, install the Renode test dependencies listed in `requirements-test.txt`, build the C firmware, and run `renode-test .\tests\renode_peripherals.robot`. The suite covers GPIO, UART, TIM2, NVIC, BMP180 I2C, and AD4011 SPI.

## Project structure

| Path | Purpose |
|---|---|
| `firmware/main.c` | Embedded C application |
| `firmware/main.cpp` | Embedded C++ application |
| `firmware/startup.c` | Reset handler and interrupt vector table |
| `include/`, `src/` | Register definitions and peripheral drivers |
| `linker/` | Flash and RAM memory layout |
| `renode/` | Virtual board and demonstration scripts |
| `tests/` | C, C++, and Renode validation |
| `scripts/` | Build and host validation commands |
| `docs/STUDY_GUIDE.md` | Firmware walkthrough |

The demonstrations use a virtual board. Physical hardware timing and electrical behavior have not been validated.
