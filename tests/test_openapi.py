from iot.api.openapi import OAUTH_ADMIN_SCHEME_NAME


def test_openapi_declares_oauth_admin_security(client):
    schema = client.get("/openapi.json").json()
    schemes = schema["components"]["securitySchemes"]
    assert OAUTH_ADMIN_SCHEME_NAME in schemes
    assert schemes[OAUTH_ADMIN_SCHEME_NAME]["type"] == "http"
    assert schemes[OAUTH_ADMIN_SCHEME_NAME]["scheme"] == "bearer"

    post_tenants = schema["paths"]["/api/v1/tenants"]["post"]
    assert post_tenants["security"] == [{OAUTH_ADMIN_SCHEME_NAME: []}]
