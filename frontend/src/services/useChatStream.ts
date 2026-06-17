import { useCallback, useRef, useState } from "react";
import type { Artifact, ChatEvent, Message } from "../types";
import { streamMessage } from "./api";

/**
 * A single step in the agent's process timeline, derived from the event stream.
 * `kind` drives the icon/label; `detail` holds the SQL, reasoning text, or a
 * short description; `done` flips once the matching tool result arrives.
 */
export interface AgentStep {
  id: string;
  kind: "reasoning" | "sql" | "visualize" | "tool";
  label: string;
  detail?: string;
  done: boolean;
}

export interface StreamingFigure {
  title: string;
  figureJson: string;
}

/** A generated table artifact, downloadable as CSV (persisted messages only). */
export interface StreamingTable {
  artifactId: string;
  title: string;
  meta: Record<string, unknown> | null;
}

/** The assistant reply being assembled live from the event stream. */
export interface StreamingReply {
  steps: AgentStep[];
  figures: StreamingFigure[];
  tables: StreamingTable[];
  text: string;
  error?: string;
}

const EMPTY: StreamingReply = { steps: [], figures: [], tables: [], text: "" };

/**
 * Drives one agent run for a conversation, turning the SSE event stream into a
 * live-updating `reply` (timeline steps + figures + final text) plus a
 * `running` flag. `onTitle` fires when a new conversation gets its auto-title;
 * `onDone` fires when the run finishes (so the caller can refetch/replace the
 * optimistic message with the persisted one).
 */
export function useChatStream(opts?: {
  onTitle?: (conversationId: string, title: string) => void;
  onDone?: (conversationId: string) => void | Promise<void>;
}) {
  const [reply, setReply] = useState<StreamingReply>(EMPTY);
  const [running, setRunning] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const send = useCallback(
    async (conversationId: string, message: string) => {
      setReply(EMPTY);
      setRunning(true);
      const controller = new AbortController();
      abortRef.current = controller;

      let sawError = false;
      const apply = (event: ChatEvent) => {
        if (event.type === "error") sawError = true;
        setReply((prev) => reduce(prev, event));
        if (event.type === "title") opts?.onTitle?.(conversationId, event.value);
      };

      try {
        await streamMessage(conversationId, message, apply, controller.signal);
        if (!sawError) {
          // Let the caller swap in the persisted messages BEFORE we tear down
          // the live bubble, so the reply never flashes away between the two.
          await opts?.onDone?.(conversationId);
        }
      } catch (err) {
        sawError = true;
        if (!controller.signal.aborted) {
          setReply((prev) => ({ ...prev, error: String(err) }));
        }
      } finally {
        abortRef.current = null;
        setRunning(false);
        // On error keep the bubble (it shows the error); otherwise the
        // persisted messages now own the content, so clear the live reply.
        if (!sawError) setReply(EMPTY);
      }
    },
    [opts],
  );

  const cancel = useCallback(() => {
    abortRef.current?.abort();
    setRunning(false);
  }, []);

  return { reply, running, send, cancel };
}

/**
 * Fold one event into the accumulating reply. PURE: it derives everything from
 * `prev` (no external refs), so it stays correct even when React invokes the
 * state updater more than once (StrictMode).
 */
function reduce(prev: StreamingReply, event: ChatEvent): StreamingReply {
  // Mark every step done — used when a new action starts or the model moves on
  // to producing text/artifacts, which means prior steps have completed.
  const closeAll = (steps: AgentStep[]): AgentStep[] =>
    steps.map((s) => (s.done ? s : { ...s, done: true }));

  const withNewStep = (step: Omit<AgentStep, "id">): AgentStep[] => {
    const closed = closeAll(prev.steps);
    return [...closed, { ...step, id: `${prev.steps.length}-${step.kind}` }];
  };

  switch (event.type) {
    case "reasoning": {
      const last = prev.steps[prev.steps.length - 1];
      // Keep appending to an in-progress reasoning step; otherwise open one
      // (closing any earlier steps first).
      if (last && last.kind === "reasoning" && !last.done) {
        const steps = [...prev.steps];
        steps[steps.length - 1] = { ...last, detail: (last.detail ?? "") + event.delta };
        return { ...prev, steps };
      }
      return {
        ...prev,
        steps: withNewStep({
          kind: "reasoning",
          label: "Réflexion",
          detail: event.delta,
          done: false,
        }),
      };
    }
    case "tool_call": {
      if (event.tool === "query_data") {
        return {
          ...prev,
          steps: withNewStep({
            kind: "sql",
            label: "Requête SQL",
            detail: String(event.args.sql ?? ""),
            done: false,
          }),
        };
      }
      if (event.tool === "visualize") {
        const rt = String(event.args.result_type ?? "");
        return {
          ...prev,
          steps: withNewStep({
            kind: "visualize",
            label: rt === "table" ? "Génération du tableau" : "Génération du graphe",
            detail: String(event.args.title ?? ""),
            done: false,
          }),
        };
      }
      return { ...prev, steps: withNewStep({ kind: "tool", label: event.tool, done: false }) };
    }
    case "tool_result":
      // The tool finished — close the open step(s).
      return { ...prev, steps: closeAll(prev.steps) };
    case "artifact": {
      // An artifact means its producing step is done too.
      const steps = closeAll(prev.steps);
      if (event.kind === "figure" && event.figure_json) {
        return {
          ...prev,
          steps,
          figures: [...prev.figures, { title: event.title, figureJson: event.figure_json }],
        };
      }
      return { ...prev, steps };
    }
    case "text":
      // First answer token: the process is over — close any lingering steps.
      return { ...prev, steps: closeAll(prev.steps), text: prev.text + event.delta };
    case "error":
      return { ...prev, steps: closeAll(prev.steps), error: event.message };
    case "title":
    case "done":
      return prev;
    default:
      return prev;
  }
}

/**
 * Rebuild the timeline + figures + tables for a PERSISTED assistant message
 * from its stored artifacts, so reloaded conversations render like live ones.
 * Artifacts are ordered by `position`.
 */
export function replyFromArtifacts(message: Message): StreamingReply {
  const artifacts: Artifact[] = [...(message.artifacts ?? [])].sort(
    (a, b) => a.position - b.position,
  );
  const steps: AgentStep[] = [];
  const figures: StreamingFigure[] = [];
  const tables: StreamingTable[] = [];

  for (const a of artifacts) {
    const title = (a.meta?.title as string) ?? "";
    switch (a.kind) {
      case "thinking":
        steps.push({
          id: a.id,
          kind: "reasoning",
          label: "Réflexion",
          detail: a.content ?? "",
          done: true,
        });
        break;
      case "sql":
        steps.push({
          id: a.id,
          kind: "sql",
          label: "Requête SQL",
          detail: a.content ?? "",
          done: true,
        });
        break;
      case "figure":
        steps.push({
          id: a.id,
          kind: "visualize",
          label: "Génération du graphe",
          detail: title,
          done: true,
        });
        if (a.figure_json) figures.push({ title, figureJson: a.figure_json });
        break;
      case "table":
        steps.push({
          id: a.id,
          kind: "visualize",
          label: "Génération du tableau",
          detail: title,
          done: true,
        });
        tables.push({ artifactId: a.id, title, meta: a.meta });
        break;
      default:
        break;
    }
  }

  return { steps, figures, tables, text: message.content };
}
