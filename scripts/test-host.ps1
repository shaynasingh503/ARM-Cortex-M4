$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot
New-Item -ItemType Directory -Force build | Out-Null

& gcc -std=c11 -Wall -Wextra -Werror -Iinclude `
    src/gpio.c src/virtual_gpio.c tests/test_gpio.c `
    -o build/gpio_validation.exe
if ($LASTEXITCODE -ne 0) {
    throw "Host GPIO validation build failed with exit code $LASTEXITCODE"
}

& .\build\gpio_validation.exe
if ($LASTEXITCODE -ne 0) {
    throw "Host GPIO validation failed with exit code $LASTEXITCODE"
}

& gcc -std=c11 -Wall -Wextra -Werror -Iinclude `
    src/uart.c src/timer.c src/nvic.c src/i2c.c src/spi.c tests/test_driver_errors.c `
    -o build/driver_error_validation.exe
if ($LASTEXITCODE -ne 0) {
    throw "Driver error validation build failed with exit code $LASTEXITCODE"
}

& .\build\driver_error_validation.exe
if ($LASTEXITCODE -ne 0) {
    throw "Driver error validation failed with exit code $LASTEXITCODE"
}
