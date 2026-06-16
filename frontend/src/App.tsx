import { useEffect, useState } from "react";
import ChatPanel from "./components/ChatPanel";
import CsvManager from "./components/CsvManager";
import GlassBackdrop from "./components/GlassBackdrop";
import NoDatasetsModal from "./components/NoDatasetsModal";
import Sidebar from "./components/Sidebar";
import { PanelLeftIcon, PanelRightIcon } from "./components/icons";
import { createConversation } from "./services/api";
import { useConversations } from "./services/useConversations";
import { useCsvFiles } from "./services/useCsvFiles";
import { useMessages } from "./services/useMessages";
import { useUpload } from "./services/useUpload";

/** Read the active conversation id from the URL path (`/c/:id`). */
function conversationIdFromPath(): string | null {
  const match = window.location.pathname.match(/^\/c\/(.+)$/);
  return match ? decodeURIComponent(match[1]) : null;
}

/**
 * Single-page layout:
 *   [ Sidebar history ] [ Central chat ] [ CSV datasets panel ]
 * The history drawer only exists once there is at least one conversation —
 * by design the user always starts from a fresh chat.
 */
export default function App() {
  const [activeConversation, setActiveConversation] = useState<string | null>(
    conversationIdFromPath,
  );
  const [leftOpen, setLeftOpen] = useState(true);
  const [rightOpen, setRightOpen] = useState(false);
  const [datasetsModalDismissed, setDatasetsModalDismissed] = useState(false);
  // Id of a conversation created in this session — its messages live only as
  // optimistic state, so useMessages must not fetch (and wipe) them.
  const [newConversationId, setNewConversationId] = useState<string | null>(null);

  const {
    conversations,
    prepend: prependConversation,
    hasMore: hasMoreConversations,
    loadingMore: loadingMoreConversations,
    loadMore: loadMoreConversations,
  } = useConversations();
  const {
    files,
    loading: filesLoading,
    prepend: prependFile,
    hasMore: hasMoreFiles,
    loadingMore: loadingMoreFiles,
    loadMore: loadMoreFiles,
  } = useCsvFiles();
  const {
    messages,
    loading: messagesLoading,
    hasMore: hasMoreMessages,
    loadingMore: loadingMoreMessages,
    loadMore: loadMoreMessages,
    append: appendMessage,
  } = useMessages(activeConversation, newConversationId);

  const upload = useUpload((file) => {
    prependFile(file);
    setRightOpen(true); // reveal the datasets panel with the new file
  });

  const hasConversations = conversations.length > 0;
  const showDatasetsModal =
    !filesLoading && files.length === 0 && !datasetsModalDismissed;

  // Keep state in sync when the user navigates with the browser back/forward.
  useEffect(() => {
    const onPopState = () => setActiveConversation(conversationIdFromPath());
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  // The history drawer can only be open if it exists.
  useEffect(() => {
    if (!hasConversations) setLeftOpen(false);
  }, [hasConversations]);

  const handleSelectConversation = (id: string) => {
    // Selecting an existing conversation: clear the "skip fetch" guard so its
    // messages are loaded from the server.
    setNewConversationId(null);
    setActiveConversation(id);
    window.history.pushState(null, "", `/c/${encodeURIComponent(id)}`);
  };

  const handleSend = async (text: string) => {
    // Starting from a fresh chat? Create the conversation on the first message.
    if (activeConversation === null) {
      const conversation = await createConversation();
      prependConversation(conversation);
      // Mark it new so useMessages won't fetch over the optimistic message.
      setNewConversationId(conversation.id);
      setActiveConversation(conversation.id);
      setLeftOpen(true);
      window.history.pushState(null, "", `/c/${encodeURIComponent(conversation.id)}`);
    }

    appendMessage({
      id: crypto.randomUUID(),
      role: "user",
      content: text,
      created_at: new Date().toISOString(),
    });
  };

  const handleNewChat = () => {
    // useMessages resets its list when activeConversation becomes null.
    setActiveConversation(null);
    window.history.pushState(null, "", "/");
  };

  return (
    <div className="relative flex h-screen w-screen overflow-hidden p-3">
      <GlassBackdrop />

      {/* Floating button to re-open the left drawer when collapsed (only when
          there is history to show). */}
      <FloatingToggle
        side="left"
        label="Chat"
        show={hasConversations && !leftOpen}
        onClick={() => setLeftOpen(true)}
      />

      {/* Left drawer — only mounted once there is history to show (by design
          the user always starts from a fresh chat, so an empty history has no
          sidebar at all). Animated width only: we deliberately avoid animating
          opacity/transform here, which would force the subtree to composite as
          a group and make the child's backdrop-filter sample the group instead
          of the page, killing the glass effect mid-transition. */}
      {hasConversations && (
        <div
          className={`h-full shrink-0 overflow-hidden transition-[width] duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] ${
            leftOpen ? "w-72" : "w-0"
          }`}
        >
          <Sidebar
            conversations={conversations}
            activeId={activeConversation}
            onSelect={handleSelectConversation}
            onNewChat={handleNewChat}
            onClose={() => setLeftOpen(false)}
            hasMore={hasMoreConversations}
            loadingMore={loadingMoreConversations}
            onLoadMore={loadMoreConversations}
          />
        </div>
      )}

      <ChatPanel
        messages={messages}
        onSend={handleSend}
        loading={messagesLoading}
        hasMore={hasMoreMessages}
        loadingMore={loadingMoreMessages}
        onLoadMore={loadMoreMessages}
      />

      {/* Right drawer — animated width only (see left drawer note on why we
          don't animate opacity/transform here). */}
      <div
        className={`h-full shrink-0 overflow-hidden transition-[width] duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] ${
          rightOpen ? "w-80" : "w-0"
        }`}
      >
        <CsvManager
          files={files}
          onUpload={upload.upload}
          onClose={() => setRightOpen(false)}
          uploading={upload.uploading}
          progress={upload.progress}
          uploadError={upload.error}
          uploadingName={upload.filename}
          hasMore={hasMoreFiles}
          loadingMore={loadingMoreFiles}
          onLoadMore={loadMoreFiles}
        />
      </div>

      <FloatingToggle
        side="right"
        label="Datasets"
        show={!rightOpen}
        onClick={() => setRightOpen(true)}
      />

      {showDatasetsModal && (
        <NoDatasetsModal
          onUpload={upload.upload}
          onDismiss={() => setDatasetsModalDismissed(true)}
          uploading={upload.uploading}
          progress={upload.progress}
          uploadError={upload.error}
          uploadingName={upload.filename}
        />
      )}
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
