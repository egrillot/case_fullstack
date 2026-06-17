import { useLayoutEffect, useRef } from "react";
import type { Message } from "../types";
import type { StreamingReply } from "../services/useChatStream";
import { replyFromArtifacts } from "../services/useChatStream";
import AssistantMessage from "./AssistantMessage";
import ChatComposer from "./ChatComposer";
import LoadMoreButton from "./LoadMoreButton";

interface ChatPanelProps {
  messages: Message[];
  onSend: (text: string) => void;
  loading?: boolean;
  hasMore?: boolean;
  loadingMore?: boolean;
  onLoadMore?: () => void;
  /** The assistant reply currently streaming (rendered as a live bubble). */
  reply?: StreamingReply;
  /** True while a run is in progress — locks the composer. */
  running?: boolean;
}

/** Central chat column. Empty state = a floating centered box (OpenAI-style). */
export default function ChatPanel({
  messages,
  onSend,
  loading = false,
  hasMore = false,
  loadingMore = false,
  onLoadMore,
  reply,
  running = false,
}: ChatPanelProps) {
  // Empty only matters once we're done loading — avoids flashing the empty
  // state while a selected conversation's messages are still in flight.
  const isEmpty = messages.length === 0 && !loading;

  const scrollRef = useRef<HTMLDivElement>(null);
  // The last message id and count from the previous render — used to tell a
  // "new message at the bottom" apart from a "load older at the top".
  const lastIdRef = useRef<string | null>(null);
  const prevCountRef = useRef(0);
  // scrollHeight captured just before an "load older" prepend, so we can keep
  // the user looking at the same message after the older page is inserted.
  const prependAnchorRef = useRef<number | null>(null);

  // Before the DOM paints, decide how to position the scroll:
  //   - older messages prepended  → restore position (no jump to bottom)
  //   - new conversation / sent message → stick to the bottom
  useLayoutEffect(() => {
    const el = scrollRef.current;
    if (!el) return;

    const lastId = messages[messages.length - 1]?.id ?? null;
    const anchor = prependAnchorRef.current;
    const grewAtTop =
      anchor !== null &&
      messages.length > prevCountRef.current &&
      lastId === lastIdRef.current; // bottom unchanged → growth was at the top

    if (grewAtTop) {
      // Keep the previously-visible message in place.
      el.scrollTop += el.scrollHeight - anchor;
    } else {
      // New conversation or a freshly-sent/loaded bottom message → go to bottom.
      el.scrollTop = el.scrollHeight;
    }

    prependAnchorRef.current = null;
    lastIdRef.current = lastId;
    prevCountRef.current = messages.length;
    // Also re-run as the streamed reply grows so the live bubble stays visible.
  }, [messages, reply]);

  const handleLoadMore = () => {
    // Capture the height now so the layout effect can restore the position
    // after the older page is prepended.
    if (scrollRef.current) {
      prependAnchorRef.current = scrollRef.current.scrollHeight;
    }
    onLoadMore?.();
  };

  if (isEmpty) {
    return (
      <main className="flex flex-1 flex-col items-center justify-center px-6">
        <div className="relative flex w-full flex-col items-center">
          <div className="absolute bottom-full mb-8 text-center">
            <h1 className="text-3xl font-semibold tracking-tight text-white drop-shadow-[0_2px_12px_rgba(0,0,0,0.4)]">
              What do you want to explore?
            </h1>
            <p className="mt-2 text-sm text-white/60">
              Ask a question about your uploaded datasets.
            </p>
          </div>
          <ChatComposer onSend={onSend} floating />
        </div>
      </main>
    );
  }

  return (
    <main className="flex flex-1 flex-col">
      <div ref={scrollRef} className="flex-1 overflow-y-auto px-6 py-6">
        <div className="mx-auto w-full max-w-3xl space-y-4">
          {hasMore && onLoadMore && (
            <div className="mx-auto max-w-xs">
              <LoadMoreButton
                onClick={handleLoadMore}
                loading={loadingMore}
                label="Load older messages"
              />
            </div>
          )}
          {messages.map((m) =>
            m.role === "user" ? (
              <div key={m.id} className="flex justify-end">
                <div className="max-w-[80%] rounded-3xl bg-white/90 px-4 py-3 text-sm text-black shadow-lg shadow-black/20">
                  <span className="relative z-10 whitespace-pre-wrap">{m.content}</span>
                </div>
              </div>
            ) : (
              <AssistantMessage key={m.id} reply={replyFromArtifacts(m)} />
            ),
          )}

          {/* The reply being streamed right now, below the persisted history.
              Shown while running, and also once stopped if it still holds
              content not yet absorbed into `messages` (e.g. an error). */}
          {reply && (running || hasLiveContent(reply)) && (
            <AssistantMessage reply={reply} streaming={running} />
          )}
        </div>
      </div>
      <div className="px-6 pb-6">
        <ChatComposer onSend={onSend} disabled={running} />
      </div>
    </main>
  );
}

/** Whether a streaming reply has anything worth rendering as a live bubble. */
function hasLiveContent(reply: StreamingReply): boolean {
  return (
    reply.steps.length > 0 ||
    reply.figures.length > 0 ||
    reply.tables.length > 0 ||
    reply.text.length > 0 ||
    Boolean(reply.error)
  );
}
