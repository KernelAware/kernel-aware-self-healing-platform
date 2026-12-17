import ctypes
import logging
import os
import threading
from pathlib import Path

from .event_reader import event_from_bcc
from .process_events import EVENT_TYPE_NAMES

logger = logging.getLogger(__name__)

_PROGRAM = r'''
#include <uapi/linux/ptrace.h>
struct event_t { u32 event_type; u32 pid; u32 tgid; char comm[16]; u64 value; };
BPF_PERF_OUTPUT(events);
static int emit(void *ctx, u32 type, u32 pid, u32 tgid, u64 value) {
  struct event_t event = {};
  event.event_type = type; event.pid = pid; event.tgid = tgid; event.value = value;
  bpf_get_current_comm(&event.comm, sizeof(event.comm)); events.perf_submit(ctx, &event, sizeof(event));
  return 0;
}
int trace_process_start(void *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 1, id, id >> 32, 0); }
int trace_process_exit(void *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 2, id, id >> 32, 0); }
int trace_process_exec(void *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 3, id, id >> 32, 0); }
int trace_sched_switch(void *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 9, id, id >> 32, 0); }
int trace_cpu_migration(void *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 14, id, id >> 32, 0); }
int trace_run_queue_latency(void *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 15, id, id >> 32, 0); }
int trace_cpu_time(void *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 16, id, id >> 32, 0); }
int trace_cpu_throttling(void *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 17, id, id >> 32, 0); }
int trace_interrupt(void *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 18, id, id >> 32, 0); }
int trace_softirq(void *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 19, id, id >> 32, 0); }
int trace_page_fault(void *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 10, id, id >> 32, 0); }
int trace_oom_kill(void *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 4, id, id >> 32, 0); }
int trace_signal_generate(void *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 12, id, id >> 32, 0); }
int trace_tcp_receive_reset(void *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 8, id, id >> 32, 0); }
int trace_block_io(void *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 11, id, id >> 32, 0); }
int trace_tcp_v4_connect(struct pt_regs *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 5, id, id >> 32, 0); }
int trace_tcp_close(struct pt_regs *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 6, id, id >> 32, 0); }
int trace_tcp_retransmit_skb(struct pt_regs *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 7, id, id >> 32, 0); }
int trace_blk_account_io_start(struct pt_regs *ctx) { u64 id = bpf_get_current_pid_tgid(); return emit(ctx, 11, id, id >> 32, 0); }
'''


class EBPFManager:
    """Optional BCC prototype. Kernel tracepoints remain the source of truth."""

    def __init__(self, system_id: int, on_event, stop_event: threading.Event | None = None):
        self.system_id = system_id
        self.on_event = on_event
        self.stop_event = stop_event or threading.Event()
        self.bpf = None

    @staticmethod
    def _service_for_pid(pid: int) -> str | None:
        try:
            cgroup = Path(f"/proc/{pid}/cgroup").read_text()
            for line in cgroup.splitlines():
                path = line.rsplit(":", 1)[-1]
                unit = next((part for part in path.split("/") if part.endswith((".service", ".scope"))), None)
                if unit:
                    return unit
        except (OSError, ValueError):
            return None
        return None

    def run(self):
        try:
            from bcc import BPF
        except ImportError:
            logger.error("eBPF disabled: python-bcc is not installed")
            return
        try:
            self.bpf = BPF(text=_PROGRAM)
            self.bpf["events"].open_perf_buffer(self._handle_event, page_cnt=64)
            for tracepoint, function in (
                ("sched:sched_process_fork", "trace_process_start"),
                ("sched:sched_process_exit", "trace_process_exit"),
                ("sched:sched_process_exec", "trace_process_exec"),
                ("sched:sched_switch", "trace_sched_switch"),
                # CPU scheduling and runtime signals.
                ("sched:sched_stat_runtime", "trace_cpu_time"),
                ("sched:sched_migrate_task", "trace_cpu_migration"),
                ("sched:sched_wakeup", "trace_run_queue_latency"),
                ("sched:sched_cfs_bandwidth_cfs_throttle", "trace_cpu_throttling"),
                # Interrupt accounting signals.
                ("irq:irq_handler_entry", "trace_interrupt"),
                ("irq:softirq_entry", "trace_softirq"),
                ("exceptions:page_fault_user", "trace_page_fault"),
                ("oom:oom_kill", "trace_oom_kill"),
                ("signal:signal_generate", "trace_signal_generate"),
                ("tcp:tcp_receive_reset", "trace_tcp_receive_reset"),
                ("block:block_rq_issue", "trace_block_io"),
            ):
                try:
                    self.bpf.attach_tracepoint(tp=tracepoint, fn_name=function)
                except Exception:
                    logger.debug("Optional eBPF tracepoint unavailable: %s", tracepoint)
            for kernel_symbol, function in (
                ("tcp_v4_connect", "trace_tcp_v4_connect"),
                ("tcp_close", "trace_tcp_close"),
                ("tcp_retransmit_skb", "trace_tcp_retransmit_skb"),
                ("blk_account_io_start", "trace_blk_account_io_start"),
            ):
                try:
                    self.bpf.attach_kprobe(event=kernel_symbol, fn_name=function)
                except Exception:
                    logger.debug("Optional eBPF hook unavailable: %s", kernel_symbol)
            logger.info("eBPF collector started for system_id=%s", self.system_id)
            while not self.stop_event.is_set():
                self.bpf.perf_buffer_poll(timeout=200)
        except Exception:
            logger.exception("eBPF collector could not start; normal monitoring remains active")
        finally:
            self.close()

    def _handle_event(self, _cpu, data, _size):
        event = self.bpf["events"].event(data)
        pid = int(event.pid)
        payload = {
            "event_type": EVENT_TYPE_NAMES.get(int(event.event_type)),
            "pid": pid or None,
            "tgid": int(event.tgid) or None,
            "process_name": bytes(event.comm).split(b"\0", 1)[0].decode(errors="replace") or None,
            "service_name": self._service_for_pid(pid) if pid else None,
            "event_details": {"value": int(event.value)} if event.value else {},
        }
        if payload["event_type"]:
            self.on_event(event_from_bcc(payload, self.system_id))

    def close(self):
        if self.bpf is not None:
            self.bpf.cleanup()
            self.bpf = None
