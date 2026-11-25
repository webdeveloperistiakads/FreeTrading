import httpx
from fastapi import FastAPI

from app.core.errors import AppError
from app.main import create_app


async def test_unknown_route_uses_error_shape(client: httpx.AsyncClient) -> None:
    response = await client.get("/nope", headers={"X-Request-ID": "abc-123"})
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert error["request_id"] == "abc-123"
    assert set(error) == {"code", "message", "details", "request_id"}
    assert response.headers["x-request-id"] == "abc-123"


async def _client_for(app: FastAPI) -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    return httpx.AsyncClient(transport=transport, base_url="http://test")


async def test_app_error_validation_and_internal_error() -> None:
    app = create_app()

    @app.get("/_boom")
    async def boom() -> None:
        raise RuntimeError("secret detail")

    @app.get("/_app_error")
    async def app_error() -> None:
        raise AppError("out_of_stock", "No stock.", 409, {"sku": "A1"})

    @app.get("/_number")
    async def number(n: int) -> int:
        return n

    async with await _client_for(app) as http:
        internal = await http.get("/_boom")
        assert internal.status_code == 500
        assert internal.json()["error"]["code"] == "internal_error"
        assert "secret detail" not in internal.text
        assert internal.json()["error"]["request_id"]

        custom = await http.get("/_app_error")
        assert custom.status_code == 409
        assert custom.json()["error"]["details"] == {"sku": "A1"}

        invalid = await http.get("/_number?n=abc")
        assert invalid.status_code == 422
        error = invalid.json()["error"]
        assert error["code"] == "validation_error"
        assert error["details"]["fields"][0]["field"] == "query.n"
