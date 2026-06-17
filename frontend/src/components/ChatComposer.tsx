import { useState } from "react";
import { ArrowUpIcon } from "./icons";

interface ChatComposerProps {
  onSend: (text: string) => void;
  floating?: boolean;
  /** Disable input while the agent is streaming a reply. */
  disabled?: boolean;
}

/** The text input. Rendered floating-centered for the empty state,
 *  or docked at the bottom once a conversation has started. */
export default function ChatComposer({ onSend, floating, disabled }: ChatComposerProps) {
  const [value, setValue] = useState("");

  const submit = () => {
    if (disabled) return;
    const text = value.trim();
    if (!text) return;
    onSend(text);
    setValue("");
  };

  return (
    <div
      className={`liquid-glass-strong flex items-end gap-2 rounded-[1.4rem] p-2 transition-opacity ${
        floating ? "w-full max-w-2xl" : "mx-auto w-full max-w-3xl"
      } ${disabled ? "opacity-60" : ""}`}
    >
      <textarea
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            submit();
          }
        }}
        rows={1}
        disabled={disabled}
        placeholder={disabled ? "L'agent répond…" : "Ask anything about your data…"}
        className="relative z-10 max-h-40 flex-1 resize-none bg-transparent px-3 py-2.5 text-sm text-white outline-none placeholder:text-white/45 disabled:cursor-not-allowed"
      />
      <button
        onClick={submit}
        disabled={disabled || !value.trim()}
        className="relative z-10 mb-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white/90 text-black transition hover:bg-white disabled:opacity-30"
        aria-label="Send"
      >
        <ArrowUpIcon />
      </button>
    </div>
  );
}
