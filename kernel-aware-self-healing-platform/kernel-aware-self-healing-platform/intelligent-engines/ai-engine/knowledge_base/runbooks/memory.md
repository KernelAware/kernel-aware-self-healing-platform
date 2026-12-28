# Memory Runbook

## Memory: possible memory leak in one process
Symptoms: system_memory_usage_percent rises steadily and does not fall when load falls.
Check: process_memory_rss_bytes and process_memory_percent for one process that keeps growing, together with process_uptime_seconds.
Supports this cause: the same process grows over the whole window and its growth explains the system increase.
Against this cause: a single high reading, or a process that is large but stable. A short window cannot prove a leak.
Safe action: send-notification naming the process. Use restart-service only when the process belongs to an identified service. Risk: medium.

## Memory: out of memory and OOM killer
Symptoms: logs contain "Out of memory", "oom-kill" or "Killed process", or oom_events_total increases.
Check: the log line names the killed process and PID. Compare its time with the anomaly time and check system_memory_available_bytes before the event.
Meaning: the kernel ran out of memory and killed a process. The killed process is the victim and is not always the one that caused the shortage.
Safe action: send-notification. Use start-service only if the logs show an identified service stopped because of the kill. Risk: medium.

## Memory: swap pressure
Symptoms: system_swap_usage_percent is high and still rising while system_memory_available_bytes is low. The system may be slow and cpu_times_iowait raised.
Against this cause: swap that is used but stable, with plenty of available memory, is usually harmless.
Safe action: send-notification. Find the largest memory consumer before proposing any restart. Risk: low.

## Memory: high usage caused by file cache
Symptoms: system_memory_free_bytes is low but system_memory_available_bytes is still healthy.
Meaning: Linux uses free memory as file cache and releases it when programs need it. This is normal and is not a fault.
Safe action: no remediation. Judge memory by available bytes, not by free bytes. Risk: low.

## Memory: high usage with no identified process
Symptoms: system_memory_usage_percent is above normal but no process metrics or relevant logs were supplied.
Meaning: the metric proves that memory is high. It does not show why.
Conclusion: use needs_more_data with a null root cause. List process_memory_rss_bytes, swap metrics and kernel logs as the missing evidence. Do not recommend a restart.
