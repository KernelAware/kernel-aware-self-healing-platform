#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/../../.." && pwd)"
COMPOSE_FILE="${PROJECT_ROOT}/deployment/docker/docker-compose.yml"
TOPIC="${KAFKA_TOPIC:-kaisp.ebpf.events}"
DLQ_TOPIC="${KAFKA_DLQ_TOPIC:-kaisp.ebpf.events.dlq}"
BOOTSTRAP_SERVER="${KAFKA_BOOTSTRAP_SERVER:-kafka:9092}"

if ! command -v docker >/dev/null 2>&1; then
  echo "ERROR: Docker is required but was not found in PATH." >&2
  exit 1
fi
if ! docker info >/dev/null 2>&1; then
  echo "ERROR: Docker daemon is unavailable." >&2
  exit 1
fi
if [[ ! -f "${COMPOSE_FILE}" ]]; then
  echo "ERROR: Compose file not found: ${COMPOSE_FILE}" >&2
  exit 1
fi

echo "Creating topic '${TOPIC}' on ${BOOTSTRAP_SERVER} (safe to repeat)..."
docker compose -f "${COMPOSE_FILE}" exec -T kafka \
  /opt/kafka/bin/kafka-topics.sh --bootstrap-server "${BOOTSTRAP_SERVER}" \
  --create --if-not-exists --topic "${TOPIC}" --partitions 3 \
  --replication-factor 1 --config retention.ms=604800000 \
  --config cleanup.policy=delete
echo "Topic '${TOPIC}' is ready."
echo "Creating DLQ topic '${DLQ_TOPIC}' on ${BOOTSTRAP_SERVER} (safe to repeat)..."
docker compose -f "${COMPOSE_FILE}" exec -T kafka \
  /opt/kafka/bin/kafka-topics.sh --bootstrap-server "${BOOTSTRAP_SERVER}" \
  --create --if-not-exists --topic "${DLQ_TOPIC}" --partitions 3 \
  --replication-factor 1 --config retention.ms=604800000 \
  --config cleanup.policy=delete
echo "Topic '${DLQ_TOPIC}' is ready."
