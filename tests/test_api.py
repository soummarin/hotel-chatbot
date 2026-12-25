"""FastAPI endpoint, validation, isolation, security, and CORS tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app import create_app
from backend.config import Settings
from backend.llm import MockLLMProvider


def test_health_and_hotels_endpoints(api_client: TestClient) -> None:
    health = api_client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["hotels_loaded"] == 2
    assert body["vector_store_ready"] is True

    hotels = api_client.get("/api/hotels")
    assert hotels.status_code == 200
    slugs = {h["slug"] for h in hotels.json()}
    assert slugs == {"renaissance-tlemcen", "azure-bay-demo"}

    detail = api_client.get("/api/hotels/azure-bay-demo")
    assert detail.status_code == 200
    assert detail.json()["is_demo"] is True

    missing = api_client.get("/api/hotels/does-not-exist")
    assert missing.status_code == 404


def test_chat_validation_and_session_isolation(api_client: TestClient) -> None:
    # Missing hotel_id fails validation
    r_missing = api_client.post("/api/chat", json={"message": "Hello"})
    assert r_missing.status_code == 422

    # Blank message fails validation
    r_blank = api_client.post(
        "/api/chat", json={"hotel_id": "renaissance-tlemcen", "message": "   "}
    )
    assert r_blank.status_code == 422

    # Unknown hotel returns 404 safely
    r_unknown = api_client.post(
        "/api/chat", json={"hotel_id": "invalid-hotel", "message": "Hello"}
    )
    assert r_unknown.status_code == 404

    # Valid turn on Hotel A
    r_chat = api_client.post(
        "/api/chat",
        json={
            "hotel_id": "renaissance-tlemcen",
            "message": "Quels sont les horaires du Spa ?",
            "language": "fr",
        },
    )
    assert r_chat.status_code == 200
    sid = r_chat.json()["session_id"]

    # History retrieved cleanly under Hotel A
    r_hist = api_client.get(f"/api/hotels/renaissance-tlemcen/sessions/{sid}")
    assert r_hist.status_code == 200
    assert len(r_hist.json()["messages"]) == 2

    # Attempting to reuse Hotel A's session on Hotel B returns 403
    r_cross = api_client.post(
        "/api/chat",
        json={
            "hotel_id": "azure-bay-demo",
            "message": "Hello",
            "session_id": sid,
        },
    )
    assert r_cross.status_code == 403

    # Clear session cleanly
    r_del = api_client.delete(f"/api/hotels/renaissance-tlemcen/sessions/{sid}")
    assert r_del.status_code == 200
    assert r_del.json()["deleted"] is True


def test_document_endpoints_disabled_by_default(api_client: TestClient) -> None:
    assert api_client.get("/api/hotels/azure-bay-demo/documents").status_code == 403
    assert (
        api_client.post(
            "/api/hotels/azure-bay-demo/documents",
            json={"filename": "note.md", "content": "Hello"},
        ).status_code
        == 403
    )
    assert (
        api_client.delete("/api/hotels/azure-bay-demo/documents/note.md").status_code == 403
    )
    assert api_client.post("/api/hotels/azure-bay-demo/reindex").status_code == 403


def test_document_endpoints_fail_closed_without_admin_token(
    test_settings: Settings,
    cached_embedding_provider,
) -> None:
    cfg = test_settings.model_copy(
        update={"enable_document_management": True, "admin_api_token": None}
    )
    app = create_app(
        settings=cfg,
        embedding_provider=cached_embedding_provider,
        llm_provider=MockLLMProvider(),
    )
    with TestClient(app) as client:
        resp = client.get("/api/hotels/azure-bay-demo/documents")
        assert resp.status_code == 403


def test_document_crud_api_requires_valid_token_and_isolates_hotels(
    test_settings: Settings,
    cached_embedding_provider,
) -> None:
    cfg = test_settings.model_copy(
        update={"enable_document_management": True, "admin_api_token": "test-admin-secret"}
    )
    app = create_app(
        settings=cfg,
        embedding_provider=cached_embedding_provider,
        llm_provider=MockLLMProvider(),
    )
    with TestClient(app) as client:
        # Missing token -> 401
        assert client.get("/api/hotels/azure-bay-demo/documents").status_code == 401

        # Wrong token -> 403
        assert (
            client.get(
                "/api/hotels/azure-bay-demo/documents",
                headers={"X-Admin-Token": "wrong-token"},
            ).status_code
            == 403
        )

        auth_headers = {"X-Admin-Token": "test-admin-secret"}
        bearer_headers = {"Authorization": "Bearer test-admin-secret"}

        r_bad = client.post(
            "/api/hotels/azure-bay-demo/documents",
            headers=auth_headers,
            json={"filename": "../evil.md", "content": "nope"},
        )
        assert r_bad.status_code == 422

        r_add = client.post(
            "/api/hotels/azure-bay-demo/documents",
            headers=auth_headers,
            json={
                "filename": "winter_package.md",
                "content": "# Winter Package\nThermal thalasso stay available in December.",
            },
        )
        assert r_add.status_code == 201
        assert r_add.json()["chunks_indexed"] >= 1

        r_list = client.get(
            "/api/hotels/azure-bay-demo/documents", headers=bearer_headers
        )
        assert r_list.status_code == 200
        sources = {d["source"] for d in r_list.json()["documents"]}
        assert "winter_package.md" in sources

        # Hotel A unaffected
        r_list_a = client.get(
            "/api/hotels/renaissance-tlemcen/documents", headers=auth_headers
        )
        sources_a = {d["source"] for d in r_list_a.json()["documents"]}
        assert "winter_package.md" not in sources_a

        r_del = client.delete(
            "/api/hotels/azure-bay-demo/documents/winter_package.md",
            headers=auth_headers,
        )
        assert r_del.status_code == 200
        assert r_del.json()["chunks_removed"] >= 1

        r_reindex = client.post(
            "/api/hotels/azure-bay-demo/reindex", headers=bearer_headers
        )
        assert r_reindex.status_code == 200
        assert r_reindex.json()["chunks_indexed"] >= 1


def test_chat_rate_limit_enforced(
    test_settings: Settings,
    cached_embedding_provider,
) -> None:
    cfg = test_settings.model_copy(
        update={"chat_rate_limit_requests": 2, "chat_rate_limit_window_seconds": 60}
    )
    app = create_app(
        settings=cfg,
        embedding_provider=cached_embedding_provider,
        llm_provider=MockLLMProvider(),
    )
    with TestClient(app) as client:
        payload = {"hotel_id": "renaissance-tlemcen", "message": "Bonjour"}
        assert client.post("/api/chat", json=payload).status_code == 200
        assert client.post("/api/chat", json=payload).status_code == 200
        limited = client.post("/api/chat", json=payload)
        assert limited.status_code == 429
        assert "retry-after" in {k.lower(): v for k, v in limited.headers.items()}


def test_cors_allows_configured_origin_and_blocks_arbitrary_origin(
    api_client: TestClient,
) -> None:
    allowed = api_client.options(
        "/api/hotels",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    disallowed = api_client.options(
        "/api/hotels",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in disallowed.headers
