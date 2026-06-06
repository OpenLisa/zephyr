/*
 * Copyright (c) 2026 ListenAI
 *
 * SPDX-License-Identifier: Apache-2.0
 */

#define DT_DRV_COMPAT listenai_openlisa_systimer

#include <limits.h>
#include <stdint.h>

#include <zephyr/devicetree.h>
#include <zephyr/drivers/timer/system_timer.h>
#include <zephyr/init.h>
#include <zephyr/irq.h>
#include <zephyr/kernel.h>
#include <zephyr/spinlock.h>
#include <zephyr/sys/util.h>

#define OPENLISA_SYSTIMER_COUNTER_OFFSET 0x0U
#define OPENLISA_SYSTIMER_COMPARE_OFFSET 0x8U

#define TIMER_BASE DT_INST_REG_ADDR(0)
#define TIMER_IRQN DT_INST_IRQN(0)

#define CYC_PER_TICK \
	(uint32_t)(sys_clock_hw_cycles_per_sec() / CONFIG_SYS_CLOCK_TICKS_PER_SEC)

#define CYCLE_DIFF_MAX UINT32_MAX
#define CYCLES_MAX_1 ((uint64_t)INT32_MAX * (uint64_t)CYC_PER_TICK)
#define CYCLES_MAX_2 ((uint64_t)CYCLE_DIFF_MAX)
#define CYCLES_MAX_3 MIN(CYCLES_MAX_1, CYCLES_MAX_2)
#define CYCLES_MAX_4 (CYCLES_MAX_3 / 2U + CYCLES_MAX_3 / 4U)
#define CYCLES_MAX   ((uint32_t)(CYCLES_MAX_4 + LSB_GET(CYCLES_MAX_4)))

static struct k_spinlock lock;
static uint32_t last_count;
static uint32_t last_ticks;
static uint32_t last_elapsed;

#if defined(CONFIG_TEST)
const int32_t z_sys_timer_irq_for_test = TIMER_IRQN;
#endif

static volatile uint32_t *openlisa_systimer_reg(uint32_t offset)
{
	return (volatile uint32_t *)(TIMER_BASE + offset);
}

static uint32_t openlisa_systimer_count(void)
{
	return *openlisa_systimer_reg(OPENLISA_SYSTIMER_COUNTER_OFFSET);
}

static void openlisa_systimer_set_compare(uint32_t count)
{
	*openlisa_systimer_reg(OPENLISA_SYSTIMER_COMPARE_OFFSET) = count;
}

static void openlisa_systimer_isr(const void *arg)
{
	ARG_UNUSED(arg);

	k_spinlock_key_t key = k_spin_lock(&lock);
	uint32_t now = openlisa_systimer_count();
	uint32_t dcycles = now - last_count;
	uint32_t dticks = dcycles / CYC_PER_TICK;

	if (dticks == 0U) {
		dticks = 1U;
	}

	last_count += dticks * CYC_PER_TICK;
	last_ticks += dticks;
	last_elapsed = 0U;

	if (!IS_ENABLED(CONFIG_TICKLESS_KERNEL)) {
		openlisa_systimer_set_compare(last_count + CYC_PER_TICK);
	}

	k_spin_unlock(&lock, key);

	sys_clock_announce(IS_ENABLED(CONFIG_TICKLESS_KERNEL) ? dticks : 1U);
}

uint32_t sys_clock_elapsed(void)
{
	if (!IS_ENABLED(CONFIG_TICKLESS_KERNEL)) {
		return 0U;
	}

	k_spinlock_key_t key = k_spin_lock(&lock);
	uint32_t now = openlisa_systimer_count();
	uint32_t dcycles = now - last_count;
	uint32_t dticks = dcycles / CYC_PER_TICK;

	last_elapsed = dticks;
	k_spin_unlock(&lock, key);

	return dticks;
}

void sys_clock_set_timeout(int32_t ticks, bool idle)
{
	ARG_UNUSED(idle);

	if (!IS_ENABLED(CONFIG_TICKLESS_KERNEL)) {
		return;
	}

	k_spinlock_key_t key = k_spin_lock(&lock);
	uint32_t next;
	uint32_t now;

	if (ticks == K_TICKS_FOREVER) {
		next = last_count + CYCLES_MAX;
	} else if (ticks <= 0) {
		next = openlisa_systimer_count() + CYC_PER_TICK;
	} else {
		next = (last_ticks + last_elapsed + (uint32_t)ticks) * CYC_PER_TICK;
		if ((next - last_count) > CYCLES_MAX) {
			next = last_count + CYCLES_MAX;
		}

		now = openlisa_systimer_count();
		if ((next - now) < (CYC_PER_TICK / 8U)) {
			next += CYC_PER_TICK;
		}
	}

	openlisa_systimer_set_compare(next);
	k_spin_unlock(&lock, key);
}

uint32_t sys_clock_cycle_get_32(void)
{
	return openlisa_systimer_count();
}

static int openlisa_systimer_init(void)
{
	uint32_t now;

	IRQ_CONNECT(TIMER_IRQN, 0, openlisa_systimer_isr, NULL, 0);

	now = openlisa_systimer_count();
	last_ticks = now / CYC_PER_TICK;
	last_count = last_ticks * CYC_PER_TICK;
	last_elapsed = 0U;

	openlisa_systimer_set_compare(last_count + CYC_PER_TICK);
	irq_enable(TIMER_IRQN);

	return 0;
}

SYS_INIT(openlisa_systimer_init, PRE_KERNEL_2, CONFIG_SYSTEM_CLOCK_INIT_PRIORITY);
