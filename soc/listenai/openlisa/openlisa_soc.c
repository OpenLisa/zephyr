/*
 * Copyright (c) 2026 ListenAI
 *
 * SPDX-License-Identifier: Apache-2.0
 */

#include <stdint.h>

#include <zephyr/toolchain.h>

#define OPENLISA_MTIME_DIV_MAX 63U

#if defined(CONFIG_SOC_LISTENAI_ARCS)
#define OPENLISA_MTIME_CFG_REG 0x46000010U
#define OPENLISA_MTIME_DIV     24U
#define OPENLISA_MTIME_DIV_POS 9U
#define OPENLISA_MTIME_DIV_MSK 0x00007e00U
#define OPENLISA_MTIME_LD_MSK  0x00008000U
#define OPENLISA_MTIME_EN_MSK  0x00010000U
#elif defined(CONFIG_SOC_LISTENAI_VENUSA)
#define OPENLISA_MTIME_CFG_REG 0x43100018U
#define OPENLISA_MTIME_DIV     48U
#define OPENLISA_MTIME_DIV_POS 12U
#define OPENLISA_MTIME_DIV_MSK 0x0003f000U
#define OPENLISA_MTIME_LD_MSK  0x00040000U
#define OPENLISA_MTIME_EN_MSK  0x00080000U
#endif

static void openlisa_mtime_clock_enable(void)
{
#if defined(OPENLISA_MTIME_CFG_REG)
	volatile uint32_t *mtime_cfg = (volatile uint32_t *)OPENLISA_MTIME_CFG_REG;
	uint32_t cfg;

	BUILD_ASSERT(OPENLISA_MTIME_DIV > 0U);
	BUILD_ASSERT(OPENLISA_MTIME_DIV <= OPENLISA_MTIME_DIV_MAX);

	cfg = *mtime_cfg;
	cfg &= ~(OPENLISA_MTIME_DIV_MSK | OPENLISA_MTIME_LD_MSK);
	cfg |= OPENLISA_MTIME_DIV << OPENLISA_MTIME_DIV_POS;
	*mtime_cfg = cfg;
	__asm__ volatile("fence rw, rw" ::: "memory");
	*mtime_cfg = cfg | OPENLISA_MTIME_LD_MSK | OPENLISA_MTIME_EN_MSK;
#endif
}

void soc_prep_hook(void)
{
	openlisa_mtime_clock_enable();
}
