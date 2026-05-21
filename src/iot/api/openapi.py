"""OpenAPI / Swagger UI security scheme definitions."""

from fastapi.openapi.utils import get_openapi
from fastapi.security import HTTPBearer

from iot.config.settings import Settings

OAUTH_ADMIN_SCHEME_NAME = "OAuthAdmin"

# Used as a FastAPI dependency so /docs shows Authorize (Bearer JWT).
oauth_admin_bearer = HTTPBearer(
    scheme_name=OAUTH_ADMIN_SCHEME_NAME,
    bearerFormat="JWT",
    description=(
        "OAuth 2.0 bearer token for admin operations. "
        "Accepted issuers: Google, AWS Cognito, or the dev stub when enabled."
    ),
    auto_error=False,
)


def oauth_admin_bearer_description(settings: Settings) -> str:
    description = (
        "OAuth 2.0 bearer JWT for human administrators. "
        "Requires an `admin` claim or `admin` scope when "
        "OAUTH_REQUIRE_ADMIN_CLAIM is enabled."
    )
    if settings.oauth_stub_enabled:
        description += (
            f" Development: use the stub token from OAUTH_STUB_TOKEN "
            f"(default `{settings.oauth_stub_token}`)."
        )
    return description


def configure_openapi(app, settings: Settings) -> None:
    """Attach security scheme metadata and per-route requirements for Swagger UI."""

    def custom_openapi():
        if app.openapi_schema:
            return app.openapi_schema

        schema = get_openapi(
            title=app.title,
            version=app.version,
            description=getattr(app, "description", None),
            routes=app.routes,
        )
        components = schema.setdefault("components", {})
        security_schemes = components.setdefault("securitySchemes", {})
        security_schemes[OAUTH_ADMIN_SCHEME_NAME] = {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": oauth_admin_bearer_description(settings),
        }

        app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = custom_openapi
