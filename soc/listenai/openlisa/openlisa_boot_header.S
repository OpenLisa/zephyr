/*
 * SPDX-License-Identifier: Apache-2.0
 */

#include <zephyr/toolchain.h>

#if defined(CONFIG_SOC_LISTENAI_ARCS)
#define OPENLISA_IMAGE_HEADER_OFFSET 320
#elif defined(CONFIG_SOC_LISTENAI_VENUSA)
#define OPENLISA_IMAGE_HEADER_OFFSET 272
#else
#error "Unsupported OpenLISA SoC"
#endif

#define OPENLISA_IMAGE_TARGET_CORE_MAGIC 0x5443
#define OPENLISA_CSR_MCACHE_CTL 0x7ca
#define OPENLISA_CSR_CCM_MCOMMAND 0x7cc
#define OPENLISA_CSR_CCM_FPIPE 0x4cf
#define OPENLISA_MCACHE_CTL_IC_EN 0x00000001
#define OPENLISA_MCACHE_CTL_DC_EN 0x00010000
#define OPENLISA_CCM_DC_INVAL_ALL 0x17
#define OPENLISA_CCM_IC_INVAL_ALL 0x0d

GTEXT(__start)
GDATA(openlisa_vector_base)

.section .openlisa_boot_header, "ax"

openlisa_vector_base:
	.option push
	.option norvc
#if defined(CONFIG_SOC_LISTENAI_ARCS)
	j openlisa_entry
	.align 2
	.rept (OPENLISA_IMAGE_HEADER_OFFSET / 4) - 3
	.word openlisa_default_handler
	.endr
	.word 0
	.word 0
#else
#if defined(CONFIG_OPENLISA_BOOT_DEBUG_UART_MARKER) && defined(CONFIG_SOC_LISTENAI_VENUSA)
	li t0, 0x45100010
	lw t1, 0(t0)
	andi t1, t1, -32
	ori t1, t1, 6
	sw t1, 0(t0)

	li t0, 0x44100090
	lw t1, 0(t0)
	andi t1, t1, -32
	ori t1, t1, 2
	sw t1, 0(t0)

	li t0, 0x4310001c
	li t1, 0x0020c9c6
	sw t1, 0(t0)

	li t0, 0x43800000
	li t1, 0x00000003
	sw t1, 0(t0)

	li t2, 'V'
	li t5, 20000
4:
	li t3, 1000
	li t4, 0x00001f00
1:
	lw t1, 4(t0)
	and t1, t1, t4
	bnez t1, 2f
	addi t3, t3, -1
	bnez t3, 1b
	j 3f
2:
	sw t2, 8(t0)
3:
	addi t5, t5, -1
	bnez t5, 4b
#endif
	j __start
	.option pop

	.fill OPENLISA_IMAGE_HEADER_OFFSET - (. - openlisa_vector_base), 1, 0
#endif

	.ascii "Hr"
	.byte 0x01, 0x04
	.word 0
	.word openlisa_vector_base
	.byte 0x01, 0x00, 0x03
	.byte 0x00

#if defined(CONFIG_SOC_LISTENAI_ARCS)
	.ascii "ARCS", "_APP", "\0\0\0\0"
#elif defined(CONFIG_SOC_LISTENAI_VENUSA)
	.ascii "VENUSA", "_APP", "\0\0"
#endif

	.short 0
	.short 0
	.byte CONFIG_RV_BOOT_HART, 0
	.short OPENLISA_IMAGE_TARGET_CORE_MAGIC
	.word 0
	.word 0
	.word 0
	.word 0
	.word 0
	.word 0
	.short 0
	.short 0

#if defined(CONFIG_SOC_LISTENAI_ARCS)
openlisa_default_handler:
	wfi
	j openlisa_default_handler

openlisa_entry:
	li t0, OPENLISA_MCACHE_CTL_IC_EN | OPENLISA_MCACHE_CTL_DC_EN
	csrc OPENLISA_CSR_MCACHE_CTL, t0
	li t0, OPENLISA_CCM_DC_INVAL_ALL
	csrw OPENLISA_CSR_CCM_MCOMMAND, t0
	li t0, OPENLISA_CCM_IC_INVAL_ALL
	csrw OPENLISA_CSR_CCM_MCOMMAND, t0
	li t0, 1
	csrw OPENLISA_CSR_CCM_FPIPE, t0
	fence rw, rw
	fence.i

#if defined(CONFIG_OPENLISA_BOOT_DEBUG_UART_MARKER)
	li t0, 0x47500008
	lw t1, 0(t0)
	andi t1, t1, -32
	ori t1, t1, 2
	sw t1, 0(t0)

	li t0, 0x4750000c
	lw t1, 0(t0)
	andi t1, t1, -32
	ori t1, t1, 2
	sw t1, 0(t0)

	li t0, 0x46000014
	li t1, 0x0020c9c6
	sw t1, 0(t0)

	li t0, 0x46a00000
	li t1, 0x00000003
	sw t1, 0(t0)

	li t2, 'Z'
	li t5, 256
4:
	li t3, 1000
	li t4, 0x00001f00
1:
	lw t1, 4(t0)
	and t1, t1, t4
	bnez t1, 2f
	addi t3, t3, -1
	bnez t3, 1b
	j 3f
2:
	sw t2, 8(t0)
3:
	addi t5, t5, -1
	bnez t5, 4b
#endif
	j __start
	.option pop
#endif
