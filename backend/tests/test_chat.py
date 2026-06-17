"""Chat streaming endpoint: agent mocked with a scripted FunctionModel.

Covers the structured SSE stream, persistence (user + assistant + artifacts +
generated CsvFile), figure inlining when reloading messages, and CSV download.
"""

import json

import pytest
from fastapi.testclient import TestClient
from pydantic_ai import Agent
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, FunctionModel

from app.services import chat
from app.services.agent.context import AgentContext
from app.services.agent.tools.query_data import query_data
from app.services.agent.tools.visualize import visualize


def _scripted_agent():
    """An agent whose model: reasons, queries, visualizes, then answers."""
    calls = {"n": 0}

    async def stream_fn(messages, info: AgentInfo):
        calls["n"] += 1
        if calls["n"] == 1:
            yield "<thinking>plan the query</thinking>"
            yield {
                0: DeltaToolCall(
                    name="query_data",
                    json_args=json.dumps(
                        {
                            "sql": "SELECT region, SUM(sales) AS s FROM sales GROUP BY region",
                            "description": "totals",
                        }
                    ),
                )
            }
        elif calls["n"] == 2:
            yield {
                0: DeltaToolCall(
                    name="visualize",
                    json_args=json.dumps(
                        {
                            "code": "fig = px.bar(df, x='region', y='s')",
                            "title": "Sales by region",
                            "result_type": "figure",
                            "description": "bar",
                        }
                    ),
                )
            }
        else:
            yield "Sales are highest "
            yield "in the West region."

    agent: Agent[AgentContext] = Agent(
        FunctionModel(stream_function=stream_fn), deps_type=AgentContext
    )
    agent.tool(query_data)
    agent.tool(visualize)
    return agent


@pytest.fixture
def mock_agent(monkeypatch):
    """Patch the chat service to use the scripted agent + a fixed title.

    Also stubs dataset loading so no S3/DB CSVs are needed: a tiny in-memory
    `sales` table is enough for the scripted SQL.
    """
    import pandas as pd

    agent = _scripted_agent()
    monkeypatch.setattr(chat, "create_agent", lambda dataset_info: agent)

    async def _fake_title(first_message: str) -> str:
        return "Sales by region"

    monkeypatch.setattr(chat, "generate_title", _fake_title)

    async def _fake_ctx() -> AgentContext:
        df = pd.DataFrame({"region": ["North", "South", "West"], "sales": [100, 200, 300]})
        return AgentContext(datasets={"sales": df}, dataset_info="- sales")

    monkeypatch.setattr(chat, "_load_dataset_context", _fake_ctx)


def _parse_sse(text: str) -> list[dict]:
    """Parse an SSE response body into a list of event dicts."""
    events = []
    for block in text.strip().split("\n\n"):
        for line in block.splitlines():
            if line.startswith("data: "):
                events.append(json.loads(line[len("data: ") :]))
    return events


def _post_message(client: TestClient, conversation_id, message: str) -> list[dict]:
    with client.stream(
        "POST", f"/api/conversations/{conversation_id}/messages", json={"message": message}
    ) as resp:
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        return _parse_sse("".join(resp.iter_text()))


def test_stream_emits_structured_events(
    client: TestClient, make_conversations, mock_agent, mock_storage
):
    conv = make_conversations(1)[0]
    events = _post_message(client, conv.id, "sales by region bar chart")

    kinds = [e["type"] for e in events]
    assert "reasoning" in kinds
    assert "tool_call" in kinds
    assert "artifact" in kinds
    assert "text" in kinds
    assert kinds[-1] == "done"

    # The SQL is surfaced on the query_data tool call.
    sql_calls = [e for e in events if e["type"] == "tool_call" and e["tool"] == "query_data"]
    assert sql_calls and "GROUP BY region" in sql_calls[0]["args"]["sql"]

    # The figure artifact carries its Plotly JSON inline for live rendering.
    figs = [e for e in events if e["type"] == "artifact" and e["kind"] == "figure"]
    assert figs and json.loads(figs[0]["figure_json"]).get("data")

    # The final answer streamed as text deltas.
    answer = "".join(e["delta"] for e in events if e["type"] == "text")
    assert "West region" in answer


def test_new_conversation_gets_title(
    client: TestClient, make_conversations, mock_agent, mock_storage
):
    conv = make_conversations(1)[0]  # no messages yet => "new"
    events = _post_message(client, conv.id, "sales by region")

    title_events = [e for e in events if e["type"] == "title"]
    assert title_events and title_events[0]["value"] == "Sales by region"

    # And it's persisted on the conversation.
    detail = client.get(f"/api/conversations/{conv.id}").json()
    assert detail["title"] == "Sales by region"


def test_messages_persisted_with_artifacts_and_figure_inlined(
    client: TestClient, make_conversations, mock_agent, mock_storage
):
    conv = make_conversations(1)[0]
    _post_message(client, conv.id, "sales by region bar chart")

    page = client.get(f"/api/conversations/{conv.id}/messages").json()
    roles = [m["role"] for m in page["items"]]
    assert "user" in roles and "assistant" in roles

    assistant = next(m for m in page["items"] if m["role"] == "assistant")
    assert assistant["content"]  # final answer persisted
    figs = [a for a in assistant["artifacts"] if a["kind"] == "figure"]
    # Figure JSON is inlined on reload (no per-figure request needed).
    assert figs and figs[0]["figure_json"] and json.loads(figs[0]["figure_json"])["data"]


def test_full_process_timeline_persisted_in_order(
    client: TestClient, make_conversations, mock_agent, mock_storage
):
    """The whole agent process — not just the figure — is persisted in order.

    The scripted agent reasons, runs SQL, gets a result, then draws a figure;
    all four steps must survive a reload so the UI timeline is reconstructable.
    """
    conv = make_conversations(1)[0]
    _post_message(client, conv.id, "sales by region bar chart")

    page = client.get(f"/api/conversations/{conv.id}/messages").json()
    assistant = next(m for m in page["items"] if m["role"] == "assistant")
    artifacts = sorted(assistant["artifacts"], key=lambda a: a["position"])

    kinds = [a["kind"] for a in artifacts]
    assert kinds == ["thinking", "sql", "query_result", "figure"]

    # positions are contiguous and ordered
    assert [a["position"] for a in artifacts] == [0, 1, 2, 3]

    # light payloads are inline in `content`
    sql = next(a for a in artifacts if a["kind"] == "sql")
    assert "GROUP BY region" in sql["content"]
    thinking = next(a for a in artifacts if a["kind"] == "thinking")
    assert thinking["content"] and "plan the query" in thinking["content"]
    # reasoning text is stored WITHOUT the <thinking> tags
    assert "<thinking>" not in thinking["content"]


def _table_agent():
    """An agent that queries then emits a `table` artifact (generated CSV)."""
    calls = {"n": 0}

    async def stream_fn(messages, info: AgentInfo):
        calls["n"] += 1
        if calls["n"] == 1:
            yield {
                0: DeltaToolCall(
                    name="query_data",
                    json_args=json.dumps(
                        {"sql": "SELECT * FROM sales", "description": "all"}
                    ),
                )
            }
        elif calls["n"] == 2:
            yield {
                0: DeltaToolCall(
                    name="visualize",
                    json_args=json.dumps(
                        {
                            "code": "result = df",
                            "title": "sales_export",
                            "result_type": "table",
                            "description": "export",
                        }
                    ),
                )
            }
        else:
            yield "Here is the table."

    import pandas as pd  # noqa: F401  (kept symmetric with mock_agent)

    agent: Agent[AgentContext] = Agent(
        FunctionModel(stream_function=stream_fn), deps_type=AgentContext
    )
    agent.tool(query_data)
    agent.tool(visualize)
    return agent


def test_generated_table_creates_csv_and_downloads(
    client: TestClient, make_conversations, monkeypatch, mock_storage
):
    import pandas as pd

    monkeypatch.setattr(chat, "create_agent", lambda dataset_info: _table_agent())

    async def _fake_title(_):
        return "Export"

    monkeypatch.setattr(chat, "generate_title", _fake_title)

    async def _fake_ctx():
        df = pd.DataFrame({"region": ["North", "West"], "sales": [100, 300]})
        return AgentContext(datasets={"sales": df}, dataset_info="- sales")

    monkeypatch.setattr(chat, "_load_dataset_context", _fake_ctx)

    conv = make_conversations(1)[0]
    events = _post_message(client, conv.id, "export sales as csv")

    tables = [e for e in events if e["type"] == "artifact" and e["kind"] == "table"]
    assert tables, "expected a table artifact"

    # The generated table is persisted as an artifact AND a generated CsvFile,
    # and shows up in the CSV listing tagged source=generated.
    csvs = client.get("/api/csv").json()["items"]
    generated = [c for c in csvs if c["source"] == "generated"]
    assert generated, "generated table should create a CsvFile"

    # The table artifact is downloadable as CSV.
    page = client.get(f"/api/conversations/{conv.id}/messages").json()
    assistant = next(m for m in page["items"] if m["role"] == "assistant")
    art = next(a for a in assistant["artifacts"] if a["kind"] == "table")
    dl = client.get(f"/api/artifacts/{art['id']}/download")
    assert dl.status_code == 200
    assert dl.headers["content-type"].startswith("text/csv")
    assert "region" in dl.text  # CSV header present


def test_download_non_table_artifact_404(
    client: TestClient, make_conversations, mock_agent, mock_storage
):
    conv = make_conversations(1)[0]
    _post_message(client, conv.id, "sales by region bar chart")
    page = client.get(f"/api/conversations/{conv.id}/messages").json()
    assistant = next(m for m in page["items"] if m["role"] == "assistant")
    fig = next(a for a in assistant["artifacts"] if a["kind"] == "figure")
    # Figures are inlined, not downloadable via the CSV route.
    resp = client.get(f"/api/artifacts/{fig['id']}/download")
    assert resp.status_code == 404


def test_unknown_conversation_404(client: TestClient, mock_agent, mock_storage):
    resp = client.post(
        "/api/conversations/00000000-0000-0000-0000-000000000000/messages",
        json={"message": "hi"},
    )
    assert resp.status_code == 404


def test_empty_message_rejected(client: TestClient, make_conversations, mock_agent):
    conv = make_conversations(1)[0]
    resp = client.post(f"/api/conversations/{conv.id}/messages", json={"message": "   "})
    assert resp.status_code == 400
