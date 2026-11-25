import httpx


async def test_health_ok(client: httpx.AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "0.1.0"}
    assert response.headers["x-request-id"]


async def test_ready_reports_every_check(client: httpx.AsyncClient) -> None:
    response = await client.get("/health/ready")
    body = response.json()
    assert set(body["checks"]) == {"database", "redis", "meilisearch", "storage"}
    expected = (
        200 if body["checks"]["database"] == "ok" and body["checks"]["redis"] == "ok" else 503
    )
    assert response.status_code == expected
