# SPDX-License-Identifier: Apache-2.0

zephyr_include_directories(.)
zephyr_include_directories(${ZEPHYR_BASE}/arch/riscv/custom/nuclei)
zephyr_include_directories(${ZEPHYR_HAL_OPENLISA_MODULE_DIR}/include)

zephyr_sources(openlisa_soc.c)
zephyr_sources(openlisa_boot_header.S)
zephyr_sources_ifdef(CONFIG_OPENLISA_SYSTIMER openlisa_systimer.c)
zephyr_linker_sources(ROM_START SORT_KEY 0x0openlisa openlisa_boot_header.ld)

if(CONFIG_BUILD_OUTPUT_BIN)
  set_property(GLOBAL APPEND PROPERTY extra_post_build_commands
    COMMAND ${PYTHON_EXECUTABLE}
            ${CMAKE_CURRENT_LIST_DIR}/openlisa_patch_image.py
            ${PROJECT_BINARY_DIR}/${KERNEL_BIN_NAME}
    )
endif()

set(SOC_LINKER_SCRIPT ${ZEPHYR_BASE}/include/zephyr/arch/riscv/common/linker.ld CACHE INTERNAL "")
