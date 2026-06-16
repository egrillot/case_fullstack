from fastapi.testclient import TestClient


def test_list_csv_empty(client: TestClient):
    resp = client.get("/api/csv")
    assert resp.status_code == 200
    assert resp.json() == {"items": [], "total": 0, "limit": 25, "offset": 0}


def test_list_csv_metadata_only(client: TestClient, make_csv_files):
    make_csv_files(1)
    resp = client.get("/api/csv")
    item = resp.json()["items"][0]
    # Display metadata is present...
    assert set(item) == {
        "id",
        "filename",
        "source",
        "size_bytes",
        "row_count",
        "column_count",
        "uploaded_at",
    }
    # ...and the internal storage key is never exposed.
    assert "s3_key" not in item


def test_list_csv_pagination_recent_first(client: TestClient, make_csv_files):
    rows = make_csv_files(30)  # oldest first

    resp = client.get("/api/csv")
    page = resp.json()
    assert page["total"] == 30
    assert page["limit"] == 25
    assert len(page["items"]) == 25
    # Most recently uploaded comes first.
    assert page["items"][0]["id"] == str(rows[-1].id)

    resp = client.get("/api/csv", params={"limit": 25, "offset": 25})
    page = resp.json()
    assert page["offset"] == 25
    assert len(page["items"]) == 5
    assert page["items"][-1]["id"] == str(rows[0].id)


def test_list_csv_rejects_bad_params(client: TestClient):
    assert client.get("/api/csv", params={"limit": 0}).status_code == 422
    assert client.get("/api/csv", params={"limit": 101}).status_code == 422
    assert client.get("/api/csv", params={"offset": -1}).status_code == 422


def test_upload_csv_stores_and_persists(client: TestClient, mock_storage):
    body = b"a,b,c\n1,2,3\n4,5,6\n"
    resp = client.post(
        "/api/csv", files=[("files", ("data.csv", body, "text/csv"))]
    )
    assert resp.status_code == 201
    # The endpoint always returns a list, even for a single file.
    items = resp.json()
    assert isinstance(items, list) and len(items) == 1
    created = items[0]
    assert created["filename"] == "data.csv"
    assert created["size_bytes"] == len(body)
    # Row/column counts are parsed from the CSV (2 data rows, 3 columns).
    assert created["row_count"] == 2
    assert created["column_count"] == 3
    assert "s3_key" not in created  # never exposed

    # The bytes really landed in (mocked) storage.
    assert list(mock_storage.values()) == [body]

    # And it now shows up in the list.
    page = client.get("/api/csv").json()
    assert page["total"] == 1
    assert page["items"][0]["id"] == created["id"]


def test_upload_multiple_csv(client: TestClient, mock_storage):
    a = b"a,b\n1,2\n"
    b = b"x,y,z\n1,2,3\n4,5,6\n"
    resp = client.post(
        "/api/csv",
        files=[
            ("files", ("one.csv", a, "text/csv")),
            ("files", ("two.csv", b, "text/csv")),
        ],
    )
    assert resp.status_code == 201
    items = resp.json()
    assert [i["filename"] for i in items] == ["one.csv", "two.csv"]
    assert sorted(mock_storage.values()) == sorted([a, b])

    page = client.get("/api/csv").json()
    assert page["total"] == 2


def test_upload_rejects_non_csv(client: TestClient, mock_storage):
    resp = client.post(
        "/api/csv", files=[("files", ("notes.txt", b"hello", "text/plain"))]
    )
    assert resp.status_code == 400
    assert mock_storage == {}  # nothing stored


def test_upload_rejects_batch_with_one_bad_file(client: TestClient, mock_storage):
    # A single invalid file rejects the whole batch — no partial state.
    resp = client.post(
        "/api/csv",
        files=[
            ("files", ("good.csv", b"a,b\n1,2\n", "text/csv")),
            ("files", ("notes.txt", b"hello", "text/plain")),
        ],
    )
    assert resp.status_code == 400
    assert client.get("/api/csv").json()["total"] == 0


def test_upload_rejects_empty_file(client: TestClient, mock_storage):
    resp = client.post(
        "/api/csv", files=[("files", ("empty.csv", b"   \n", "text/csv"))]
    )
    assert resp.status_code == 400
    assert mock_storage == {}


def test_upload_unparsable_csv_still_succeeds(client: TestClient, mock_storage):
    # Row/column counting is best-effort: even content pandas can't turn into a
    # proper table must not fail the upload — the bytes are still stored.
    body = b'"unterminated quote, no newline'
    resp = client.post(
        "/api/csv", files=[("files", ("weird.csv", body, "text/csv"))]
    )
    assert resp.status_code == 201
    created = resp.json()[0]
    assert created["row_count"] is None
    assert created["column_count"] is None
    assert list(mock_storage.values()) == [body]
