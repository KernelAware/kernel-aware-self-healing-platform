"""
Synthetic incident scenarios used to build the fine-tuning dataset.

Text in {braces} is filled in by build_dataset.py. The LAST log variant of
each scenario is reserved for the test set, so the test measures more than
memorised wording.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Scenario:
    """An incident whose cause is supported by the evidence."""

    name: str
    category: str
    metric: str
    values: tuple[float, float]
    root_cause: str
    summary: str
    action: str
    title: str
    advice: str
    risk: str
    confidence: tuple[float, float]
    target: str = "system"
    action_target: str = "{proc}"
    logs: tuple[str, ...] = ()
    # Label of a process measurement, such as "CPU usage".
    process_usage: str | None = None
    process_metric: str | None = None
    process_range: tuple[float, float] = (0, 0)
    limitation: str | None = None
    test_only: bool = False


SUPPORTED = [
    Scenario(
        "cpu_busy_process", "cpu", "cpu_usage_percent", (86, 99),
        process_usage="CPU usage", process_metric="process_cpu_percent",
        process_range=(180, 780),
        root_cause="Process {proc} (PID {pid}) kept CPU usage high, reaching {pmax}%.",
        summary="CPU usage reached {val}% while process {proc} was the main measured consumer.",
        action="send-notification", title="Review process {proc}",
        advice="Notify the operator to review the workload of {proc} (PID {pid}).",
        risk="medium", confidence=(0.75, 0.88),
        limitation="The reason for the workload of {proc} is not shown.",
    ),
    Scenario(
        "cpu_throttling", "cpu", "cpu_freq_current_mhz", (500, 1100),
        logs=(
            "CPU{n}: Core temperature above threshold, cpu clock throttled (total events = {big})",
            "CPU{n}: Package temperature above threshold, cpu clock throttled (total events = {big})",
            "thermal_zone{n}: temperature too high, throttling cpu to reduce heat",
        ),
        root_cause="The CPU is being throttled because its temperature is too high.",
        summary="CPU frequency was {val} MHz while the kernel reported thermal throttling.",
        action="send-notification", title="Inspect system cooling",
        advice="Notify the operator to check the fans, airflow and heatsink.",
        risk="low", confidence=(0.85, 0.95), action_target="system",
    ),
    Scenario(
        "cpu_soft_lockup", "cpu", "cpu_usage_percent", (90, 100),
        logs=("watchdog: BUG: soft lockup - CPU#{n} stuck for {small}s! [{proc}:{pid}]",),
        root_cause="The kernel reported a soft lockup on CPU {n} while running {proc} (PID {pid}).",
        summary="CPU usage reached {val}% and the kernel reported a stuck CPU.",
        action="send-notification", title="Investigate the CPU soft lockup",
        advice="Notify the operator to check the kernel, drivers and process {proc}.",
        risk="medium", confidence=(0.75, 0.88), test_only=True,
        limitation="The logs do not show why the CPU became stuck.",
    ),
    Scenario(
        "memory_oom", "memory", "system_memory_usage_percent", (93, 99),
        logs=(
            "Out of memory: Killed process {pid} ({proc}) total-vm:{big}kB, anon-rss:{big2}kB",
            "Memory cgroup out of memory: Killed process {pid} ({proc}) total-vm:{big}kB",
            "kernel: OOM killer selected {proc} pid {pid} because system memory is exhausted",
        ),
        root_cause="The system ran out of memory and the kernel OOM killer killed {proc} (PID {pid}).",
        summary="Memory usage reached {val}% and the kernel killed process {proc}.",
        action="send-notification", title="Review the out-of-memory event",
        advice="Notify the operator that {proc} was killed and memory consumers need review.",
        risk="medium", confidence=(0.85, 0.95),
        limitation="The killed process may not be the one that caused the shortage.",
    ),
    Scenario(
        "memory_growth", "memory", "system_memory_usage_percent", (84, 95),
        process_usage="memory usage", process_metric="process_memory_percent",
        process_range=(38, 68),
        root_cause="Memory usage of process {proc} (PID {pid}) grew from {pmin}% to {pmax}%.",
        summary="Memory usage reached {val}% while process {proc} kept growing.",
        action="send-notification", title="Review memory growth of {proc}",
        advice="Notify the operator to check {proc} (PID {pid}) for a memory leak.",
        risk="medium", confidence=(0.7, 0.82),
        limitation="A short window cannot prove a memory leak.",
    ),
    Scenario(
        "disk_full", "disk", "disk_usage_percent", (96, 100), target="{mount}",
        logs=(
            "{proc}: write failed on {mount}: No space left on device",
            "{proc}[{pid}]: cannot write to {mount}: No space left on device",
            "{proc}: failed to extend file under {mount}, disk has no space left on device",
        ),
        root_cause="The filesystem {mount} has no space left, so writes are failing.",
        summary="Disk usage of {mount} reached {val}% and {proc} could not write.",
        action="send-notification", title="Free space on {mount}",
        advice="Notify the operator to review large files and logs on {mount}.",
        risk="low", confidence=(0.88, 0.96), action_target="{mount}",
        limitation="The files using the space are not identified.",
    ),
    Scenario(
        "disk_errors", "disk", "disk_busy_percentage", (85, 100), target="{dev}",
        logs=(
            "blk_update_request: I/O error, dev {dev}, sector {big}",
            "Buffer I/O error on dev {dev}, logical block {big}, async page read",
            "EXT4-fs error (device {dev}): unable to read inode block, I/O error",
        ),
        root_cause="The storage device {dev} is returning I/O errors.",
        summary="Disk busy time reached {val}% and the kernel reported I/O errors on {dev}.",
        action="send-notification", title="Check disk {dev}",
        advice="Notify the operator to back up data and check the health of {dev}.",
        risk="high", confidence=(0.85, 0.94), action_target="{dev}",
        limitation="Whether the disk, cable or controller is faulty is not shown.",
    ),
    Scenario(
        "disk_busy_process", "disk", "disk_read_latency_ms", (80, 400), target="{dev}",
        process_usage="disk read rate in MB/s",
        process_metric="process_disk_total_rate_bytes_per_second",
        process_range=(120, 480),
        root_cause="Process {proc} (PID {pid}) was reading heavily from disk, up to {pmax} MB/s.",
        summary="Read latency of {dev} reached {val} ms during heavy reads by {proc}.",
        action="send-notification", title="Review disk activity of {proc}",
        advice="Notify the operator to review or reschedule the work of {proc}.",
        risk="low", confidence=(0.7, 0.82),
        limitation="The purpose of the reads is not shown.",
    ),
    Scenario(
        "network_link_down", "network", "network_interface_up", (0, 0), target="{iface}",
        logs=(
            "e1000e: {iface} NIC Link is Down",
            "{iface}: Link is Down",
            "NetworkManager: device ({iface}): state change: activated -> unavailable (reason 'carrier-changed')",
        ),
        root_cause="The network interface {iface} lost its link.",
        summary="Interface {iface} is down and the logs confirm the loss of link.",
        action="send-notification", title="Check the link of {iface}",
        advice="Notify the operator to check the cable, switch port and driver of {iface}.",
        risk="medium", confidence=(0.88, 0.95), action_target="{iface}",
        limitation="The reason for the link loss is not shown.",
    ),
    Scenario(
        "network_refused", "network", "network_active_connections", (300, 900),
        logs=(
            "connect() failed (111: Connection refused) while connecting to {host}:{port}",
            "{proc}: connection to {host}:{port} failed: Connection refused",
            "{proc}[{pid}]: network connection attempt to {host} port {port} was refused",
        ),
        root_cause="{host} refused connections on port {port}.",
        summary="Active connections reached {val} while connections to {host}:{port} were refused.",
        action="send-notification", title="Check the service on {host}:{port}",
        advice="Notify the operator to check whether {host} is accepting port {port}.",
        risk="low", confidence=(0.75, 0.86), action_target="{host}",
        limitation="The state of the remote service is not shown.",
    ),
    Scenario(
        "network_dns", "network", "network_ping_rtt_average_ms", (200, 900),
        logs=("DNS lookup for {host} failed: Temporary failure in name resolution",),
        root_cause="DNS name resolution is failing for {host}.",
        summary="Latency reached {val} ms and the name {host} could not be resolved.",
        action="send-notification", title="Check DNS resolution",
        advice="Notify the operator to check the DNS server and resolver settings.",
        risk="low", confidence=(0.78, 0.88), action_target="{host}", test_only=True,
        limitation="The state of the DNS server is not shown.",
    ),
    Scenario(
        "service_failed", "service", "failed_services_total", (1, 4), target="{svc}.service",
        logs=(
            "{svc}.service: Main process exited, code=exited, status={small}/FAILURE",
            "Failed to start {svc}.service: process exited with status {small}",
            "{svc}.service entered failed state after exit status {small}",
        ),
        root_cause="{svc}.service stopped because its process exited with status {small}.",
        summary="{svc}.service failed with exit status {small}.",
        action="restart-service", title="Restart {svc}.service",
        advice="Restart {svc}.service, then check its logs for the first error.",
        risk="medium", confidence=(0.78, 0.88), action_target="{svc}.service",
        limitation="The logs do not explain the exit status.",
    ),
    Scenario(
        "service_crash_loop", "service", "service_restart_events_total", (5, 15), target="{svc}.service",
        logs=(
            "{svc}.service: Start request repeated too quickly.",
            "{svc}.service: Scheduled restart job, restart counter is at {small}.",
            "{svc}.service keeps failing after every automatic restart, giving up",
        ),
        root_cause="{svc}.service is in a crash loop: it fails again after each start.",
        summary="{svc}.service restarted repeatedly, with {val} restart events.",
        action="send-notification", title="Investigate the crash loop of {svc}.service",
        advice="Notify the operator to fix the startup error. Another restart will not help.",
        risk="medium", confidence=(0.8, 0.9), action_target="{svc}.service",
        limitation="The first startup error is not included in the logs.",
    ),
    Scenario(
        "service_port", "service", "failed_services_total", (1, 4), target="{svc}.service",
        logs=(
            "{svc}.service: bind() to 0.0.0.0:{port} failed (98: Address already in use)",
            "{svc}.service: listen tcp :{port}: bind: address already in use",
            "{svc}.service could not start because port {port} is already in use",
        ),
        root_cause="{svc}.service cannot start because port {port} is already in use.",
        summary="{svc}.service failed to start due to a conflict on port {port}.",
        action="send-notification", title="Resolve the conflict on port {port}",
        advice="Notify the operator to find the process that is using port {port}.",
        risk="medium", confidence=(0.88, 0.95), action_target="{svc}.service",
        limitation="The process using the port is not identified.",
    ),
    Scenario(
        "service_dependency", "service", "service_failures_total", (1, 6), target="{svc}.service",
        logs=(
            "Dependency failed for {svc}.service: {dep}.service is not running",
            "{svc}.service: Job failed with result 'dependency', {dep}.service is inactive",
            "{svc}.service stopped because required unit {dep}.service is down",
        ),
        root_cause="{svc}.service failed because its dependency {dep}.service is not running.",
        summary="{svc}.service is affected by the stopped dependency {dep}.service.",
        action="start-service", title="Start {dep}.service",
        advice="Start the dependency {dep}.service, then check {svc}.service.",
        risk="medium", confidence=(0.85, 0.93), action_target="{dep}.service",
        limitation="The reason why {dep}.service stopped is not shown.",
    ),
    Scenario(
        "process_open_files", "process", "process_open_files", (900, 1024), target="{proc}",
        logs=(
            "{proc}[{pid}]: accept() failed: Too many open files",
            "{proc}[{pid}]: cannot open log file: Too many open files",
            "{proc} (pid {pid}) reached its limit: too many open files",
        ),
        root_cause="Process {proc} (PID {pid}) reached its open file limit.",
        summary="Process {proc} had {val} open files and could not open more.",
        action="send-notification", title="Review open files of {proc}",
        advice="Notify the operator to check {proc} for a file leak or a low limit.",
        risk="medium", confidence=(0.85, 0.93),
        limitation="Whether this is a leak or a low limit is not shown.",
    ),
    Scenario(
        "process_segfault", "process", "process_uptime_seconds", (1, 9), target="{proc}",
        logs=("{proc}[{pid}]: segfault at 0 ip 00007f3a error 4 in {proc}",),
        root_cause="Process {proc} (PID {pid}) crashed with a segmentation fault.",
        summary="The kernel reported a segmentation fault in {proc}.",
        action="send-notification", title="Investigate the crash of {proc}",
        advice="Notify the operator to collect a core dump and check for updates of {proc}.",
        risk="medium", confidence=(0.82, 0.92), test_only=True,
        limitation="The fault inside the program is not shown.",
    ),
]

# Metrics for incidents whose cause is NOT supported: (metric, values, target).
METRICS = {
    "cpu": [("cpu_usage_percent", (80, 99), "system"),
            ("cpu_load_1min", (18, 60), "system"),
            ("cpu_times_system", (35, 70), "system")],
    "memory": [("system_memory_usage_percent", (75, 98), "system"),
               ("system_swap_usage_percent", (50, 95), "system")],
    "disk": [("disk_usage_percent", (85, 97), "{mount}"),
             ("disk_write_latency_ms", (60, 300), "{dev}"),
             ("disk_busy_percentage", (85, 100), "{dev}")],
    "network": [("network_packet_loss_percent", (10, 80), "{host}"),
                ("network_ping_rtt_average_ms", (150, 900), "{host}")],
    "process": [("process_cpu_percent", (150, 700), "{proc}"),
                ("process_threads", (400, 3000), "{proc}")],
    "service": [("service_memory_usage_percent", (40, 85), "{svc}.service"),
                ("service_cpu_usage_percent", (60, 98), "{svc}.service")],
}

# Relevant-looking logs that do not explain anything.
HARMLESS_LOGS = {
    "cpu": ("microcode: cpu {n} updated early to revision {big}",
            "cpufreq: cpu {n} governor set to powersave",
            "smpboot: cpu {n} is now online"),
    "memory": ("systemd-journald: runtime journal memory limit is {small}M",
               "kernel: memory hotplug support initialised",
               "{proc}: memory report written successfully"),
    "disk": ("smartd: disk {dev} self-test completed without error",
             "systemd: mounted filesystem {mount} with ordered data mode",
             "{proc}: scheduled disk report finished for {mount}"),
    "network": ("NetworkManager: connection '{iface}' activated successfully",
                "{iface}: network address renewed, lease {big} seconds",
                "sshd: connection from {host} closed normally"),
    "process": ("{proc}[{pid}]: worker started",
                "{proc}[{pid}]: configuration reloaded",
                "{proc}[{pid}]: status report completed"),
    "service": ("{svc}.service: configuration reloaded",
                "Started {svc}.service",
                "{svc}.service: health check passed"),
}

# Process measurements that are too low to explain the incident.
IDLE_PROCESS = {
    "cpu": ("CPU usage", "process_cpu_percent"),
    "memory": ("memory usage", "process_memory_percent"),
}

MISSING_EVIDENCE = {
    "cpu": "Per-process CPU usage and kernel logs are needed to find the cause.",
    "memory": "Per-process memory usage and kernel logs are needed to find the cause.",
    "disk": "Per-process disk activity and kernel logs are needed to find the cause.",
    "network": "Interface errors, gateway checks and network logs are needed to find the cause.",
    "process": "Application logs and the process history are needed to find the cause.",
    "service": "Service logs around the anomaly are needed to find the cause.",
}

# Test names never appear in the training or validation set.
NAMES = {
    "train": {
        "proc": ["java", "python3", "mysqld", "node", "chrome", "rsync", "ffmpeg", "gunicorn", "dockerd"],
        "svc": ["nginx", "mysql", "redis", "docker", "grafana", "postgresql", "apache2"],
        "dep": ["network-online", "containerd", "rabbitmq", "mongod"],
        "mount": ["/", "/var", "/home", "/data"],
        "dev": ["sda", "sdb", "nvme0n1"],
        "iface": ["eth0", "eno1", "wlan0"],
        "host": ["10.0.0.12", "192.168.1.20", "db.internal", "api.internal"],
    },
    "test": {
        "proc": ["php-fpm", "elasticsearch", "celery", "tar"],
        "svc": ["prometheus", "kafka", "haproxy"],
        "dep": ["zookeeper", "etcd"],
        "mount": ["/opt", "/srv"],
        "dev": ["sdc", "nvme1n1"],
        "iface": ["ens33", "enp3s0"],
        "host": ["172.16.4.8", "cache.internal"],
    },
}
