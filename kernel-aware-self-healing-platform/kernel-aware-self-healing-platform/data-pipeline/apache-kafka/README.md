# KAISP Apache Kafka — Phase 1

Kafka is integrated into the main deployment Compose file at
`deployment/docker/docker-compose.yml`, alongside Redis, Prometheus, Grafana,
Loki, and the dashboard. The existing monitoring path remains unchanged:

The local `docker-compose.yml` in this directory is also provided for a
Kafka-only start. Use **one Compose entry point at a time** because both use the
same container name, host port, and persistent volume.

```text
Monitoring Agent -> Prometheus -> Grafana
```

Kafka provides the future eBPF event path. It runs as a single official Apache
Kafka broker in KRaft mode without Zookeeper. Replication factor 1 is for local
development only and is not high availability; production requires multiple
brokers.

## Start from the project deployment directory

```bash
cd ~/Desktop/'3rd yr project'/kernel-aware-self-healing-platform/kernel-aware-self-healing-platform/kernel-aware-self-healing-platform/deployment/docker
docker compose up -d
docker compose ps
```

Kafka should appear as `kaisp-kafka` and become `healthy`. It uses:

- Host listener: `localhost:29092`
- Docker listener: `kafka:9092`
- Persistent volume: `kaisp-kafka-data`
- Internal Docker network: the Compose project default network

Host applications use `localhost:29092`; future containers in this Compose
project use `kafka:9092`.

## Create the topic

The topic is `kaisp.ebpf.events` with 3 partitions, replication factor 1,
7-day retention, and cleanup policy `delete`. Run this idempotent command from
this directory:

```bash
./scripts/create-topics.sh
```

List and inspect topics:

```bash
docker compose -f ../../deployment/docker/docker-compose.yml exec kafka \
  /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:9092 --list

docker compose -f ../../deployment/docker/docker-compose.yml exec kafka \
  /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:9092 \
  --describe --topic kaisp.ebpf.events
```

## Verify Kafka

The verification script checks broker health, topic partitions, publishing and
consuming a test message, and Docker-network connectivity. Add
`--with-restart` to verify persistence across a restart:

```bash
./scripts/verify-kafka.sh
./scripts/verify-kafka.sh --with-restart
```

Stop services without deleting Kafka data:

```bash
cd ../../deployment/docker
docker compose stop
docker compose down
```

Delete Kafka data only for an intentional reset:

```bash
docker compose down -v
```

## Troubleshooting

```bash
docker compose ps
docker compose logs --tail=200 kafka
docker inspect --format '{{json .State.Health}}' kaisp-kafka
sudo ss -ltnp | grep ':29092'
```

If port 29092 is occupied, set `KAFKA_EXTERNAL_PORT` in a `.env` file in the
deployment directory and recreate the Compose services. Do not use
`localhost:29092` from another container; use `kafka:9092`.

Phase 1 does not add a producer or consumer, modify Redis, change FastAPI
endpoints, create PostgreSQL tables, or modify Prometheus/Grafana.
