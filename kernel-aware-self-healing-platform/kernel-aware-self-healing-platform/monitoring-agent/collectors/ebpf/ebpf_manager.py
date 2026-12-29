
import logging
import os
import threading
from pathlib import Path

from bcc import BPF

from .event_reader import event_from_bcc
from .hardware_events import build_program, decode_hardware_event

logger = logging.getLogger(__name__)


_PROGRAM = r"""
#include <uapi/linux/ptrace.h>

/* Concrete enum type required by BCC's generated skb tracepoint struct. */
enum skb_drop_reason { SKB_DROP_REASON_NOT_SPECIFIED = 0 };

struct event_t {
    u32 event_type;
    u32 pid;
    u32 tgid;
    u64 timestamp_ns;
    u64 value;
    char comm[16];
};

/*
 * block request correlation key.
 * The tracepoints expose dev, sector and nr_sector,
 * not an rq pointer.
 */
struct io_key_t {
    u32 dev;
    u64 sector;
    u32 nr_sector;
};

#define HIGH_VOLUME_SAMPLE_RATE __HIGH_VOLUME_SAMPLE_RATE__
#define AGENT_TGID __AGENT_TGID__
#define BLOCK_LATENCY_MIN_NS __BLOCK_LATENCY_MIN_NS__

BPF_PERF_OUTPUT(events);

BPF_HASH(io_start, struct io_key_t, u64, 16384);


static int emit_event(
    void *ctx,
    u32 type,
    u32 pid,
    u32 tgid,
    u64 value
) {
    struct event_t event = {};

    /* Never trace the agent itself: that is a feedback loop. */
    if ((bpf_get_current_pid_tgid() >> 32) == AGENT_TGID) {
        return 0;
    }

    /* Avoid saturating perf/Kafka with high-frequency telemetry. */
    if (HIGH_VOLUME_SAMPLE_RATE > 1 &&
        (type == 7 || type == 8 || type == 10 || type == 11 || type == 12 ||
         type == 13 || type == 20 || type == 21 || type == 22) &&
        bpf_get_prandom_u32() % HIGH_VOLUME_SAMPLE_RATE != 0) {
        return 0;
    }

    event.event_type = type;
    event.pid = pid;
    event.tgid = tgid;
    event.timestamp_ns = bpf_ktime_get_ns();
    event.value = value;

    bpf_get_current_comm(
        &event.comm,
        sizeof(event.comm)
    );

    events.perf_submit(
        ctx,
        &event,
        sizeof(event)
    );

    return 0;
}

/* Process lifecycle */

TRACEPOINT_PROBE(sched, sched_process_fork) {

    u64 id = bpf_get_current_pid_tgid();

    return emit_event(
        args,
        1,
        args->child_pid,
        (u32)(id >> 32),
        0
    );
}


/* 2. PROCESS_EXIT */

TRACEPOINT_PROBE(sched, sched_process_exit) {

    u64 id = bpf_get_current_pid_tgid();

    return emit_event(
        args,
        2,
        args->pid,
        (u32)(id >> 32),
        0
    );
}

/* Actual image replacement (execve/execveat), distinct from fork. */
TRACEPOINT_PROBE(sched, sched_process_exec) {
    u64 id = bpf_get_current_pid_tgid();
    return emit_event(args, 6, args->pid, (u32)(id >> 32), 0);
}

TRACEPOINT_PROBE(sched, sched_switch) {
    u64 id = bpf_get_current_pid_tgid();
    return emit_event(args, 7, args->next_pid, (u32)(id >> 32),
                      args->prev_state);
}

TRACEPOINT_PROBE(exceptions, page_fault_user) {
    u64 id = bpf_get_current_pid_tgid();
    return emit_event(args, 8, (u32)id, (u32)(id >> 32), args->address);
}

TRACEPOINT_PROBE(signal, signal_generate) {
    u64 id = bpf_get_current_pid_tgid();
    return emit_event(args, 9, args->pid, (u32)(id >> 32), args->sig);
}

TRACEPOINT_PROBE(sched, sched_wakeup) {
    u64 id = bpf_get_current_pid_tgid();
    return emit_event(args, 10, args->pid, (u32)(id >> 32), args->target_cpu);
}

TRACEPOINT_PROBE(sched, sched_migrate_task) {
    u64 id = bpf_get_current_pid_tgid();
    /* Pack the source and destination CPU IDs into one value. */
    u64 cpus = ((u64)args->orig_cpu << 32) | args->dest_cpu;
    return emit_event(args, 11, args->pid, (u32)(id >> 32), cpus);
}

TRACEPOINT_PROBE(kmem, mm_page_alloc) {
    u64 id = bpf_get_current_pid_tgid();
    return emit_event(args, 12, (u32)id, (u32)(id >> 32), args->order);
}

TRACEPOINT_PROBE(kmem, mm_page_free) {
    u64 id = bpf_get_current_pid_tgid();
    return emit_event(args, 13, (u32)id, (u32)(id >> 32), args->order);
}

TRACEPOINT_PROBE(vmscan, mm_vmscan_direct_reclaim_begin) {
    u64 id = bpf_get_current_pid_tgid();
    return emit_event(args, 14, (u32)id, (u32)(id >> 32), args->order);
}


/* 3. OOM_KILL
 * Your kernel exposes oom:mark_victim,
 * not oom:oom_kill.
 */

TRACEPOINT_PROBE(oom, mark_victim) {

    u64 id = bpf_get_current_pid_tgid();

    return emit_event(
        args,
        3,
        args->pid,
        args->pid,
        args->total_vm
    );
}


/* 5. BLOCK_IO START */

TRACEPOINT_PROBE(block, block_rq_issue) {

    struct io_key_t key = {};

    key.dev = args->dev;
    key.sector = args->sector;
    key.nr_sector = args->nr_sector;

    u64 now = bpf_ktime_get_ns();

    io_start.update(&key, &now);
    u64 id = bpf_get_current_pid_tgid();
    emit_event(args, 22, (u32)id, (u32)(id >> 32), args->nr_sector);

    return 0;
}


/* 5. BLOCK_IO COMPLETE */

TRACEPOINT_PROBE(block, block_rq_complete) {

    struct io_key_t key = {};

    key.dev = args->dev;
    key.sector = args->sector;
    key.nr_sector = args->nr_sector;

    u64 *start = io_start.lookup(&key);

    if (!start) {
        return 0;
    }

    u64 latency_ns = bpf_ktime_get_ns() - *start;

    u64 id = bpf_get_current_pid_tgid();

    /* One event per slow request (previously two for every request). */
    if (latency_ns >= BLOCK_LATENCY_MIN_NS) {
        emit_event(args, 5, (u32)id, (u32)(id >> 32), latency_ns);
    }

    io_start.delete(&key);

    return 0;
}

TRACEPOINT_PROBE(block, block_rq_requeue) {
    u64 id = bpf_get_current_pid_tgid();
    u64 sectors = args->nr_sector;
    return emit_event(args, 15, (u32)id, (u32)(id >> 32), sectors);
}

TRACEPOINT_PROBE(tcp, tcp_retransmit_skb) {
    u64 id = bpf_get_current_pid_tgid();
    return emit_event(args, 17, (u32)id, (u32)(id >> 32), args->dport);
}

TRACEPOINT_PROBE(sock, inet_sock_set_state) {
    u64 id = bpf_get_current_pid_tgid();
    u64 states = ((u64)args->oldstate << 32) | args->newstate;
    /* TCP_SYN_SENT is state 2; record connect attempts from this tracepoint. */
    if (args->newstate == 2) {
        emit_event(args, 4, (u32)id, (u32)(id >> 32), args->dport);
    }
    return emit_event(args, 18, (u32)id, (u32)(id >> 32), states);
}

TRACEPOINT_PROBE(skb, kfree_skb) {
    u64 id = bpf_get_current_pid_tgid();
    return emit_event(args, 19, (u32)id, (u32)(id >> 32), (u64)args->reason);
}

TRACEPOINT_PROBE(workqueue, workqueue_execute_start) {
    u64 id = bpf_get_current_pid_tgid();
    return emit_event(args, 20, (u32)id, (u32)(id >> 32),
                      (u64)args->function);
}

TRACEPOINT_PROBE(workqueue, workqueue_execute_end) {
    u64 id = bpf_get_current_pid_tgid();
    return emit_event(args, 21, (u32)id, (u32)(id >> 32),
                      (u64)args->function);
}
"""


EVENT_NAMES = {
    1: "PROCESS_START",
    2: "PROCESS_EXIT",
    3: "OOM_KILL",
    4: "TCP_CONNECT",
    5: "BLOCK_IO",
    6: "PROCESS_EXEC",
    7: "SCHED_SWITCH",
    8: "PAGE_FAULT",
    9: "SIGNAL_SEND",
    10: "SCHED_WAKEUP",
    11: "SCHED_MIGRATE_TASK",
    12: "MM_PAGE_ALLOC",
    13: "MM_PAGE_FREE",
    14: "MM_DIRECT_RECLAIM_BEGIN",
    15: "BLOCK_RQ_REQUEUE",
    17: "TCP_RETRANSMIT_SKB",
    18: "INET_SOCK_SET_STATE",
    19: "KFREE_SKB",
    20: "WORKQUEUE_EXECUTE_START",
    21: "WORKQUEUE_EXECUTE_END",
    22: "BLOCK_RQ_ISSUE",
    23: "BLOCK_RQ_COMPLETE",
}


class EBPFManager:

    def __init__(self, system_id, on_event, stop_event=None):

        self.system_id = system_id
        self.on_event = on_event
        self.stop_event = stop_event or threading.Event()

        self.bpf = None
        self.hardware_bpf = None
        self.high_volume_sample_rate = max(1, int(os.getenv("EBPF_HIGH_VOLUME_SAMPLE_RATE", "1000")))
        self.lost_samples = 0
        self._last_lost_warning = 0

    def _process_info(self, pid):

        name = None
        service = None

        try:
            name = Path(
                f"/proc/{pid}/comm"
            ).read_text().strip() or None

        except OSError:
            pass

        try:
            content = Path(
                f"/proc/{pid}/cgroup"
            ).read_text()

            for line in content.splitlines():

                path = line.rsplit(":", 1)[-1]

                for part in path.split("/"):

                    if part.endswith((".service", ".scope")):
                        service = part
                        break

                if service:
                    break

        except OSError:
            pass

        return name, service

    def _lost(self, count):

        self.lost_samples += count

        # Avoid flooding the application log.
        if self.lost_samples - self._last_lost_warning >= 100:

            logger.warning(
                "eBPF lost samples: Total=%s",
                self.lost_samples
            )

            self._last_lost_warning = self.lost_samples

    def _handle_event(self, cpu, data, size):

        try:

            raw = self.bpf["events"].event(data)

            event_id = int(raw.event_type)
            event_type = EVENT_NAMES.get(event_id)

            if event_type is None:
                return

            pid = int(raw.pid)
            tgid = int(raw.tgid)
            value = int(raw.value)

            process_name, service_name = self._process_info(pid)

            if not process_name:

                process_name = (
                    bytes(raw.comm)
                    .split(b"\0", 1)[0]
                    .decode(errors="replace")
                    or None
                )

            details = {}

            if event_type == "OOM_KILL":

                details = {
                    "total_vm_kb": value,
                    "detection_method": "oom:mark_victim"
                }

            elif event_type == "TCP_CONNECT":

                details = {
                    "protocol": "TCP",
                    "ip_version": value,
                    "hook": "tcp_v4_connect/tcp_v6_connect kprobe",
                }

            elif event_type == "BLOCK_IO":

                details = {
                    "latency_ms": value / 1_000_000,
                    "measurement": "block_request_latency"
                }

            elif event_type == "PROCESS_EXEC":
                details = {"source": "sched:sched_process_exec"}

            elif event_type == "SCHED_SWITCH":
                details = {"next_pid": pid, "prev_state": value,
                           "source": "sched:sched_switch"}

            elif event_type == "PAGE_FAULT":
                details = {"fault_address": value, "scope": "user",
                           "source": "exceptions:page_fault_user"}

            elif event_type == "SIGNAL_SEND":
                details = {"signal": value,
                           "source": "signal:signal_generate"}

            elif event_type == "SCHED_MIGRATE_TASK":
                details = {"orig_cpu": value >> 32, "dest_cpu": value & 0xFFFFFFFF}

            elif event_type in {"MM_PAGE_ALLOC", "MM_PAGE_FREE"}:
                details = {"order": value, "pages": 1 << min(value, 63)}

            elif event_type == "INET_SOCK_SET_STATE":
                details = {"old_state": value >> 32, "new_state": value & 0xFFFFFFFF}

            elif event_type == "TCP_RETRANSMIT_SKB":
                details = {"destination_port": value, "protocol": "TCP"}

            elif event_type == "KFREE_SKB":
                details = {"reason_code": value, "hook": "skb:kfree_skb"}

            elif event_type == "BLOCK_RQ_ISSUE":
                details = {"sectors": value, "source": "block:block_rq_issue"}

            elif event_type == "BLOCK_RQ_COMPLETE":
                details = {"latency_ms": value / 1_000_000,
                           "source": "block:block_rq_complete"}

            else:
                details = {"value": value, "tracepoint": event_type.lower()}

            payload = {
                "event_type": event_type,
                "pid": pid or None,
                "tgid": tgid or None,
                "process_name": process_name,
                "service_name": service_name,
                "timestamp_ns": int(raw.timestamp_ns),
                "event_details": details
            }

            self.on_event(
                event_from_bcc(
                    payload,
                    self.system_id
                )
            )

        except Exception:

            logger.exception(
                "Failed to process eBPF event"
            )

    def _handle_hardware_event(self, cpu, data, size):

        try:

            payload = decode_hardware_event(
                self.hardware_bpf["hardware_events"].event(data)
            )

            if payload is not None:
                self.on_event(event_from_bcc(payload, self.system_id))

        except Exception:

            logger.exception(
                "Failed to process hardware eBPF event"
            )

    def _start_hardware(self):
        """Load the hardware probes. Failure leaves the other events running."""

        try:

            program, missing = build_program(BPF.tracepoint_exists)

            if missing:
                logger.warning(
                    "Hardware tracepoints not available on this kernel: %s",
                    ", ".join(missing)
                )

            if program is None:
                return

            self.hardware_bpf = BPF(text=program)
            self.hardware_bpf["hardware_events"].open_perf_buffer(
                self._handle_hardware_event,
                page_cnt=8,
                lost_cb=self._lost
            )

            logger.info("Hardware eBPF probes started")

        except Exception:

            logger.exception(
                "Hardware eBPF probes failed; other eBPF events remain active"
            )
            self._cleanup("hardware_bpf")

    def run(self):

        try:

            program = _PROGRAM.replace(
                "__HIGH_VOLUME_SAMPLE_RATE__",
                str(self.high_volume_sample_rate),
            ).replace(
                "__AGENT_TGID__", str(os.getpid())
            ).replace(
                "__BLOCK_LATENCY_MIN_NS__",
                str(int(float(os.getenv("EBPF_BLOCK_LATENCY_MIN_MS", "10")) * 1_000_000)),
            )
            self.bpf = BPF(text=program)

            self.bpf["events"].open_perf_buffer(
                self._handle_event,
                page_cnt=128,
                lost_cb=self._lost
            )

            logger.info(
                "eBPF collector started with lifecycle, scheduler, memory, "
                "block I/O, TCP/socket, packet-drop, and workqueue tracepoints; "
                "high-volume sample rate=%s",
                self.high_volume_sample_rate,
            )

            self._start_hardware()

            while not self.stop_event.is_set():

                self.bpf.perf_buffer_poll(
                    timeout=100
                )

                if self.hardware_bpf is not None:
                    self.hardware_bpf.perf_buffer_poll(timeout=0)

        except Exception:

            logger.exception(
                "eBPF collector failed; "
                "normal monitoring remains active"
            )

        finally:

            self.close()

    def _cleanup(self, name):

        program = getattr(self, name)

        if program is not None:

            try:
                program.cleanup()

            except Exception:

                logger.exception(
                    "eBPF cleanup failed"
                )

            finally:
                setattr(self, name, None)

    def close(self):

        self._cleanup("hardware_bpf")
        self._cleanup("bpf")

        logger.info(
            "eBPF stopped. Lost samples=%s",
            self.lost_samples
        )
