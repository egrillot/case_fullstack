from fastapi.testclient import TestClient


def test_list_messages_empty(client: TestClient, make_conversations):
    conv = make_conversations(1)[0]
    resp = client.get(f"/api/conversations/{conv.id}/messages")
    assert resp.status_code == 200
    assert resp.json() == {"items": [], "total": 0, "limit": 10, "offset": 0}


def test_list_messages_pagination_recent_first(
    client: TestClient, make_conversations, make_messages
):
    conv = make_conversations(1)[0]
    rows = make_messages(conv.id, 25)  # oldest first

    # Default page size is 10, most recent first.
    resp = client.get(f"/api/conversations/{conv.id}/messages")
    page = resp.json()
    assert page["total"] == 25
    assert page["limit"] == 10
    assert len(page["items"]) == 10
    # Newest message (last created) comes first.
    assert page["items"][0]["id"] == str(rows[-1].id)
    assert page["items"][-1]["id"] == str(rows[-10].id)

    # Walk further back in history.
    resp = client.get(
        f"/api/conversations/{conv.id}/messages", params={"limit": 10, "offset": 20}
    )
    page = resp.json()
    assert page["offset"] == 20
    assert len(page["items"]) == 5
    # The very last page reaches the oldest message.
    assert page["items"][-1]["id"] == str(rows[0].id)


def test_list_messages_unknown_conversation_404(client: TestClient):
    resp = client.get("/api/conversations/00000000-0000-0000-0000-000000000000/messages")
    assert resp.status_code == 404


def test_list_messages_rejects_bad_params(client: TestClient, make_conversations):
    conv = make_conversations(1)[0]
    base = f"/api/conversations/{conv.id}/messages"
    assert client.get(base, params={"limit": 0}).status_code == 422
    assert client.get(base, params={"limit": 101}).status_code == 422
    assert client.get(base, params={"offset": -1}).status_code == 422
