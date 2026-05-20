# IoT Backend Best Practices

Reference guide for building scalable, secure, and fast IoT platforms. These practices are industry-aligned and complement the architecture described in [AGENTS.md](./AGENTS.md).

---

## 1. IoT Platform Design

### Device identity and lifecycle

- Assign each device a **stable, globally unique ID** (UUID or ULID). Avoid recycled serial numbers as primary keys across tenants.
- Model a clear lifecycle: `provisioned → active → inactive → decommissioned`. Revoke credentials immediately on decommission.
- Store **tenant_id** on every device and telemetry record for isolation, billing, and query pruning.
- Separate **device credentials** (API keys, certs) from **human credentials** (OAuth). Devices need lightweight, high-throughput auth; operators need RBAC and audit trails.

### Protocol selection

| Use case | Typical choice |
|----------|----------------|
| Frequent small telemetry (5–30s intervals) | HTTP/REST or MQTT |
| Duplex command-and-control, live dashboards | WebSockets or MQTT |
| Constrained networks, many edge nodes | MQTT with QoS 0/1 |
| Large batch uploads (logs, firmware metrics) | HTTP with compression |

- Prefer **MQTT** when you need pub/sub, offline buffering, and broker-side fan-out; bridge into your internal message bus rather than coupling the API directly to devices.
- Use **HTTP** when devices already speak REST, payloads are large, or you want stateless edge integration behind standard load balancers.

### Telemetry schema

- Treat payloads as **semi-structured**: a small set of required fields (`device_id`, `tenant_id`, `timestamp`, `metrics`) plus an extensible `metrics` object.
- Use **server-side `received_at`** in addition to device `timestamp` to detect clock drift and ordering issues.
- Version schemas explicitly when breaking changes are unavoidable; prefer additive fields over renames.
- Document **unit and type** conventions (e.g., `temp_c` as float, Celsius) to avoid ambiguous analytics.

### Command and control (C2)

- Make commands **idempotent** (command_id deduplication) so retries from flaky networks do not double-actuate.
- Acknowledge commands with explicit states: `queued → sent → acknowledged → failed`.
- Set **timeouts and TTL** on commands; stale commands should not execute after a device reboot.

### Firmware and configuration

- Sign firmware artifacts; verify signatures on device before apply.
- Roll out config changes in **rings** (canary → staging → production) per tenant or device group.
- Never embed long-lived secrets in firmware; use **short-lived tokens** or per-device keys provisioned at manufacturing or first boot.

---

## 2. Scalability

### Stateless ingestion tier

- API instances must be **shared-nothing**: no in-memory session or device state required for routing.
- Outsource connection state, token caches, and rate-limit counters to a **distributed cache** (Redis, Valkey).
- Return **202 Accepted** quickly after validating auth and enqueueing; never block the request on database writes.

### Async pipeline

```
Device → API (validate + enqueue) → Message broker → Workers → Hot store + Data lake
```

- Decouple ingestion from persistence with a **durable message queue** (Kafka, Redis Streams, RabbitMQ, SQS).
- Scale **consumer groups** independently from API replicas based on queue lag.
- Use **batch writes** (hundreds–thousands of rows per transaction) to protect the database from per-message commits.

### Data tiering

| Tier | Purpose | Typical technology |
|------|---------|-------------------|
| Hot | Last hours–days, dashboards, alerts | TimescaleDB, InfluxDB, Redis |
| Warm | Last weeks–months, operational queries | Partitioned PostgreSQL, Timescale |
| Cold | Years of history, ML, compliance | S3 + Parquet/Iceberg, Athena, Trino |

- Partition cold storage by **tenant_id + time** (and optionally `device_type`) so analytical queries skip irrelevant data.
- **Micro-batch** writes to object storage (16–128 MB or 2–5 minute windows) to avoid the S3 small-file problem and reduce PUT costs.

### Multi-tenancy

- For 100k+ devices, prefer **soft isolation** (shared DB, `tenant_id` on every row) with row-level security or strict application-level filters.
- Index and partition by `tenant_id` first, then time, for telemetry tables.
- Enforce tenant scope in **every** query and auth check; never trust client-supplied tenant_id without verifying against the authenticated principal.

### Capacity planning

- Estimate peak RPS: `(devices × reports_per_second)`.
- Plan headroom of **2–3×** for bursts, firmware events, and regional failover.
- Monitor **p95/p99 latency** at the edge, queue depth, consumer lag, and DB connection pool saturation.

### Resilience

- Design for **at-least-once delivery**; consumers must be idempotent (natural keys, upserts, dedup tables).
- Define **backpressure** policies: scale workers, trim old queue messages (FIFO), or rate-limit noisy devices at the API.
- Run **multi-AZ** deployments; avoid single points of failure in broker, cache, and metadata DB.

---

## 3. Security

### Authentication and authorization

- **Devices**: API keys or mTLS; store only **hashed** secrets server-side (PBKDF2, bcrypt, or HMAC with a server pepper). Compare with constant-time functions.
- **Humans**: OAuth 2.0 / OIDC (Google, Cognito, etc.) with short-lived access tokens and refresh rotation.
- Bind telemetry payloads to the authenticated **device_id** and **tenant_id**; reject mismatches (403).
- Apply **least privilege**: devices write telemetry; operators read dashboards; admins manage fleet—separate scopes.

### Transport and network

- **TLS 1.2+** everywhere (device → API, API → broker, workers → DB).
- Prefer **private networking** for workers and databases; expose only the API through a WAF or API gateway.
- Rotate certificates and API keys on a schedule; support **graceful key rollover** (two valid keys per device during migration).

### Secrets management

- Load secrets from a vault or managed secrets service (AWS Secrets Manager, HashiCorp Vault)—not from source control.
- Use distinct peppers/keys per environment (dev/staging/prod).
- Audit access to provisioning endpoints that mint device credentials.

### Abuse prevention

- **Per-device and per-tenant rate limits** (sliding window in Redis) to contain broken or compromised firmware.
- Validate payload size limits and JSON depth to prevent DoS.
- Log and alert on auth failure spikes and abnormal telemetry volume per device.

### Compliance and privacy

- Classify data (PII, location, telemetry) and apply retention policies per tier.
- Support **tenant data export and deletion** for GDPR-style requests.
- Encrypt data at rest (DB, S3) and restrict bucket policies by IAM role.

---

## 4. Performance and low latency

### API edge (<50 ms target)

- Minimize work in the request path: auth cache hit → schema validation → serialize → publish.
- Avoid synchronous DB round-trips during ingestion.
- Use **async I/O** (async FastAPI, async Redis/HTTP clients) and right-size connection pools.
- Enable HTTP **keep-alive** and compression for large batches (`gzip`, `zstd`).

### Caching

- Cache successful **device auth** results with a short TTL (e.g., 5–15 minutes) keyed by device + key fingerprint—never cache failures as successes.
- Cache read-heavy metadata (device registry) with explicit invalidation on updates.

### Database and queries

- Use **time-series–friendly** storage for hot telemetry (hypertables, TTL, compression).
- Query with bounded time ranges; never full-table scans for dashboards.
- Pre-aggregate for common dashboard grains (1m, 5m, 1h rollups) via continuous aggregates or materialized views.

### Observability

- Structured logs with `trace_id`, `device_id`, `tenant_id` (redact secrets).
- Metrics: RPS, latency histograms, queue lag, error rates, pool usage.
- Distributed tracing from API through workers to storage.
- SLOs: e.g., 99% of ingest requests < 100 ms, consumer lag < 30 s under normal load.

### Load testing

- Simulate realistic device behavior (interval jitter, payload size distribution, auth on every request).
- Test **10× expected fleet** before launch; watch memory leaks and GC under sustained load.
- Chaos-test broker and cache failures to validate degradation modes.

---

## 5. Operational excellence

### Deployment

- **Immutable infrastructure**: container images, blue/green or rolling deploys, health checks on `/health` (liveness) and readiness (broker + DB connectivity).
- Feature flags for risky paths (new schema fields, new broker topics).
- Infrastructure as code for reproducible environments.

### Monitoring and alerting

| Signal | Alert when |
|--------|------------|
| Ingest p99 latency | Sustained above SLO |
| Queue depth / lag | Growing unbounded |
| Auth failure rate | Spike vs baseline |
| DB connections | Near pool limit |
| Disk / retention | Approaching capacity |

### Disaster recovery

- Document RPO/RTO for telemetry (often minutes of loss acceptable) vs billing metadata (stricter).
- Replicate object storage and metadata DB; test restore procedures regularly.

---

## 6. Development practices (aligned with this repo)

- **Hexagonal architecture**: domain models and ports in the core; swap Redis, Kafka, Postgres, S3 via adapters without changing business logic.
- **Contract-first APIs**: OpenAPI from FastAPI; version URLs (`/api/v1`).
- **Test auth and tenancy** in integration tests—401/403 paths are as important as happy paths.
- **Pin dependencies** (Poetry lockfile) and scan for CVEs in CI.
- Keep [AGENTS.md](./AGENTS.md) as the project roadmap; use this file as a general industry checklist.

---

## Further reading

- [NIST IoT Cybersecurity](https://www.nist.gov/itl/applied-cybersecurity/nist-cybersecurity-iot-program)
- [AWS IoT Well-Architected Lens](https://docs.aws.amazon.com/wellarchitected/latest/iot-lens/)
- [OGC SensorThings API](https://www.ogc.org/standards/sensorthings) — reference model for observations
- [Apache Iceberg](https://iceberg.apache.org/) / [Delta Lake](https://delta.io/) — schema evolution on data lakes
