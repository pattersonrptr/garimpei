"""Characterization tests before the HTTP shell moves (Nov 30, 2026).

They pin what the app-wide HTTP setup does today (CORS, the JSON:API error
handlers and the request log), so the shared-infrastructure refactor can
prove it changed nothing. The shell lives in ``src/app/interfaces/http``.
"""

import asyncio
import logging

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from src.app.catalog.http.book_controller import get_book_catalog
from src.app.interfaces.http.middleware.error_handlers import handle_http_exception
from src.main import app

JSONAPI = "application/vnd.api+json"


def preflight(client, origin):
    return client.options(
        "/books/",
        headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
    )


class TestCors:
    @pytest.mark.parametrize(
        "origin",
        ["http://localhost:3000", "http://localhost:5173", "http://localhost"],
    )
    def test_a_known_local_front_end_may_call_the_api(self, client, origin):
        response = preflight(client, origin)

        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin
        assert response.headers["access-control-allow-credentials"] == "true"

    def test_an_unknown_origin_is_refused(self, client):
        response = preflight(client, "http://evil.test")

        assert response.status_code == 400
        assert "access-control-allow-origin" not in response.headers


class TestValidationErrors:
    def test_a_missing_attribute_points_at_it_in_json_api(self, client):
        response = client.post(
            "/auth/register", json={"data": {"type": "users", "attributes": {}}}
        )

        assert response.status_code == 422
        assert response.headers["content-type"] == JSONAPI
        errors = response.json()["errors"]
        assert {e["source"]["pointer"] for e in errors} == {
            "/data/attributes/username",
            "/data/attributes/email",
            "/data/attributes/password",
        }
        assert errors[0]["status"] == "422"
        assert errors[0]["code"] == "VALIDATION_ERROR"
        assert errors[0]["title"] == "Validation error"
        assert errors[0]["detail"] == "Field required (missing)"

    def test_a_bad_query_parameter_points_at_its_location(self, client):
        response = client.get("/books/?limit=abc")

        assert response.status_code == 422
        [error] = response.json()["errors"]
        assert error["source"] == {"pointer": "/query/limit"}


class TestHttpErrors:
    def test_a_plain_http_error_becomes_a_json_api_error(self, client):
        response = client.get("/users/")

        assert response.status_code == 401
        assert response.headers["content-type"] == JSONAPI
        assert response.json() == {
            "errors": [
                {
                    "id": None,
                    "status": "401",
                    "code": "HTTP_ERROR",
                    "title": "HTTP error",
                    "detail": "Not authenticated",
                    "source": None,
                    "meta": None,
                }
            ]
        }

    def test_an_error_already_in_json_api_passes_through(self):
        detail = {"errors": [{"status": "409", "code": "TAKEN"}]}

        response = asyncio.run(
            handle_http_exception(None, HTTPException(status_code=409, detail=detail))
        )

        assert response.status_code == 409
        assert response.media_type == JSONAPI
        assert response.body == b'{"errors":[{"status":"409","code":"TAKEN"}]}'


class TestUnexpectedErrors:
    def test_an_unhandled_exception_is_a_json_api_500(self, client):
        def broken():
            raise RuntimeError("database on fire")

        app.dependency_overrides[get_book_catalog] = broken
        with TestClient(app, raise_server_exceptions=False) as unsafe:
            response = unsafe.get("/books/9788535914849")

        assert response.status_code == 500
        assert response.headers["content-type"] == JSONAPI
        [error] = response.json()["errors"]
        assert error["status"] == "500"
        assert error["code"] == "INTERNAL_ERROR"
        assert error["detail"] == "An unexpected error occurred."
        assert "on fire" not in response.text


class TestRequestLog:
    def test_a_request_and_its_answer_are_logged(self, client, caplog):
        with caplog.at_level(logging.INFO):
            client.get("/books/?limit=abc")

        messages = [(r.levelno, r.getMessage()) for r in caplog.records]
        assert (logging.INFO, "→ Request: GET /books/") in messages
        assert any(
            level == logging.ERROR and msg.startswith("← Response: GET /books/ - 422")
            for level, msg in messages
        )
