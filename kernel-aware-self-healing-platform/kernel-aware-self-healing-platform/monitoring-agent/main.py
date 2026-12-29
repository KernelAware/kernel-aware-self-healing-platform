
from sender.promethes_sender.exporter_cpu import update_cpu_metrics
from fastapi import FastAPI
from fastapi.responses import Response
from sender.promethes_sender.exporter_disk import update_disk_metrics
from sender.promethes_sender.exporter_logs import update_logs_metrics
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from collectors.system_metrics.process import initialize_cpu_measurement

from sender.promethes_sender.exporter_network import update_network_metrics
from sender.promethes_sender.exporter_process import update_process_metrics
from sender.promethes_sender.exporter_service import update_service_metrics
from sender.promethes_sender.exporter_memory import update_memory_metrics
from sender.promethes_sender.exporter_health import update_health_metrics

from collectors.process_details.process_collector import get_processes
from sender.backend_sender.send_backend import send_inventory

from collectors.service_details.service_collector import get_services

from collectors.network_details.network_interface_discovery import (
    get_network_interface_inventory,
)

from sender.promethes_sender.exporter_network import update_packet_loss_metrics

import logging
import threading
import time
import sys

from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from system_config import SYSTEM_ID
from collectors.ebpf import EBPFManager
from sender.backend_sender.send_ebpf_events import EBPFEventSender
from sender.kafka_ebpf_sender import KafkaEBPFEventSender
import os


EBPF_QUEUE_CAPACITY = int(os.getenv("EBPF_QUEUE_CAPACITY", "10000"))

EBPF_BATCH_SIZE = int(
    os.getenv("EBPF_BATCH_SIZE", "100")
)

EBPF_BATCH_INTERVAL_SECONDS = float(
    os.getenv("EBPF_BATCH_INTERVAL_SECONDS", "1")
)

app = FastAPI()
logger = logging.getLogger(__name__)
EBPF_EVENT_TRANSPORT = os.getenv("EBPF_EVENT_TRANSPORT", "kafka").lower()

if EBPF_EVENT_TRANSPORT == "kafka":
    ebpf_sender = KafkaEBPFEventSender(
        max_queue_size=EBPF_QUEUE_CAPACITY,
    )
elif EBPF_EVENT_TRANSPORT == "http":
    # Kept as an explicit migration fallback. It is never started together
    # with Kafka, so eBPF events cannot be duplicated across both paths.
    ebpf_sender = EBPFEventSender(
        os.environ.get("KAISP_BACKEND_URL", "http://localhost:8000"),
        max_queue_size=EBPF_QUEUE_CAPACITY,
        batch_size=EBPF_BATCH_SIZE,
        flush_seconds=EBPF_BATCH_INTERVAL_SECONDS,
    )
else:
    raise RuntimeError("EBPF_EVENT_TRANSPORT must be 'kafka' or 'http'")
ebpf_stop = threading.Event()


@app.on_event("shutdown")
def stop_ebpf_collector():

    logger.info("Stopping monitoring agent...")

    ebpf_stop.set()
    ebpf_sender.close()

    logger.info("Monitoring agent stopped")


# --------------------------------------------------
# START INDIVIDUAL METRIC COLLECTOR THREADS
# --------------------------------------------------

def start_collector(name, collector, interval):

    def run_collector():

        time.sleep(2)

        while True:

            started = time.monotonic()

            try:
                collector()

            except Exception:
                logger.exception(
                    "%s metrics collection failed",
                    name
                )

            elapsed = time.monotonic() - started

            time.sleep(max(0, interval - elapsed))

    threading.Thread(
        target=run_collector,
        daemon=True,
        name=f"metrics-{name}"
    ).start()

    logger.info(
        "%s collector started with %s-second interval",
        name,
        interval
    )


# --------------------------------------------------
# METRIC COLLECTION
# --------------------------------------------------

def collect_metrics():

    initialize_cpu_measurement()

    time.sleep(2)

    start_collector("cpu", update_cpu_metrics, 5)
    start_collector("memory", update_memory_metrics, 5)
    start_collector("disk", update_disk_metrics, 5)
    start_collector("network", update_network_metrics, 5)
    start_collector("packet_loss", update_packet_loss_metrics, 60)

    #start_collector("logs", update_logs_metrics, 60)

    start_collector("process", update_process_metrics, 15)
    start_collector("service", update_service_metrics, 30)

    start_collector("health", update_health_metrics, 60)


def collect_ebpf():
    ebpf_sender.start()

    try:
        EBPFManager(
            SYSTEM_ID,
            ebpf_sender.submit,
            ebpf_stop
        ).run()

    finally:
        ebpf_stop.set()
        ebpf_sender.close()


# --------------------------------------------------
# PROCESS INVENTORY COLLECTION
# --------------------------------------------------

def collect_process_inventory():

    while True:

        try:
            processes = get_processes()

            send_inventory(
                system_id=SYSTEM_ID,
                items=processes,
                inventory_type="processes"
            )

        except Exception as e:
            logger.error(
                "Process inventory error: %s",
                e
            )

        time.sleep(30)


# --------------------------------------------------
# SERVICE INVENTORY COLLECTION
# --------------------------------------------------

def collect_service_inventory():

    while True:

        try:
            services = get_services()

            send_inventory(
                system_id=SYSTEM_ID,
                items=services,
                inventory_type="services"
            )

        except Exception as e:
            logger.error(
                "Service inventory error: %s",
                e
            )

        time.sleep(30)


# --------------------------------------------------
# NETWORK INTERFACE INVENTORY COLLECTION
# --------------------------------------------------

def collect_network_interface_inventory():

    while True:

        try:
            interfaces = get_network_interface_inventory()

            send_inventory(
                system_id=SYSTEM_ID,
                items=interfaces,
                inventory_type="network_interfaces",
            )

            logger.info(
                "Network interface inventory sent successfully. "
                "Interfaces discovered: %s",
                len(interfaces),
            )

        except Exception:
            logger.exception(
                "Network interface inventory collection failed"
            )

        time.sleep(30)


# --------------------------------------------------
# START BACKGROUND THREADS
# --------------------------------------------------

threading.Thread(
    target=collect_metrics,
    daemon=True,
    name="metrics-manager"
).start()

threading.Thread(
    target=collect_ebpf,
    daemon=True,
    name="ebpf-collector",
).start()


threading.Thread(
    target=collect_process_inventory,
    daemon=True,
    name="process-inventory"
).start()


threading.Thread(
    target=collect_service_inventory,
    daemon=True,
    name="service-inventory"
).start()


threading.Thread(
    target=collect_network_interface_inventory,
    daemon=True,
    name="network-interface-inventory"
).start()


# --------------------------------------------------
# PROMETHEUS METRICS ENDPOINT
# --------------------------------------------------

@app.get("/system_metrics")
def metrics():

    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST
    )
