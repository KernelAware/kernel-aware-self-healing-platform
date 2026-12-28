# Network Runbook

Network incidents are alert-only in this platform. The healing engine does not run network actions.

## Network: interface is down
Symptoms: network_interface_up is 0 for an interface, or logs contain "Link is Down" or "NO-CARRIER".
Check: whether the interface is normally in use. Unused, virtual and container interfaces are often down.
Common causes: unplugged cable, Wi-Fi disconnect, switch fault or driver fault.
Safe action: send-notification naming the interface. Risk: medium.

## Network: packet loss or high latency
Symptoms: network_packet_loss_percent or network_ping_rtt_average_ms is raised.
Check: the target_type label. Loss to the gateway points to the local network. Loss only to the external target points to the internet provider or a remote network.
Against this cause: some hosts block or limit ping, so ping loss alone does not prove that applications are affected. Check that network_ping_probe_completed shows a finished probe.
Safe action: send-notification stating which target is affected. Risk: low.

## Network: interface errors and drops
Symptoms: network_errors_in_total, network_errors_out_total, network_drops_in_total or network_drops_out_total increase quickly.
Meaning: errors usually point to a cable, adapter or driver. Drops usually point to more traffic than the system can process.
Check: these are counters since boot, so only an increase inside the window matters. A large but constant value is old history.
Safe action: send-notification. Risk: low.

## Network: one process is using the bandwidth
Symptoms: sent or received bytes rise sharply compared with network_interface_speed_mbps.
Check: network_process_network_rate_bytes_per_second for the process with the highest rate, and process_network_connections.
Common causes: backup, software update, large download, or unexpected outgoing traffic that needs a security review.
Safe action: send-notification naming the process. Risk: low.

## Network: DNS or connection failures
Symptoms: logs contain "Temporary failure in name resolution", "Connection refused" or "Connection timed out".
Meaning: name resolution failure points to DNS. Refused means the host answered but nothing accepts that port. Timed out means a firewall, route or host problem.
Safe action: send-notification. For a refused local port, check whether the service that owns it is running. Risk: low.
