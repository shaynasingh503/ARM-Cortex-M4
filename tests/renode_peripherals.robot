*** Settings ***
Suite Setup       Renode Suite Setup
Suite Teardown    Renode Suite Teardown
Resource          ${RENODEKEYWORDS}

*** Variables ***
${UART}           sysbus.usart2
${SAVE_LOGS}      False
${CREATE_SNAPSHOT_ON_FAIL}    False

*** Keywords ***
Load Cortex-M4 Firmware
    Execute Command             mach create
    Execute Command             machine LoadPlatformDescription @platforms/boards/stm32f4_discovery-kit.repl
    Execute Command             machine LoadPlatformDescriptionFromString "bmp180: Sensors.BMP180 @ i2c1 0x77"
    Execute Command             machine LoadPlatformDescriptionFromString "adc: Analog.AD4011_ADC @ spi1 { referenceVoltage: 3.3 }"
    Execute Command             machine LoadPlatformDescriptionFromString "vin: Analog.ADCChannelSource @ adc 0"
    Execute Command             sysbus.spi1.adc.vin Volts 1.0
    # Quoted plain paths work even when the project folder contains spaces.
    ${elf_path}=                 Join Path    ${CURDIR}    ..    build    firmware.elf
    Execute Command             sysbus LoadELF "${elf_path}"
    Create Terminal Tester      ${UART}

Start Cortex-M4
    Start Emulation

*** Test Cases ***
GPIO UART Timer And NVIC Integration
    Load Cortex-M4 Firmware
    Start Cortex-M4

    # These lines prove that C reached main and USART2 transmitted at 115200.
    Wait For Line On Uart        GPIO_READY
    Wait For Line On Uart        UART_READY
    Wait For Line On Uart        BMP180_READY
    Wait For Line On Uart        SPI_ADC_READY
    ${sample_line}=               Wait For Line On Uart    SPI_ADC_RAW=
    ${sample}=                    Evaluate                 int('${sample_line.Line}'.split('=')[1], 16)
    ${voltage}=                   Evaluate                 ${sample} * 3.3 / 131072
    Should Be True                abs(${voltage} - 1.0) < 0.00005
    Wait For Line On Uart         LED_OFF
    Wait For Line On Uart         LED_ON
    Wait For Line On Uart        TICK

    # Send input through the virtual USART. The RX ISR confirms it with a full line.
    Write Line To Uart           PING    waitForEcho=false
    Wait For Line On Uart        RX_OK

    ${gpio_mode}=                Execute Command    sysbus ReadDoubleWord 0x40020C00
    ${baud_divisor}=             Execute Command    sysbus ReadDoubleWord 0x40004408
    ${uart_control}=             Execute Command    sysbus ReadDoubleWord 0x4000440C
    ${timer_control}=            Execute Command    sysbus ReadDoubleWord 0x40000000
    ${timer_interrupt_enable}=   Execute Command    sysbus ReadDoubleWord 0x4000000C
    ${nvic_timer_enable}=        Execute Command    sysbus ReadDoubleWord 0xE000E100
    ${nvic_uart_enable}=         Execute Command    sysbus ReadDoubleWord 0xE000E104

    Should Contain    ${gpio_mode}               0x01000000
    Should Contain    ${baud_divisor}            0x0000008B
    Should Contain    ${uart_control}            0x0000202C
    Should Contain    ${timer_control}           0x00000001
    Should Contain    ${timer_interrupt_enable}  0x00000001
    Should Contain    ${nvic_timer_enable}       0x10000000
    Should Contain    ${nvic_uart_enable}        0x00000040

BMP180 I2C Chip ID
    Load Cortex-M4 Firmware
    Start Cortex-M4
    Wait For Line On Uart        BMP180_READY

    ${i2c_control}=              Execute Command    sysbus ReadDoubleWord 0x40005400
    ${gpio_mode}=                Execute Command    sysbus ReadDoubleWord 0x40020400
    ${gpio_alternate}=           Execute Command    sysbus ReadDoubleWord 0x40020420
    Should Contain    ${i2c_control}     0x00000001
    Should Contain    ${gpio_mode}       0x0000A280
    Should Contain    ${gpio_alternate}  0x44000000

AD4011 SPI ADC Reads 1 Volt
    Load Cortex-M4 Firmware
    Start Cortex-M4
    Wait For Line On Uart        SPI_ADC_READY
    ${sample_line}=              Wait For Line On Uart    SPI_ADC_RAW=
    ${sample}=                   Evaluate                 int('${sample_line.Line}'.split('=')[1], 16)
    ${voltage}=                  Evaluate                 ${sample} * 3.3 / 131072
    Should Be True               abs(${voltage} - 1.0) < 0.00005

