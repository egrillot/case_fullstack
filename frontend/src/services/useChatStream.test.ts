import { describe, expect, it } from "vitest";
import type { Message } from "../types";
import { replyFromArtifacts } from "./useChatStream";

function msg(artifacts: Message["artifacts"]): Message {
  return {
    id: "m1",
    role: "assistant",
    content: "Final answer.",
    created_at: "2026-01-01T00:00:00Z",
    artifacts,
  };
}

describe("replyFromArtifacts", () => {
  it("rebuilds steps, figures and tables in position order", () => {
    const reply = replyFromArtifacts(
      msg([
        { id: "a", kind: "thinking", position: 0, content: "plan", figure_json: null, csv_file_id: null, meta: null },
        { id: "b", kind: "sql", position: 1, content: "SELECT 1", figure_json: null, csv_file_id: null, meta: null },
        { id: "c", kind: "figure", position: 2, content: null, figure_json: '{"data":[],"layout":{}}', csv_file_id: null, meta: { title: "Chart" } },
        { id: "d", kind: "table", position: 3, content: null, figure_json: null, csv_file_id: "csv1", meta: { title: "export" } },
      ]),
    );

    expect(reply.steps.map((s) => s.kind)).toEqual([
      "reasoning",
      "sql",
      "visualize",
      "visualize",
    ]);
    expect(reply.steps.every((s) => s.done)).toBe(true);
    expect(reply.steps[1].detail).toBe("SELECT 1");

    expect(reply.figures).toHaveLength(1);
    expect(reply.figures[0].title).toBe("Chart");

    expect(reply.tables).toHaveLength(1);
    expect(reply.tables[0].artifactId).toBe("d");

    expect(reply.text).toBe("Final answer.");
  });

  it("sorts artifacts by position even if given out of order", () => {
    const reply = replyFromArtifacts(
      msg([
        { id: "b", kind: "sql", position: 1, content: "B", figure_json: null, csv_file_id: null, meta: null },
        { id: "a", kind: "thinking", position: 0, content: "A", figure_json: null, csv_file_id: null, meta: null },
      ]),
    );
    expect(reply.steps.map((s) => s.detail)).toEqual(["A", "B"]);
  });

  it("handles a message with no artifacts", () => {
    const reply = replyFromArtifacts(msg([]));
    expect(reply.steps).toEqual([]);
    expect(reply.figures).toEqual([]);
    expect(reply.text).toBe("Final answer.");
  });
});
