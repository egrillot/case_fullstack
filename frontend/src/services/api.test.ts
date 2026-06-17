import { afterEach, describe, expect, it, vi } from "vitest";
import type { ChatEvent } from "../types";
import { streamMessage } from "./api";

/** Build a Response whose body streams the given chunks of text. */
function sseResponse(chunks: string[]): Response {
  const encoder = new TextEncoder();
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const c of chunks) controller.enqueue(encoder.encode(c));
      controller.close();
    },
  });
  return new Response(body, {
    status: 200,
    headers: { "Content-Type": "text/event-stream" },
  });
}

afterEach(() => vi.restoreAllMocks());

describe("streamMessage", () => {
  it("parses SSE frames into events, even when split across chunks", async () => {
    const frames = [
      'event: reasoning\ndata: {"type":"reasoning","delta":"think"}\n\n',
      'event: tool_call\ndata: {"type":"tool_call","tool":"query_data","args":{"sql":"SELECT 1"}}\n\n',
      'event: text\ndata: {"type":"text","delta":"Hello"}\n\n',
      'event: done\ndata: {"type":"done"}\n\n',
    ];
    // Split mid-frame to exercise the buffer reassembly.
    const joined = frames.join("");
    const chunks = [joined.slice(0, 30), joined.slice(30, 90), joined.slice(90)];

    vi.spyOn(globalThis, "fetch").mockResolvedValue(sseResponse(chunks));

    const events: ChatEvent[] = [];
    await streamMessage("conv1", "hi", (e) => events.push(e));

    expect(events.map((e) => e.type)).toEqual([
      "reasoning",
      "tool_call",
      "text",
      "done",
    ]);
    const toolCall = events[1];
    expect(toolCall.type === "tool_call" && toolCall.args.sql).toBe("SELECT 1");
  });

  it("throws on a non-OK response", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(null, { status: 404 }),
    );
    await expect(streamMessage("conv1", "hi", () => {})).rejects.toThrow();
  });
});
