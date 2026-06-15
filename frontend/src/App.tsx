import { useEffect, useState } from "react";
import ChatPanel from "./components/ChatPanel";
import CsvManager from "./components/CsvManager";
import GlassBackdrop from "./components/GlassBackdrop";
import { PanelLeftIcon, PanelRightIcon } from "./components/icons";
import Sidebar from "./components/Sidebar";
import { mockConversations, mockCsvFiles } from "./lib/mock";
import type { Message } from "./types";

/**
 * Single-page layout:
 *   [ Sidebar history ] [ Central chat ] [ CSV datasets panel ]
 * Both side drawers can be collapsed/expanded with a smooth slide.
 */
/** Read the active conversation id from the URL path (`/c/:id`). */
function conversationIdFromPath(): string | null {
  const match = window.location.pathname.match(/^\/c\/(.+)$/);
  return match ? decodeURIComponent(match[1]) : null;
}

export default function App() {
  const [activeConversation, setActiveConversation] = useState<string | null>(
    conversationIdFromPath,
  );
  const [messages, setMessages] = useState<Message[]>([]);
  const [leftOpen, setLeftOpen] = useState(true);
  const [rightOpen, setRightOpen] = useState(false);

  // Keep state in sync when the user navigates with the browser back/forward.
  useEffect(() => {
    const onPopState = () => setActiveConversation(conversationIdFromPath());
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  const handleSelectConversation = (id: string) => {
    setActiveConversation(id);
    window.history.pushState(null, "", `/c/${encodeURIComponent(id)}`);
  };

  const handleSend = (text: string) => {
    setMessages((prev) => [
      ...prev,
      {
        id: crypto.randomUUID(),
        role: "user",
        content: text,
        created_at: new Date().toISOString(),
      },
    ]);
  };

  const handleNewChat = () => {
    setActiveConversation(null);
    setMessages([]);
    window.history.pushState(null, "", "/");
  };

  const handleUpload = (file: File) => {
    console.log("upload", file.name);
  };

  return (
    <div className="relative flex h-screen w-screen overflow-hidden p-3">
      <GlassBackdrop />

      {/* Floating button to re-open the left drawer when collapsed. */}
      <FloatingToggle
        side="left"
        label="Chat"
        show={!leftOpen}
        onClick={() => setLeftOpen(true)}
      />

      {/* Left drawer — animated width only. We deliberately avoid animating
          opacity/transform here: putting opacity<1 (or a transform) on this
          wrapper forces the subtree to composite as a group, which makes the
          child's backdrop-filter sample the group instead of the page, so the
          glass effect vanishes mid-transition. */}
      <div
        className={`h-full shrink-0 overflow-hidden transition-[width] duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] ${
          leftOpen ? "w-72" : "w-0"
        }`}
      >
        <Sidebar
          conversations={mockConversations}
          activeId={activeConversation}
          onSelect={handleSelectConversation}
          onNewChat={handleNewChat}
          onClose={() => setLeftOpen(false)}
        />
      </div>

      <ChatPanel messages={messages} onSend={handleSend} />

      {/* Right drawer — animated width only (see left drawer note on why we
          don't animate opacity/transform here). */}
      <div
        className={`h-full shrink-0 overflow-hidden transition-[width] duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] ${
          rightOpen ? "w-80" : "w-0"
        }`}
      >
        <CsvManager
          files={mockCsvFiles}
          onUpload={handleUpload}
          onClose={() => setRightOpen(false)}
        />
      </div>

      <FloatingToggle
        side="right"
        label="Datasets"
        show={!rightOpen}
        onClick={() => setRightOpen(true)}
      />
    </div>
  );
}

/** A small glass pill that fades in at the screen edge to re-open a drawer. */
function FloatingToggle({
  side,
  label,
  show,
  onClick,
}: {
  side: "left" | "right";
  label: string;
  show: boolean;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      aria-label={`Open ${label} panel`}
      className={`liquid-glass absolute top-5 z-20 flex h-10 items-center gap-2 rounded-2xl px-3 text-white/70 transition-all duration-300 hover:text-white ${
        side === "left" ? "left-5 flex-row" : "right-5 flex-row-reverse"
      } ${show ? "scale-100 opacity-100" : "pointer-events-none scale-90 opacity-0"}`}
    >
      <span className="relative z-10 flex items-center">
        {side === "left" ? <PanelLeftIcon /> : <PanelRightIcon />}
      </span>
      <span className="relative z-10 text-sm font-medium">{label}</span>
    </button>
  );
}
