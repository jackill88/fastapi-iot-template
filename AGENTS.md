We are using python 3.13 - conda env
Activate it with
conda activate fastapi-iot


fastapi-iot-template/
├── pyproject.toml          # deps + hatch build
├── .env.example
├── src/iot/
│   ├── main.py             # uvicorn entry (iot-api CLI)
│   ├── config/settings.py
│   ├── domain/models/      # Tenant, Device, Telemetry (Pydantic)
│   ├── ports/              # ABC contracts from AGENTS.md + CachePort
│   ├── adapters/           # empty packages for Phase 2–4
│   ├── core/container.py   # DI container for wiring adapters
│   ├── services/telemetry.py
│   └── api/
│       ├── app.py          # create_app()
│       └── v1/             # health + telemetry routes
└── tests/


# DESIGN GOALS
Create a FastApi backend for our IoT infrastructure.
The application should be horizontally scalable (supporting scaling from 1,000 to 100,000+ active devices).
We suppose that devices are not always 'online' - there might be problems with the internet on the device.

# Modules & Architecture
Because this is a backend that should support scaling and adaptability, we need to use abstract classes + interfaces in the core (Ports and Adapters / Hexagonal Architecture) so we can use them as a scaffolding for concrete infrastructure.

# Authorization service
We need to support OAuth and API access key auth. For OAuth we will support GoogleOauth and AWS Cognito for now.

---

# IoT Scalable Backend: Architectural Specification & Development Roadmap

## 1. Executive Summary & Scale Objectives
The goal of this repository is to establish a high-performance, horizontally scalable FastAPI-based backend capable of handling telemetry ingestion and command-and-control operations for a rapidly expanding fleet of IoT devices.

* **Scale Requirements**: Seamlessly scale from **1,000 devices** (current state) to **100,000+ devices** (target state).
* **Ingestion Profile**: Assuming each device reports telemetry every 5-10 seconds, the ingestion tier must process **10,000 to 20,000 requests per second (RPS)** with low-latency execution (<50ms at the API edge).
* **High Availability**: Shared-nothing architecture supporting horizontal auto-scaling (e.g., via Kubernetes or AWS ECS) without single points of failure.
* **Flexibility & Portability**: Strict adherence to Hexagonal Architecture (Ports and Adapters) using Python's Abstract Base Classes (`abc.ABC`) to decouple core business logic from databases, brokers, and third-party security providers.

---

## 2. Core Architectural Principles

### 2.1 Hexagonal Architecture (Ports & Adapters)
To ensure the backend remains completely modular and infrastructure-agnostic (e.g., allowing a seamless transition from Redis Streams to Apache Kafka or swapping PostgreSQL/TimescaleDB for DynamoDB), we structure the codebase into three main layers:
1. **Domain (Core Entities)**: Pure business models (e.g., Device, Telemetry, Tenant) constructed using Pydantic, containing no database-specific metadata or framework dependencies.
2. **Ports (Abstract Interfaces)**: Python abstract base classes defining contract signatures for database repositories, message brokers, caching, and auth handlers.
3. **Adapters (Concrete Infrastructure)**: Specific implementations of the ports. Examples include:
   * `PostgreSQLRepositoryAdapter` (implementing metadata ports).
   * `TimescaleDBTelemetryAdapter` or `CassandraTelemetryAdapter` (implementing telemetry ports).
   * `RedisStreamBrokerAdapter` or `KafkaBrokerAdapter` (implementing messaging/ingestion ports).
   * `CognitoAuthAdapter` and `GoogleAuthAdapter` (implementing identity verification ports).

### 2.2 Horizontal Scaling Strategy
* **Stateless API Ingestion**: API instances run fully stateless. Client session storage, device connections, and token caches are entirely outsourced to a high-throughput, distributed cache layer (Redis).
* **Decoupled Asynchronous Ingestion**: Telemetry endpoints must never write directly to the primary database synchronously. The API router immediately publishes the telemetry payload to a distributed message queue (e.g., Redis Streams, RabbitMQ, or Apache Kafka) and returns `202 Accepted` to the device.
* **Worker-Driven Persistence (Batch Writing)**: Distributed consumer groups (background workers) pull telemetry batches from the queue and perform bulk-insert writes into the persistent database, maximizing throughput and preventing connection starvation.
* **Database Partitioning & Sharding**: The telemetry storage engine should utilize time-series optimized database layouts (e.g., TimescaleDB hypertables, InfluxDB, or partitioned PostgreSQL) clustered by Tenant ID and Time.

### 2.3 Immutable Data Lake & Schema Evolution Strategy (Object Storage Tier)
For a system scaling to 100,000+ devices, storing infinite history in a time-series database is cost-prohibitive. We utilize an object storage tier (AWS S3 or MinIO) as our immutable, append-only Data Lake.

* **Mitigating the "Small File Problem" (Micro-Batching)**: Directly writing 20,000 requests per second to S3 as individual 1KB objects leads to astronomical API transaction costs and poor query performance. We implement a buffering worker pool. Workers aggregate incoming messages from the queue in memory or Redis and write them in chunks of **16MB to 128MB** (or every **2 to 5 minutes**) using compressed formats. This cuts PUT API costs by 99.9%.
* **Schema Evolution Solutions**:
  * **Option A: Open Table Formats (Apache Iceberg / Delta Lake)**: Raw data is saved in columnar **Apache Parquet** format. By utilizing Iceberg or Delta Lake tables on top of S3, we achieve full schema evolution support (adding, dropping, or renaming metrics) via metadata catalogs without rewriting legacy data.
  * **Option B: Schema-on-Read (JSON Lines)**: Raw telemetry payloads are written as Gzipped JSON Lines (`.json.gz`). Downstream query engines (AWS Athena, Trino, Snowflake) dynamically project the schema at query time. This is resilient to schema-less IoT changes but results in higher analytical query scan costs.
* **Optimized S3 Partitioning Directory Layout**:
  ```
  s3://telemetry-data-lake/tenant_id={tenant_id}/year={YYYY}/month={MM}/day={DD}/device_type={device_type}/
  ```
  *This partitioning allows query engines to skip 99% of the bucket contents, executing fast, cost-effective scans for specific tenants or date ranges.*

---

## 3. Core Modules & Interface Scaffolding

### 3.1 Device Authentication & Security
The architecture supports a dual-authentication strategy:
1. **OAuth2 (Google & AWS Cognito)**: Used by human administrators, mobile applications, and enterprise dashboards.
2. **API Access Keys (HMAC / High-Throughput Token)**: Used by IoT devices for lightweight, low-overhead REST/WebSocket authentication.

#### Scaffolding Core Interfaces:
```python
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any

class AuthProviderPort(ABC):
    @abstractmethod
    async def verify_token(self, token: str) -> Dict[str, Any]:
        """Verify OAuth JWT token and return decoded claims/user context."""
        pass

class DeviceCredentialPort(ABC):
    @abstractmethod
    async def authenticate_device(self, device_id: str, secret_key: str) -> bool:
        """Verify device-specific REST/API key credential (highly optimized)."""
        pass

    @abstractmethod
    async def register_key(self, device_id: str, tenant_id: str) -> str:
        """Generate and store a new secure API key/secret pair for a device."""
        pass
```

### 3.2 Telemetry Ingestion & Message Broker
Deconstructs API endpoints from downstream processing tasks.

```python
class MessageBrokerPort(ABC):
    @abstractmethod
    async def publish(self, topic: str, payload: dict) -> bool:
        """Asynchronously publish a telemetry payload to a specific topic or stream."""
        pass

    @abstractmethod
    async def subscribe(self, topic: str, consumer_group: str, callback) -> None:
        """Listen to a message stream/queue and execute callback on received payloads."""
        pass
```

### 3.3 Storage Layer (Relational, Time-Series & Object Storage Data Lake)
* **Metadata Store**: Low-write, high-read relational store for user accounts, tenant permissions, and device registries.
* **Telemetry Hot/Warm Store**: Write-heavy time-series database optimized for fast, operational queries (e.g., dashboarding the last 30 days).
* **Telemetry Cold/Analytical Store**: Infinite retention, ultra-low-cost object storage (S3 or MinIO) for historical data lake analysis and machine learning.

```python
class DeviceRegistryPort(ABC):
    @abstractmethod
    async def get_by_id(self, device_id: str) -> Optional[dict]:
        """Fetch metadata for a registered device."""
        pass

    @abstractmethod
    async def register_device(self, device_data: dict) -> dict:
        """Add a new device to the registry."""
        pass

class TelemetryRepositoryPort(ABC):
    @abstractmethod
    async def save_batch(self, telemetry_records: list[dict]) -> bool:
        """Optimized batch insertion for high-throughput time-series metrics."""
        pass

    @abstractmethod
    async def query_range(self, device_id: str, start_time: str, end_time: str) -> list[dict]:
        """Retrieve metrics over a specific time interval."""
        pass

class ObjectStoragePort(ABC):
    @abstractmethod
    async def upload_batch(self, bucket_name: str, object_key: str, data: bytes, content_type: str = "application/x-parquet") -> bool:
        """Upload compressed, batched telemetry data (Parquet or JSONL) to object storage."""
        pass

    @abstractmethod
    async def generate_presigned_url(self, bucket_name: str, object_key: str, expiration_seconds: int = 3600) -> str:
        """Generate a secure download link for reporting, Athena, or ML model training pipelines."""
        pass
```

---

## 4. Proposed Implementation Phases

### Phase 1: Domain Modeling & Port Definitions
* **Objective**: Establish the core domain models using Pydantic and define strict Port interfaces.
* **Why**: Provides an immutable scaffolding contract. Unlocks parallel front-end, back-end, and device firmware development.

### Phase 2: High-Performance Device Auth Pipeline
* **Objective**: Create lightweight, subsecond device API-key authorization middleware with token caching.
* **Why**: Prevents database hit bottlenecks during rapid authentication cycles at high scaling ratios.

### Phase 3: Fast Telemetry Ingestion API (The Queue Layer)
* **Objective**: Implement `/api/v1/telemetry` yielding immediate `202 Accepted` replies.
* **Why**: Decouples API connection hold times from DB transaction wait times, achieving predictable high-volume throughput.

### Phase 4: Persistence Adapters & Worker Architecture
* **Objective**: Construct relational metadata and time-series adapters (PostgreSQL + TimescaleDB) and the backend message consumer workers.
* **Why**: Implements batch-insert mechanics to shield the storage engine from bursty network workloads.

### Phase 5: Horizontal Scalability Verification & Load Testing
* **Objective**: Execute extreme load simulations replicating 10,000 - 100,000 devices.
* **Why**: Identify network/memory leaks, optimize connection pool sizes, and set up automatic horizontal pod scaling.

---

## 5. Architectural Discussion Topics (For the Coding & Design Session)

1. **Protocol Selection (MQTT vs HTTP vs WebSockets)**
   * *Discussion*: Use HTTP/REST for heavy, less frequent telemetry payloads (e.g., batch uploads every 30s). Use persistent WebSockets for low-latency live streaming or duplex command-and-control. Introduce EMQX/Mosquitto MQTT brokers bridged into our `MessageBrokerPort` as needed.
2. **Backpressure & Trim Policies**
   * *Discussion*: If worker consumers fall behind writing to the database due to storage exhaustion, how does the queue react? Do we trim older metrics (FIFO), apply rate limiting at the API edge, or scale up our worker instances?
3. **Database Selection & Cost Optimization**
   * *Discussion*: Compare the operational overhead, write throughput, and query cost of TimescaleDB (relational + time-series hybrid), Cassandra/ScyllaDB (wide-column, highly write-scalable), and AWS DynamoDB (fully managed).
4. **API Rate Limiting & Abuse Prevention**
   * *Discussion*: Safeguarding the ingestion endpoints using a Redis-backed sliding-window rate limiter per Tenant/Device ID to block broken/screaming devices.
5. **Multi-Tenant Isolation Models**
   * *Discussion*: Tenant data isolation strategy. Compare soft-isolation (single DB, `tenant_id` columns with row-level security) vs hard-isolation (schema-per-tenant or DB-per-tenant). For 100k+ devices, column-based partitioning combined with tenant routing is recommended.
6. **Object Storage Tiering & Schema Evolution (The Parquet vs. JSONL Trade-off)**
   * *Discussion*: For long-term historical storage on S3, should we write raw `.json.gz` files (Schema-on-Read, highly robust to sudden device-side changes, higher query costs in Athena) or should we enforce/convert to `.parquet` with Apache Iceberg/Delta Lake (optimized columnar format, 10x-100x cheaper to query, but requires schema resolution workers)? How do we orchestrate schema migrations when device telemetry fields are renamed or types change?

