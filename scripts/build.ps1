$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot
New-Item -ItemType Directory -Force build | Out-Null

$sources = @(
    'firmware/startup.c',
    'firmware/main.c',
    'src/uart.c',
    'src/timer.c',
    'src/nvic.c',
    'src/i2c.c',
    'src/spi.c'
)
$arguments = @(
    '-mcpu=cortex-m4', '-mthumb', '-ffreestanding', '-fno-builtin',
    '-nostdlib', '-nostartfiles', '-Wall', '-Wextra', '-Werror',
    '-Iinclude', '-T', 'linker/stm32f407.ld', '-Wl,--gc-sections',
    '-Wl,-Map=build/firmware.map', '-Wl,--build-id=none',
    '-o', 'build/firmware.elf'
) + $sources

& arm-none-eabi-gcc @arguments
if ($LASTEXITCODE -ne 0) {
    throw "ARM firmware build failed with exit code $LASTEXITCODE"
}
& arm-none-eabi-size build/firmware.elf
