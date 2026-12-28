# Service Runbook

Any remediation on a service needs the exact service name from the evidence.

## Service: stopped or failed service
Symptoms: service_info shows a failed or inactive status, failed_services_total increases, or logs contain "Failed to start", "Main process exited" or "entered failed state".
Check: the exit code or signal in the log and the last error before the stop. Confirm that the service was not stopped by an administrator.
Supports this cause: a log line names the service and its time matches the anomaly.
Safe action: start-service or restart-service for the named service. Risk: medium.

## Service: crash loop
Symptoms: service_restart_events_total increases repeatedly, service_uptime_seconds stays low, or logs contain "Start request repeated too quickly" or "Scheduled restart job".
Meaning: the service fails again after each start. Another restart will not fix the cause.
Check: the first error after each start. Common causes are bad configuration, a missing file or permission, a port in use, or an unavailable dependency.
Safe action: send-notification with the repeated error. Do not recommend restart-service. Risk: medium.

## Service: port already in use
Symptoms: the service fails to start and logs contain "Address already in use" or "bind() failed".
Meaning: another process, often an old copy of the same service, is using the port.
Safe action: send-notification to identify the process that owns the port. Do not propose kill-process unless its name and PID are confirmed. Risk: medium.

## Service: high CPU or memory usage
Symptoms: service_cpu_usage_percent, service_memory_usage_percent or service_memory_rss_bytes is high for one service.
Check: whether usage keeps growing or follows the workload, and whether logs show errors at the same time.
Supports a restart: sustained growth together with errors or slow responses.
Against a restart: a short spike or a stable high value during normal load.
Safe action: send-notification, or restart-service when the fault is supported. A restart interrupts users. Risk: medium.

## Service: failure caused by a dependency
Symptoms: logs show "Connection refused", "Connection timed out" or "Dependency failed for" and name another service or host.
Meaning: the reporting service is affected, but the root cause is in the dependency.
Check: the status of the dependency before the affected service.
Safe action: remediate the dependency only if evidence shows that it is down. Otherwise send-notification. Risk: medium.
