// SPDX-License-Identifier: GPL-2.0-only
/* Xiaomi 12X: OnePlus frame ioctl subset on upstream CPU latency QoS.
 * No scheduler hooks, frequency overrides, or changes to task policy.
 */
#include <linux/init.h>
#include <linux/kernel.h>
#include <linux/ioctl.h>
#include <linux/of.h>
#include <linux/mutex.h>
#include <linux/pid.h>
#include <linux/pm_qos.h>
#include <linux/proc_fs.h>
#include <linux/sched/signal.h>
#include <linux/seq_file.h>
#include <linux/uaccess.h>
#include <linux/workqueue.h>
#include <linux/cred.h>
#include <linux/ktime.h>
#include "psyche_frame_ioctl.h"

#define FIRST_GROUP 5
#define GROUPS_NR 5
#define IME_GROUP 4
#define LATENCY_US 100
#define GAP_NS (48ULL * NSEC_PER_MSEC)
static DEFINE_MUTEX(frame_lock);
static struct pid *targets[FIRST_GROUP + GROUPS_NR];
static struct pm_qos_request latency;
static u64 last_hint, accepted;
static unsigned int frame_ms = 16;

static void expire_hint(struct work_struct *work)
{
	cpu_latency_qos_update_request(&latency, PM_QOS_DEFAULT_VALUE);
}
static DECLARE_DELAYED_WORK(expiry, expire_hint);

static bool is_service(void)
{
	return uid_eq(current_euid(), GLOBAL_ROOT_UID) ||
	       uid_eq(current_euid(), KUIDT_INIT(1000));
}

static bool allowed_task(void)
{
	int i;

	for (i = IME_GROUP; i < ARRAY_SIZE(targets); i++)
		if (targets[i] == task_tgid(current))
			return true;
	return false;
}

/* Called under frame_lock. Keep pid references so PID recycling cannot
 * transfer a hint grant to another process. Only system can assign groups.
 */
static int assign_group(const struct ofb_ctrl_data *d)
{
	int id = d->m_rtg.group_id;
	struct pid *next = NULL;

	if (d->stage == BOOST_MOVE_FG_IMS)
		id = IME_GROUP;
	else if (d->stage != BOOST_MOVE_FG && d->stage != BOOST_MOVE_BG)
		return -EOPNOTSUPP;
	else if (id == 0)
		id = FIRST_GROUP + 1;
	else if (id == -1 && d->stage == BOOST_MOVE_FG) {
		for (id = FIRST_GROUP; id < ARRAY_SIZE(targets); id++) {
			struct task_struct *task;

			if (!targets[id])
				break;
			task = get_pid_task(targets[id], PIDTYPE_TGID);
			if (!task)
				break;
			put_task_struct(task);
		}
		if (id == ARRAY_SIZE(targets))
			return -ENOSPC;
	} else if (id < FIRST_GROUP || id >= (int)ARRAY_SIZE(targets)) {
		return -EINVAL;
	}
	if (d->stage != BOOST_MOVE_BG && d->pid > 0 && d->tid != -1) {
		next = find_get_pid(d->pid);
		if (!next)
			return -ESRCH;
	}
	put_pid(targets[id]);
	targets[id] = next;
	return id;
}

static long service_ioctl(struct file *file, unsigned int cmd, unsigned long arg)
{
	struct ofb_ctrl_data d;
	int ret;

	if (!is_service())
		return -EPERM;
	if (cmd != CMD_ID_BOOST_HIT)
		return -ENOTTY;
	if (copy_from_user(&d, (void __user *)arg, sizeof(d)))
		return -EFAULT;
	mutex_lock(&frame_lock);
	ret = assign_group(&d);
	mutex_unlock(&frame_lock);
	return ret;
}

static long frame_ioctl(struct file *file, unsigned int cmd, unsigned long arg)
{
	struct ofb_ctrl_data d;
	int ret = 0;
	u64 now;

	if (cmd != CMD_ID_BOOST_HIT && cmd != CMD_ID_SET_FPS)
		return -ENOTTY;
	if (copy_from_user(&d, (void __user *)arg, sizeof(d)))
		return -EFAULT;
	mutex_lock(&frame_lock);
	if (!allowed_task() && !is_service()) {
		ret = -EPERM;
		goto out;
	}
	if (cmd == CMD_ID_SET_FPS) {
		if (d.vsyncNs < 8000000 || d.vsyncNs > 17000000)
			ret = -ERANGE;
		else
			frame_ms = DIV_ROUND_UP((unsigned int)d.vsyncNs, NSEC_PER_MSEC);
		goto out;
	}
	if (d.stage != BOOST_INPUT_START && d.stage != BOOST_FRAME_TIMEOUT) {
		ret = -EOPNOTSUPP;
		goto out;
	}
	now = ktime_get_ns();
	if (now - last_hint >= GAP_NS && !work_busy(&expiry.work)) {
		last_hint = now;
		cpu_latency_qos_update_request(&latency, LATENCY_US);
		if (!schedule_delayed_work(&expiry, msecs_to_jiffies(frame_ms)))
			cpu_latency_qos_update_request(&latency, PM_QOS_DEFAULT_VALUE);
		else
			accepted++;
	}
out:
	mutex_unlock(&frame_lock);
	return ret;
}

static int stats_show(struct seq_file *m, void *unused)
{
	mutex_lock(&frame_lock);
	seq_printf(m, "frame_ms %u\naccepted %llu\n", frame_ms, accepted);
	mutex_unlock(&frame_lock);
	return 0;
}

static const struct proc_ops app_ops = { .proc_ioctl = frame_ioctl };
static const struct proc_ops service_ops = { .proc_ioctl = service_ioctl };

static int __init psyche_frame_init(void)
{
	struct proc_dir_entry *dir, *sys;

	static_assert(sizeof(struct ofb_ctrl_data) == 48);
	static_assert(CMD_ID_BOOST_HIT == 0xc030de02UL);
	static_assert(BOOST_INPUT_START == 402);
	if (!of_machine_is_compatible("xiaomi,psyche"))
		return 0;
	dir = proc_mkdir("oplus_frame_boost", NULL);
	if (!dir)
		return -ENOMEM;
	cpu_latency_qos_add_request(&latency, PM_QOS_DEFAULT_VALUE);
	sys = proc_create("sys_ctrl", 0600, dir, &service_ops);
	if (!sys || !proc_create_single("psyche_stats", 0444, dir, stats_show) ||
	    !proc_create("ctrl", 0666, dir, &app_ops)) {
		proc_remove(dir);
		cpu_latency_qos_remove_request(&latency);
		return -ENOMEM;
	}
	proc_set_user(sys, KUIDT_INIT(1000), KGIDT_INIT(1000));
	return 0;
}
late_initcall(psyche_frame_init);
