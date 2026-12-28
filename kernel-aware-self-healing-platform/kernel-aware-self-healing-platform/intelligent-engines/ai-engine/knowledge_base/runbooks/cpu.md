# CPU Runbook

## CPU: one process is using most of the CPU
Symptoms: cpu_usage_percent is high and cpu_times_user is the largest share of CPU time.
Check: compare process_cpu_percent across processes at the anomaly time. A value of 100 means one full core, so multi-threaded processes can exceed 100.
Supports this cause: one named process stays high for the whole window and its rise matches the rise of cpu_usage_percent.
Against this cause: usage is spread over many processes, or the spike was shorter than a few samples.
Safe action: send-notification naming the process. Use restart-service only when the process belongs to an identified service. Risk: medium.

## CPU: high load average with low CPU usage (I/O wait)
Symptoms: cpu_load_1min is above cpu_logical_cores while cpu_usage_percent is moderate and cpu_times_iowait is raised.
Check: disk_busy_percentage, disk_read_latency_ms, disk_write_latency_ms and process_disk_total_rate_bytes_per_second.
Meaning: tasks are waiting for storage. The CPU is not the bottleneck, so investigate the disk.
Safe action: send-notification. Restarting a service does not fix slow storage. Risk: low.

## CPU: high system time or interrupts
Symptoms: cpu_times_system is high compared with cpu_times_user, or cpu_ctx_switches, cpu_interrupts or cpu_soft_interrupts grow faster than usual.
Check: process_threads for a process with a growing thread count, network packet counters for a traffic burst, and kernel logs for driver errors.
Meaning: the kernel is doing the work. Common causes are too many threads, heavy network traffic or a faulty driver.
Safe action: send-notification. The counters alone do not identify a process. Risk: low.

## CPU: steal time on a virtual machine
Symptoms: cpu_times_steal is raised and applications are slow without a matching busy process.
Meaning: the hypervisor is giving CPU time to other virtual machines. The cause is outside this system.
Safe action: send-notification to the infrastructure owner. Killing local processes does not help. Risk: low.

## CPU: thermal throttling
Symptoms: cpu_freq_current_mhz stays well below cpu_freq_max_mhz while cpu_usage_percent is high.
Check: hardware_cpu_max_temperature_celsius, hardware_fan_speed_rpm and kernel logs that mention throttling or temperature.
Against this cause: low frequency while the CPU is idle is normal power saving.
Safe action: send-notification to inspect cooling. Risk: low.
