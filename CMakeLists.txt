cmake_minimum_required(VERSION 3.16)
project(virtual_cortex_m4 C CXX)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

add_library(virtual_gpio src/virtual_gpio.c src/gpio.c)
target_include_directories(virtual_gpio PUBLIC include)

if(MSVC)
  target_compile_options(virtual_gpio PRIVATE /W4)
else()
  target_compile_options(virtual_gpio PRIVATE -Wall -Wextra -Werror)
endif()

enable_testing()
add_executable(test_gpio tests/test_gpio.c)
target_link_libraries(test_gpio PRIVATE virtual_gpio)
add_test(NAME gpio_validation COMMAND test_gpio)

add_executable(test_gpio_cpp tests/test_gpio.cpp)
target_compile_features(test_gpio_cpp PRIVATE cxx_std_11)
target_link_libraries(test_gpio_cpp PRIVATE virtual_gpio)
add_test(NAME gpio_cpp_validation COMMAND test_gpio_cpp)
