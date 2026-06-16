from fastapi.testclient import TestClient


def test_create_and_list_conversation(client: TestClient):
    # Initially empty — paginated envelope.
    resp = client.get("/api/conversations")
    assert resp.status_code == 200
    assert resp.json() == {"items": [], "total": 0, "limit": 25, "offset": 0}

    # Create one.
    resp = client.post("/api/conversations")
    assert resp.status_code == 201
    created = resp.json()
    assert created["title"] == "New conversation"
    conv_id = created["id"]

    # It shows up in the list.
    resp = client.get("/api/conversations")
    assert resp.status_code == 200
    page = resp.json()
    assert page["total"] == 1
    assert len(page["items"]) == 1
    assert page["items"][0]["id"] == conv_id
    # The list view carries metadata only — no messages embedded.
    assert "messages" not in page["items"][0]

    # Delete it.
    resp = client.delete(f"/api/conversations/{conv_id}")
    assert resp.status_code == 204


def test_list_conversations_pagination(client: TestClient, make_conversations):
    rows = make_conversations(30)

    # Default page size is 25, most recent first.
    resp = client.get("/api/conversations")
    page = resp.json()
    assert page["total"] == 30
    assert page["limit"] == 25
    assert page["offset"] == 0
    assert len(page["items"]) == 25
    # Newest (highest index) comes first.
    assert page["items"][0]["id"] == str(rows[-1].id)

    # Second page holds the remaining 5.
    resp = client.get("/api/conversations", params={"limit": 25, "offset": 25})
    page = resp.json()
    assert page["offset"] == 25
    assert len(page["items"]) == 5
    assert page["items"][-1]["id"] == str(rows[0].id)


def test_list_conversations_rejects_bad_params(client: TestClient):
    assert client.get("/api/conversations", params={"limit": 0}).status_code == 422
    assert client.get("/api/conversations", params={"limit": 101}).status_code == 422
    assert client.get("/api/conversations", params={"offset": -1}).status_code == 422
