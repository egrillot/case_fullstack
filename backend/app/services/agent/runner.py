"""Run the agent and stream structured events.

Uses pydantic-ai's `agent.iter()` to walk the run graph node by node so we can
surface what the agent is doing in real time:

- text deltas, split into `reasoning` (inside <thinking>) and `text` (the answer)
- `tool_call` when query_data / visualize is invoked (carries the SQL or viz code)
- `tool_result` when a tool returns
- `artifact` when the visualize tool produced a figure or table

The agent itself (prompt, tools, model) is untouched — this is pure observation.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence

from pydantic_ai import Agent
from pydantic_ai.messages import (
    FunctionToolCallEvent,
    FunctionToolResultEvent,
    ModelMessage,
    PartDeltaEvent,
    PartStartEvent,
    TextPart,
    TextPartDelta,
    ThinkingPart,
    ThinkingPartDelta,
    ToolCallPart,
)

from app.services.agent.context import AgentContext, Artifact
from app.services.agent.events import (
    Event,
    reasoning,
    text,
    tool_call,
    tool_result,
)


class _ThinkingSplitter:
    """Split a stream of text deltas into `reasoning` vs `text` events.

    The system prompt wraps reasoning in <thinking>...</thinking>. We track
    whether we're inside such a block across deltas (tags can land on chunk
    boundaries) and tag each piece accordingly so the frontend can render the
    reasoning trace separately from the final answer.
    """

    OPEN = "<thinking>"
    CLOSE = "</thinking>"

    def __init__(self) -> None:
        self._buf = ""
        self._inside = False

    def feed(self, delta: str) -> list[Event]:
        self._buf += delta
        out: list[Event] = []
        # Process the buffer up to the point where a partial tag might still be
        # forming at the tail, so we never split a tag across two emissions.
        while self._buf:
            tag = self.CLOSE if self._inside else self.OPEN
            idx = self._buf.find(tag)
            if idx == -1:
                # No full tag. Hold back a tail that could be a partial tag.
                keep = self._partial_tail_len(self._buf, tag)
                emit, self._buf = self._buf[: len(self._buf) - keep], self._buf[len(self._buf) - keep :]
                if emit:
                    out.append(reasoning(emit) if self._inside else text(emit))
                break
            # Emit everything before the tag, then flip state and drop the tag.
            emit = self._buf[:idx]
            if emit:
                out.append(reasoning(emit) if self._inside else text(emit))
            self._buf = self._buf[idx + len(tag) :]
            self._inside = not self._inside
        return out

    def flush(self) -> list[Event]:
        out: list[Event] = []
        if self._buf:
            out.append(reasoning(self._buf) if self._inside else text(self._buf))
            self._buf = ""
        return out

    @staticmethod
    def _partial_tail_len(buf: str, tag: str) -> int:
        """Length of the longest suffix of `buf` that is a prefix of `tag`."""
        for k in range(min(len(tag) - 1, len(buf)), 0, -1):
            if buf.endswith(tag[:k]):
                return k
        return 0


async def stream_run(
    agent: Agent[AgentContext],
    prompt: str,
    deps: AgentContext,
    message_history: Sequence[ModelMessage] | None = None,
) -> AsyncIterator[Event]:
    """Run the agent on `prompt`, yielding structured events as it progresses.

    The caller owns persistence: drain `deps.artifacts` / read the final output
    from the events. This generator does not touch the database.
    """
    splitter = _ThinkingSplitter()
    emitted_artifacts = 0

    def drain_artifacts() -> list[Event]:
        nonlocal emitted_artifacts
        events: list[Event] = []
        new: list[Artifact] = deps.artifacts[emitted_artifacts:]
        for art in new:
            event: Event = {"type": "artifact", "kind": art.kind, "title": art.title}
            # Figures carry their Plotly JSON inline so the front renders them
            # immediately; tables are downloaded on demand (payload omitted).
            if art.kind == "figure":
                event["figure_json"] = art.payload
            events.append(event)
        emitted_artifacts += len(new)
        return events

    async with agent.iter(prompt, deps=deps, message_history=message_history) as run:
        async for node in run:
            if Agent.is_model_request_node(node):
                # Stream the model's response: text/thinking deltas + tool calls.
                async with node.stream(run.ctx) as stream:
                    async for event in stream:
                        if isinstance(event, PartStartEvent):
                            part = event.part
                            if isinstance(part, (TextPart, ThinkingPart)) and part.content:
                                is_think = isinstance(part, ThinkingPart)
                                for ev in (
                                    [reasoning(part.content)] if is_think
                                    else splitter.feed(part.content)
                                ):
                                    yield ev
                        elif isinstance(event, PartDeltaEvent):
                            delta = event.delta
                            if isinstance(delta, TextPartDelta) and delta.content_delta:
                                for ev in splitter.feed(delta.content_delta):
                                    yield ev
                            elif isinstance(delta, ThinkingPartDelta) and delta.content_delta:
                                yield reasoning(delta.content_delta)
                for ev in splitter.flush():
                    yield ev

            elif Agent.is_call_tools_node(node):
                # Stream tool invocations and their results.
                async with node.stream(run.ctx) as stream:
                    async for event in stream:
                        if isinstance(event, FunctionToolCallEvent):
                            call: ToolCallPart = event.part
                            args = call.args_as_dict() if hasattr(call, "args_as_dict") else {}
                            yield tool_call(call.tool_name, args)
                        elif isinstance(event, FunctionToolResultEvent):
                            result_part = event.part
                            content = getattr(result_part, "content", "")
                            tool_name = getattr(result_part, "tool_name", "") or ""
                            yield tool_result(tool_name, str(content))
                            # A tool may have produced an artifact (visualize).
                            for ev in drain_artifacts():
                                yield ev

    # Final safety drain in case artifacts arrived after the last result event.
    for ev in drain_artifacts():
        yield ev
