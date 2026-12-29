#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/../../.." && pwd)"
COMPOSE_FILE="${PROJECT_ROOT}/deployment/docker/docker-compose.yml"
CONTAINER_NAME="${KAFKA_CONTAINER_NAME:-kaisp-kafka}"
TOPIC="${KAFKA_TOPIC:-kaisp.ebpf.events}"
BOOTSTRAP_SERVER="${KAFKA_BOOTSTRAP_SERVER:-kafka:9092}"
WITH_RESTART=false

[[ "${1:-}" == "--with-restart" ]] && WITH_RESTART=true
[[ $# -le 1 ]] || { echo "Usage: $0 [--with-restart]" >&2; exit 2; }

if ! docker info >/dev/null 2>&1; then
  echo "ERROR: Docker daemon is unavailable." >&2
  exit 1
fi
if [[ "$(docker inspect --format '{{.State.Status}}' "${CONTAINER_NAME}" 2>/dev/null || true)" != running ]]; then
  echo "ERROR: ${CONTAINER_NAME} is not running. Start deployment Compose first." >&2
  exit 1
fi

health="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' "${CONTAINER_NAME}")"
[[ "${health}" == healthy ]] || { echo "ERROR: broker health is ${health}." >&2; exit 1; }
echo "PASS: broker is healthy."

"${SCRIPT_DIR}/create-topics.sh"
description="$(docker compose -f "${COMPOSE_FILE}" exec -T kafka \
  /opt/kafka/bin/kafka-topics.sh --bootstrap-server "${BOOTSTRAP_SERVER}" \
  --describe --topic "${TOPIC}")"
grep -Eq 'PartitionCount: *3|PartitionCount=3' <<<"${description}" || {
  echo "ERROR: ${TOPIC} does not have three partitions." >&2
  exit 1
}
echo "PASS: topic exists with three partitions."

marker="phase1-verify-$(date +%s)-${RANDOM}"
payload="{\"system_id\":\"${marker}\",\"phase\":1}"
printf '%s:%s\n' "${marker}" "${payload}" | docker compose -f "${COMPOSE_FILE}" exec -T kafka \
  /opt/kafka/bin/kafka-console-producer.sh --bootstrap-server "${BOOTSTRAP_SERVER}" \
  --topic "${TOPIC}" --property parse.key=true --property key.separator=:
consumed="$(docker compose -f "${COMPOSE_FILE}" exec -T kafka \
  /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server "${BOOTSTRAP_SERVER}" \
  --topic "${TOPIC}" --from-beginning --timeout-ms 15000 --max-messages 100 \
  --property print.key=true 2>/dev/null || true)"
grep -Fq "${marker}" <<<"${consumed}" || { echo "ERROR: test message was not consumed." >&2; exit 1; }
echo "PASS: test message was published and consumed."

if [[ "${WITH_RESTART}" == true ]]; then
  docker compose -f "${COMPOSE_FILE}" restart kafka >/dev/null
  timeout 120s bash -c "until [[ \"\$(docker inspect --format '{{.State.Health.Status}}' '${CONTAINER_NAME}' 2>/dev/null)\" == healthy ]]; do sleep 2; done"
  persisted="$(docker compose -f "${COMPOSE_FILE}" exec -T kafka \
    /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server "${BOOTSTRAP_SERVER}" \
    --topic "${TOPIC}" --from-beginning --timeout-ms 15000 --max-messages 100 \
    --property print.key=true 2>/dev/null || true)"
  grep -Fq "${marker}" <<<"${persisted}" || { echo "ERROR: message did not survive restart." >&2; exit 1; }
  echo "PASS: Kafka data survived restart."
fi
