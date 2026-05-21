# Edge / API Gateway Authentication

This document describes the **vendor-neutral** contract between an API gateway (Kong, Traefik, NGINX Ingress, Envoy, AWS API Gateway, etc.) and the FastAPI IoT backend.

## Architecture

1. **Gateway** terminates TLS, rate-limits, and calls **External Auth** for human/admin routes.
2. **`POST /internal/auth/verify`** validates the OAuth JWT, checks tenant session revocation (Redis), and returns identity headers.
3. **FastAPI** receives trusted `X-Auth-*` headers (when `TRUST_EDGE_AUTH=true`) or falls back to in-app JWT verification (local dev).

Device telemetry (`POST /api/v1/telemetry`) uses **device API keys** in the app layer and is not required to pass through JWT edge auth.

## Route policy

| Path prefix | Edge policy | App dependency |
|-------------|-------------|----------------|
| `/api/v1/health` | None | None |
| `/api/v1/telemetry` | None (or device policy later) | `require_device_auth` |
| `/api/v1/tenants` | JWT + admin | `require_edge_admin` |
| `/api/v1/tenants/{id}/files` | JWT + admin | `require_edge_admin` |
| `/api/v1/tenants/{id}/sessions/revoke` | JWT + admin | `require_edge_admin` |
| `/docs`, `/openapi.json` | Optional admin in prod | — |

**Revoke nuance:** Global admin tokens may omit `tenant_id`. Revocation writes go to Redis (`iot:tenants:revoked`); all replicas and the verify endpoint share that set when `REDIS_URL` is configured.

## Identity headers (gateway → app)

The gateway **must overwrite** these headers; clients must not be able to spoof them on the public internet.

| Header | Meaning |
|--------|---------|
| `X-Auth-Verified` | `true` when the gateway completed verify |
| `X-Auth-Subject` | JWT `sub` |
| `X-Auth-Tenant-Id` | Optional tenant UUID |
| `X-Auth-Provider` | e.g. `cognito`, `google`, `stub`, `edge` |
| `X-Auth-Roles` | Comma-separated, e.g. `admin` |

App settings:

- `TRUST_EDGE_AUTH=true` — accept forwarded identity on admin routes.
- `EDGE_AUTH_REQUIRE_VERIFIED_HEADER=true` — require `X-Auth-Verified: true`.
- `TRUSTED_PROXY_CIDRs` — optional comma-separated CIDRs for upstream connections (empty = trust all, suitable only behind a closed network).

## External Auth Service: `POST /internal/auth/verify`

**Request** (JSON or pass bearer in `Authorization`):

```json
{
  "token": "",
  "path": "/api/v1/tenants",
  "method": "POST",
  "require_admin": true
}
```

**Success (200):** JSON body plus response headers to forward upstream:

- `X-Auth-Verified: true`
- `X-Auth-Subject`, `X-Auth-Provider`, optional `X-Auth-Tenant-Id`, `X-Auth-Roles`

**Failure:** `401` invalid/revoked token, `403` missing admin, `503` auth not configured.

Disable in dev with `INTERNAL_AUTH_ENABLED=false` (returns 404).

## Redis (shared state)

Set `REDIS_URL` so all API replicas and the verify path share:

- **Tenant revocation:** `SADD iot:tenants:revoked {tenant_id}`
- **Device auth cache:** `device_auth:{device_id}:{fingerprint}` with TTL

`AUTH_REDIS_FAIL_CLOSED=true` (default): if Redis is down, tenant revocation checks treat tenants as revoked.

## Gateway wiring (ops)

### Network

- Expose only the **gateway** publicly.
- FastAPI Service type **ClusterIP** (no public Route that bypasses the gateway).
- Gateway reaches `http://iot-api:8000/internal/auth/verify` for auth and `http://iot-api:8000/api/v1/...` for upstream.

### NGINX `auth_request` (illustrative)

```nginx
location /api/v1/tenants {
    auth_request /_auth_verify;
    auth_request_set $auth_sub $upstream_http_x_auth_subject;
    proxy_set_header X-Auth-Verified $upstream_http_x_auth_verified;
    proxy_set_header X-Auth-Subject $upstream_http_x_auth_subject;
    proxy_set_header X-Auth-Tenant-Id $upstream_http_x_auth_tenant_id;
    proxy_set_header X-Auth-Provider $upstream_http_x_auth_provider;
    proxy_set_header X-Auth-Roles $upstream_http_x_auth_roles;
    proxy_pass http://iot-api:8000;
}

location = /_auth_verify {
    internal;
    proxy_pass http://iot-api:8000/internal/auth/verify;
    proxy_pass_request_body on;
    proxy_set_header Content-Type application/json;
    proxy_set_body '{"path":"$request_uri","method":"$request_method","require_admin":true}';
}
```

Map `Authorization` through to the verify subrequest per your NGINX version.

### Envoy `ext_authz`

Configure `grpc_service` or `http_service` pointing at `/internal/auth/verify`; copy allowed response headers to the upstream request.

### AWS

API Gateway JWT authorizer or Lambda authorizer can call the same verify URL inside the VPC; forward returned headers to the integration.

## Local development

Without a gateway:

```bash
poetry run iot-api
# TRUST_EDGE_AUTH=false — uses in-app OAuth stub (OAUTH_STUB_TOKEN)
```

Simulate edge headers:

```bash
curl -H "X-Auth-Verified: true" \
     -H "X-Auth-Subject: admin" \
     -H "X-Auth-Roles: admin" \
     -H "X-Auth-Provider: stub" \
     http://localhost:8000/api/v1/tenants ...
```

(Set `TRUST_EDGE_AUTH=true` in `.env`.)

## Phased rollout

1. Deploy with `REDIS_URL` (shared revocation + cache).
2. Point gateway external auth at `/internal/auth/verify`.
3. Enable `TRUST_EDGE_AUTH=true` on API pods behind the gateway.
4. Optionally strip `Authorization` at the gateway after verify.
