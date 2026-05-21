flowchart TD

    subgraph DEVICES["Mobile Thermo Boxes"]
        MCU["MCU + Sensors"]
        MODEM["LTE-M Modem"]
        STORAGE["Local Flash/SQLite Buffer"]
    end

    MCU --> STORAGE
    MCU --> MODEM

    MODEM -->|MQTT over TLS| LB["Load Balancer / Ingress"]

    subgraph K8S["Kubernetes / k3s Cluster"]

        MQTT["EMQX / HiveMQ Cluster"]

        MQTT --> RULES["Routing / Validation Layer"]

        RULES --> KAFKA["Kafka / NATS"]

        RULES --> SHADOW["Device Shadow Service"]

        RULES --> OTA["OTA Firmware Service"]

        KAFKA --> TELEMETRY["Telemetry Processor<br/>FastAPI Workers"]

        KAFKA --> ALERTS["Alert Engine"]

        KAFKA --> ANALYTICS["Analytics Pipeline"]

        TELEMETRY --> TIMESCALE["TimescaleDB"]

        TELEMETRY --> S3["S3-Compatible Storage<br/>(MinIO)"]

        ALERTS --> NOTIFY["Notification Service"]

        SHADOW --> REDIS["Redis Cache"]

        OTA --> FW["Firmware Storage"]

        API["FastAPI Public API"]

        API --> TIMESCALE
        API --> REDIS
        API --> SHADOW

        GRAFANA["Grafana"]

        GRAFANA --> TIMESCALE

        PROM["Prometheus"]

        PROM --> MQTT
        PROM --> API
        PROM --> TELEMETRY

    end

    LB --> MQTT

    USERS["Web / Mobile App"] --> API