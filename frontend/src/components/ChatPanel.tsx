import type { Message } from "../types";
import ChatComposer from "./ChatComposer";

interface ChatPanelProps {
  messages: Message[];
  onSend: (text: string) => void;
}

/** Central chat column. Empty state = a floating centered box (OpenAI-style). */
export default function ChatPanel({ messages, onSend }: ChatPanelProps) {
  const isEmpty = messages.length === 0;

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
      <div className="flex-1 overflow-y-auto px-6 py-6">
        <div className="mx-auto w-full max-w-3xl space-y-4">
          {messages.map((m) => (
            <div
              key={m.id}
              className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
            >
              <div
                className={`max-w-[80%] rounded-3xl px-4 py-3 text-sm ${
                  m.role === "user"
                    ? "bg-white/90 text-black shadow-lg shadow-black/20"
                    : "liquid-glass text-white/90"
                }`}
              >
                <span className="relative z-10">{m.content}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
      <div className="px-6 pb-6">
        <ChatComposer onSend={onSend} />
      </div>
    </main>
  );
}
