# Process Runbook

Any remediation on a process needs a confirmed process name and PID from the evidence. A PID can be reused after a process exits.

## Process: runaway CPU usage
Symptoms: process_cpu_percent for one process stays high for the whole window. A value of 100 means one full core.
Check: process_uptime_seconds and logs. A recently started job may be doing normal work.
Supports this cause: usage is sustained, unusual for this process, and logs show repeated errors or retries.
Safe action: send-notification first. Propose kill-process only when the process is identified, not critical and clearly misbehaving. Risk: high.

## Process: growing memory usage
Symptoms: process_memory_rss_bytes for one process keeps increasing.
Meaning: this may be a memory leak, a growing cache or a larger workload. process_memory_vms_bytes alone is not evidence, because virtual memory is often large.
Safe action: send-notification. If the process belongs to a service, prefer restart-service over kill-process. Risk: medium.

## Process: too many open files
Symptoms: process_open_files keeps growing, or logs contain "Too many open files".
Meaning: the process may not be closing its files, or its limit is too low.
Check: a value of 0 can mean that the monitoring agent had no permission to read the process. This metric does not count sockets.
Safe action: send-notification, or restart-service for an identified service as a temporary fix. Risk: medium.

## Process: thread count keeps growing
Symptoms: process_threads increases without returning to its usual level. cpu_ctx_switches may increase too.
Meaning: possible thread leak, or requests blocked on a slow dependency such as a database or disk.
Safe action: send-notification. Use restart-service only for an identified service. Risk: medium.

## Process: zombie processes
Symptoms: process_zombie is above zero and increasing.
Meaning: a zombie has already exited, but its parent has not collected its exit status. It uses no CPU or memory. The fault is in the parent process.
Safe action: send-notification. Killing a zombie has no effect. A few zombies that do not increase are harmless. Risk: low.
