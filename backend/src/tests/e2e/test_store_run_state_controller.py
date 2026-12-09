"""GET and PUT /source-websites/name/{name}/run-state (Phase 6, slice 6f-2a,
decision 16): each store's collection state, kept by the backend; the
scrapers (a staff account) read and replace it through the API.
"""

RUN_STATE_TYPE = "store_run_states"

BLANK = {
    "last_run": None,
    "last_blocked": None,
    "paused_until": None,
    "failed_on": None,
    "failed_attempts": 0,
    "last_offer_count": None,
    "last_error": None,
}

BLOCKED_TWICE = {
    "last_run": "2026-12-08",
    "last_blocked": "2026-12-08",
    "paused_until": "2026-12-15",
    "failed_on": "2026-12-07",
    "failed_attempts": 2,
    "last_offer_count": 0,
    "last_error": "HTTP 403 on the search page",
}


def _url(name: str) -> str:
    return f"/source-websites/name/{name}/run-state"


def _payload(attributes: dict, resource_type: str = RUN_STATE_TYPE) -> dict:
    return {"data": {"type": resource_type, "attributes": attributes}}


class TestReadRunState:
    def test_a_store_that_never_ran_has_a_blank_state(
        self, client, staff_auth_headers, sample_store
    ):
        response = client.get(_url(sample_store.name), headers=staff_auth_headers)

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["type"] == RUN_STATE_TYPE
        assert data["attributes"] == BLANK

    def test_an_unknown_store_is_404(self, client, staff_auth_headers):
        response = client.get(_url("traca"), headers=staff_auth_headers)

        assert response.status_code == 404

    def test_a_regular_user_cannot_read_it(self, client, auth_headers, sample_store):
        response = client.get(_url(sample_store.name), headers=auth_headers)

        assert response.status_code == 403

    def test_reading_it_needs_a_token(self, client, sample_store):
        response = client.get(_url(sample_store.name))

        assert response.status_code == 401


class TestReplaceRunState:
    def test_a_saved_state_is_read_back(self, client, staff_auth_headers, sample_store):
        put = client.put(
            _url(sample_store.name),
            json=_payload(BLOCKED_TWICE),
            headers=staff_auth_headers,
        )

        assert put.status_code == 200
        assert put.json()["data"]["attributes"] == BLOCKED_TWICE
        got = client.get(_url(sample_store.name), headers=staff_auth_headers)
        assert got.json()["data"]["attributes"] == BLOCKED_TWICE

    def test_saving_replaces_the_whole_state(
        self, client, staff_auth_headers, sample_store
    ):
        client.put(
            _url(sample_store.name),
            json=_payload(BLOCKED_TWICE),
            headers=staff_auth_headers,
        )
        collected = {**BLANK, "last_run": "2026-12-09", "last_offer_count": 42}

        client.put(
            _url(sample_store.name),
            json=_payload(collected),
            headers=staff_auth_headers,
        )

        got = client.get(_url(sample_store.name), headers=staff_auth_headers)
        assert got.json()["data"]["attributes"] == collected

    def test_an_unknown_store_is_404(self, client, staff_auth_headers):
        response = client.put(
            _url("traca"), json=_payload(BLOCKED_TWICE), headers=staff_auth_headers
        )

        assert response.status_code == 404

    def test_a_regular_user_cannot_replace_it(self, client, auth_headers, sample_store):
        response = client.put(
            _url(sample_store.name), json=_payload(BLOCKED_TWICE), headers=auth_headers
        )

        assert response.status_code == 403

    def test_replacing_it_needs_a_token(self, client, sample_store):
        response = client.put(_url(sample_store.name), json=_payload(BLOCKED_TWICE))

        assert response.status_code == 401

    def test_a_wrong_resource_type_is_400(
        self, client, staff_auth_headers, sample_store
    ):
        response = client.put(
            _url(sample_store.name),
            json=_payload(BLOCKED_TWICE, resource_type="source_website"),
            headers=staff_auth_headers,
        )

        assert response.status_code == 400

    def test_negative_failed_attempts_are_422(
        self, client, staff_auth_headers, sample_store
    ):
        response = client.put(
            _url(sample_store.name),
            json=_payload({**BLOCKED_TWICE, "failed_attempts": -1}),
            headers=staff_auth_headers,
        )

        assert response.status_code == 422

    def test_a_negative_offer_count_is_422(
        self, client, staff_auth_headers, sample_store
    ):
        response = client.put(
            _url(sample_store.name),
            json=_payload({**BLOCKED_TWICE, "last_offer_count": -1}),
            headers=staff_auth_headers,
        )

        assert response.status_code == 422

    def test_a_date_that_is_not_a_date_is_422(
        self, client, staff_auth_headers, sample_store
    ):
        response = client.put(
            _url(sample_store.name),
            json=_payload({**BLOCKED_TWICE, "paused_until": "next week"}),
            headers=staff_auth_headers,
        )

        assert response.status_code == 422


class TestDeletingTheStore:
    def test_a_store_with_a_saved_state_can_still_be_deleted(
        self, client, staff_auth_headers, sample_store
    ):
        client.put(
            _url(sample_store.name),
            json=_payload(BLOCKED_TWICE),
            headers=staff_auth_headers,
        )

        response = client.delete(
            f"/source-websites/{sample_store.id}", headers=staff_auth_headers
        )

        assert response.status_code == 204
