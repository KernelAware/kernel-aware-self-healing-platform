
import logging
import threading
from pathlib import Path

from bcc import BPF

from .event_reader import event_from_bcc

logger = logging.getLogger(__name__)


_PROGRAM = r"""
#include <uapi/linux/ptrace.h>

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


/* 1. PROCESS_START */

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


/* 4. TCP_CONNECT IPv4 */

int trace_tcp_v4_connect(struct pt_regs *ctx) {

    u64 id = bpf_get_current_pid_tgid();

    return emit_event(
        ctx,
        4,
        (u32)id,
        (u32)(id >> 32),
        4
    );
}


/* 4. TCP_CONNECT IPv6 */

int trace_tcp_v6_connect(struct pt_regs *ctx) {

    u64 id = bpf_get_current_pid_tgid();

    return emit_event(
        ctx,
        4,
        (u32)id,
        (u32)(id >> 32),
        6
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

    emit_event(
        args,
        5,
        (u32)id,
        (u32)(id >> 32),
        latency_ns
    );

    io_start.delete(&key);

    return 0;
}
"""


EVENT_NAMES = {
    1: "PROCESS_START",
    2: "PROCESS_EXIT",
    3: "OOM_KILL",
    4: "TCP_CONNECT",
    5: "BLOCK_IO",
}


class EBPFManager:

    def __init__(self, system_id, on_event, stop_event=None):

        self.system_id = system_id
        self.on_event = on_event
        self.stop_event = stop_event or threading.Event()

        self.bpf = None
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

    def _lost(self, cpu, count):

        self.lost_samples += count

        # Avoid flooding the application log.
        if self.lost_samples - self._last_lost_warning >= 100:

            logger.warning(
                "eBPF lost samples: CPU=%s Total=%s",
                cpu,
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
                    "ip_version": value
                }

            elif event_type == "BLOCK_IO":

                details = {
                    "latency_ms": value / 1_000_000,
                    "measurement": "block_request_latency"
                }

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

    def run(self):

        try:

            self.bpf = BPF(text=_PROGRAM)

            self.bpf["events"].open_perf_buffer(
                self._handle_event,
                page_cnt=128,
                lost_cb=self._lost
            )

            # IPv4 TCP
            try:

                self.bpf.attach_kprobe(
                    event="tcp_v4_connect",
                    fn_name="trace_tcp_v4_connect"
                )

            except Exception:

                logger.exception(
                    "IPv4 TCP hook unavailable"
                )

            # IPv6 TCP
            try:

                self.bpf.attach_kprobe(
                    event="tcp_v6_connect",
                    fn_name="trace_tcp_v6_connect"
                )

            except Exception:

                logger.warning(
                    "IPv6 TCP hook unavailable"
                )

            logger.info(
                "eBPF collector started: "
                "PROCESS_START, PROCESS_EXIT, OOM_KILL, "
                "TCP_CONNECT, BLOCK_IO"
            )

            while not self.stop_event.is_set():

                self.bpf.perf_buffer_poll(
                    timeout=100
                )

        except Exception:

            logger.exception(
                "eBPF collector failed; "
                "normal monitoring remains active"
            )

        finally:

            self.close()

    def close(self):

        if self.bpf is not None:

            try:
                self.bpf.cleanup()

            except Exception:

                logger.exception(
                    "eBPF cleanup failed"
                )

            finally:
                self.bpf = None

        logger.info(
            "eBPF stopped. Lost samples=%s",
            self.lost_samples
        )
