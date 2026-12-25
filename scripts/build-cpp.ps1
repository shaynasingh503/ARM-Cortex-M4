$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot
$objectDir = Join-Path $projectRoot 'build/cpp-objects'
New-Item -ItemType Directory -Force -Path $objectDir | Out-Null

$common = @('-mcpu=cortex-m4', '-mthumb', '-ffreestanding', '-fno-builtin',
    '-ffunction-sections', '-fdata-sections', '-Wall', '-Wextra', '-Werror', '-Iinclude')
$objects = @()
foreach ($source in @('firmware/startup.c', 'src/uart.c', 'src/timer.c', 'src/nvic.c')) {
    $object = Join-Path $objectDir (([IO.Path]::GetFileNameWithoutExtension($source)) + '.o')
    & arm-none-eabi-gcc @common -std=c11 -c $source -o $object
    if ($LASTEXITCODE -ne 0) { throw "C compilation failed: $source" }
    $objects += $object
}
$cppObject = Join-Path $objectDir 'main_cpp.o'
& arm-none-eabi-g++ @common -std=c++11 -fno-exceptions -fno-rtti -fno-unwind-tables -fno-asynchronous-unwind-tables -c firmware/main.cpp -o $cppObject
if ($LASTEXITCODE -ne 0) { throw 'C++ compilation failed' }
$objects += $cppObject
& arm-none-eabi-gcc -mcpu=cortex-m4 -mthumb -nostdlib -nostartfiles -T linker/stm32f407.ld '-Wl,--gc-sections' '-Wl,--build-id=none' @objects -o build/firmware_cpp.elf
if ($LASTEXITCODE -ne 0) { throw 'C++ firmware link failed' }
& arm-none-eabi-size build/firmware_cpp.elf
