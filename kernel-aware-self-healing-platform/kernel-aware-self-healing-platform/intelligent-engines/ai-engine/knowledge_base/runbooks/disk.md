# Disk Runbook

Disk incidents are alert-only in this platform. The healing engine does not run disk actions.

## Disk: filesystem is almost full
Symptoms: disk_usage_percent is high for one mountpoint, or logs contain "No space left on device".
Check: the mountpoint and device labels, how fast usage is growing, and total_log_size_mb and large_log_files for log growth.
Common causes: log files, backups, container images, or deleted files still held open by a process.
Safe action: send-notification with the mountpoint. Never propose deleting files automatically. Risk: low.

## Disk: no space left but usage looks normal (inodes)
Symptoms: logs contain "No space left on device" while disk_usage_percent is not high.
Meaning: the filesystem may have run out of inodes because of very many small files. The platform has no inode metric, so this needs a manual check with df -i.
Safe action: send-notification asking for an inode check. Risk: low.

## Disk: I/O saturation and high latency
Symptoms: disk_busy_percentage stays high and disk_read_latency_ms or disk_write_latency_ms increases. cpu_times_iowait may rise too.
Check: process_disk_total_rate_bytes_per_second for the process doing the most I/O, and disk_total_iops for the load level.
Supports this cause: one process has a much higher disk rate at the same time as the latency rise.
Against this cause: latency is high while throughput and IOPS are low. That suggests a failing device instead.
Safe action: send-notification naming the device and the process, if one is identified. Risk: low.

## Disk: device or filesystem errors
Symptoms: logs contain "I/O error", "EXT4-fs error" or "Remounting filesystem read-only", or filesystem_errors_total increases.
Check: hardware_disk_health, hardware_disk_temperature_celsius and the device name in the kernel log.
Meaning: the storage device, cable or filesystem may be failing. Data loss is possible.
Safe action: send-notification urgently, recommending a backup and a disk check. Do not restart services. Risk: high.
