import { lazy, Suspense, useState } from "react";
import { artifactDownloadUrl } from "../services/api";
import type { AgentStep, StreamingReply } from "../services/useChatStream";
import Markdown from "./Markdown";
import {
  BrainIcon,
  ChartIcon,
  CheckIcon,
  ChevronIcon,
  DatabaseIcon,
  DownloadIcon,
  SpinnerIcon,
} from "./icons";

// Plotly pulls a big bundle — load it only when a figure actually renders.
const PlotlyFigure = lazy(() => import("./PlotlyFigure"));

interface AssistantMessageProps {
  reply: StreamingReply;
  /** True while this reply is still streaming (drives the live indicators). */
  streaming?: boolean;
}

/**
 * Renders an assistant turn: a collapsible timeline of the agent's process
 * (reasoning, SQL, chart/table generation), the interactive Plotly figures, any
 * downloadable generated tables, and the final answer text.
 */
export default function AssistantMessage({ reply, streaming }: AssistantMessageProps) {
  const { steps, figures, tables, text, error } = reply;
  const hasProcess = steps.length > 0;

  return (
    <div className="flex justify-start">
      <div className="liquid-glass w-full max-w-[85%] rounded-3xl px-4 py-3 text-sm text-white/90">
        <div className="relative z-10 space-y-3">
          {hasProcess && <ProcessTimeline steps={steps} streaming={streaming} />}

          {figures.map((f, i) => (
            <div key={i} className="space-y-1">
              {f.title && <div className="text-xs text-white/60">{f.title}</div>}
              <Suspense
                fallback={
                  <div className="rounded-xl bg-white/5 p-4 text-xs text-white/50">
                    Chargement du graphe…
                  </div>
                }
              >
                <PlotlyFigure figureJson={f.figureJson} />
              </Suspense>
            </div>
          ))}

          {tables.map((t) => (
            <a
              key={t.artifactId}
              href={artifactDownloadUrl(t.artifactId)}
              className="flex items-center gap-2 rounded-xl bg-white/10 px-3 py-2 text-xs text-white/80 transition hover:bg-white/20"
            >
              <DownloadIcon className="shrink-0" />
              <span className="flex-1 truncate">{t.title || "table"}.csv</span>
              {typeof t.meta?.shape === "string" && (
                <span className="text-white/40">{t.meta.shape as string}</span>
              )}
            </a>
          ))}

          {text && <Markdown>{text}</Markdown>}

          {/* While streaming with no text yet, show a soft pulse so the bubble
              never looks empty. */}
          {streaming && !text && !hasProcess && (
            <span className="inline-flex gap-1">
              <Dot /> <Dot /> <Dot />
            </span>
          )}

          {error && (
            <p className="rounded-lg bg-red-500/15 px-3 py-2 text-xs text-red-200">
              {error}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

function ProcessTimeline({
  steps,
  streaming,
}: {
  steps: AgentStep[];
  streaming?: boolean;
}) {
  // Collapsed by default once the run is done; expanded live so the user sees
  // progress as it happens.
  const [open, setOpen] = useState(true);
  const doneCount = steps.filter((s) => s.done).length;

  return (
    <div className="rounded-2xl bg-white/5">
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center gap-2 px-3 py-2 text-xs text-white/60 hover:text-white/80"
      >
        <ChevronIcon className={`transition-transform ${open ? "" : "-rotate-90"}`} />
        <span className="font-medium">
          {streaming ? "L'agent travaille…" : "Étapes du raisonnement"}
        </span>
        <span className="text-white/35">
          {doneCount}/{steps.length}
        </span>
      </button>

      {open && (
        <ol className="space-y-1 px-3 pb-3">
          {steps.map((step) => (
            <StepRow key={step.id} step={step} />
          ))}
        </ol>
      )}
    </div>
  );
}

function StepRow({ step }: { step: AgentStep }) {
  const [open, setOpen] = useState(false);
  const Icon =
    step.kind === "reasoning"
      ? BrainIcon
      : step.kind === "sql"
        ? DatabaseIcon
        : step.kind === "visualize"
          ? ChartIcon
          : ChartIcon;

  const expandable = Boolean(step.detail);

  return (
    <li className="rounded-lg">
      <button
        onClick={() => expandable && setOpen((o) => !o)}
        className={`flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-xs ${
          expandable ? "hover:bg-white/5" : "cursor-default"
        }`}
      >
        <span className="text-white/50">
          {step.done ? <CheckIcon className="text-emerald-300/80" /> : <SpinnerIcon />}
        </span>
        <Icon className="shrink-0 text-white/50" />
        <span className="flex-1 text-white/75">{step.label}</span>
        {expandable && (
          <ChevronIcon
            className={`text-white/30 transition-transform ${open ? "" : "-rotate-90"}`}
          />
        )}
      </button>

      {open && step.detail && (
        <pre className="mx-2 mb-1 overflow-x-auto rounded-lg bg-black/30 px-3 py-2 text-[11px] leading-relaxed text-white/70">
          {step.detail}
        </pre>
      )}
    </li>
  );
}

function Dot() {
  return (
    <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-white/50 [animation-delay:var(--d)]" />
  );
}
