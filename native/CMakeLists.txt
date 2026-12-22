cmake_minimum_required(VERSION 3.16)
project(blenjoy_native LANGUAGES C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)

add_library(blenjoy_bt SHARED
    src/blenjoy_bt.c
)

target_include_directories(blenjoy_bt PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}/include
)

target_compile_definitions(blenjoy_bt PRIVATE
    BLENJOY_EXPORTS
    UNICODE
    _UNICODE
)

if (MSVC)
    target_compile_options(blenjoy_bt PRIVATE /W4 /O2 /utf-8)
    target_link_libraries(blenjoy_bt PRIVATE ws2_32 bthprops)
else()
    target_compile_options(blenjoy_bt PRIVATE -Wall -Wextra -O2)
    target_link_libraries(blenjoy_bt PRIVATE ws2_32 bthprops)
endif()

add_executable(blenjoy_native_test
    tests/test_native.c
)
target_include_directories(blenjoy_native_test PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/include
)
target_link_libraries(blenjoy_native_test PRIVATE blenjoy_bt ws2_32)
if (MSVC)
    target_compile_options(blenjoy_native_test PRIVATE /W4 /utf-8)
endif()
