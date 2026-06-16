"""Structured events streamed from an agent run to the frontend.

The runner ([runner.py]) yields these as plain dicts; the API layer serializes
them as Server-Sent Events. Keeping the shapes here gives the frontend a single
contract to render against (reasoning, SQL, tool results, charts, tables, the
final answer).
"""

from __future__ import annotations

from typing import Any, Literal, TypedDict

# Event type discriminator sent as the SSE `event:` field and the `type` key.
EventType = Literal[
    "reasoning",      # delta of the agent's <thinking> reasoning
    "text",           # delta of the final answer text
    "tool_call",      # the agent invoked a tool (query_data / visualize)
    "tool_result",    # a tool returned (summary string)
    "artifact",       # a figure or table was produced
    "title",          # an auto-generated conversation title (new conversations)
    "done",           # the run finished cleanly
    "error",          # the run failed
]


class Event(TypedDict, total=False):
    type: EventType
    # reasoning / text
    delta: str
    # tool_call
    tool: str
    args: dict[str, Any]
    # tool_result
    summary: str
    # artifact
    kind: str          # "figure" | "table"
    title: str
    figure_json: str   # Plotly JSON, inlined for figures (live rendering)
    artifact_id: str   # MessageArtifact id (set once persisted)
    csv_file_id: str   # for generated tables
    # title
    value: str
    # error
    message: str


def reasoning(delta: str) -> Event:
    return {"type": "reasoning", "delta": delta}


def text(delta: str) -> Event:
    return {"type": "text", "delta": delta}


def tool_call(tool: str, args: dict[str, Any]) -> Event:
    return {"type": "tool_call", "tool": tool, "args": args}


def tool_result(tool: str, summary: str) -> Event:
    return {"type": "tool_result", "tool": tool, "summary": summary}


def title(value: str) -> Event:
    return {"type": "title", "value": value}


def done() -> Event:
    return {"type": "done"}


def error(message: str) -> Event:
    return {"type": "error", "message": message}


def to_sse(event: Event) -> str:
    """Serialize an event as a Server-Sent Events frame.

    The event type goes in the `event:` field and the full payload (JSON) in
    `data:`, so the frontend can dispatch on either.
    """
    import json

    return f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"
