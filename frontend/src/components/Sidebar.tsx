import type { Conversation } from "../types";
import { formatDate } from "../lib/format";
import { PanelLeftIcon, PlusIcon } from "./icons";
import LoadMoreButton from "./LoadMoreButton";

interface SidebarProps {
  conversations: Conversation[];
  activeId: string | null;
  onSelect: (id: string) => void;
  onNewChat: () => void;
  onClose: () => void;
  hasMore: boolean;
  loadingMore: boolean;
  onLoadMore: () => void;
}

/** Side drawer with conversation history — OpenAI-style layout, Apple glass. */
export default function Sidebar({
  conversations,
  activeId,
  onSelect,
  onNewChat,
  onClose,
  hasMore,
  loadingMore,
  onLoadMore,
}: SidebarProps) {
  return (
    <aside className="liquid-glass flex h-full w-72 flex-col rounded-3xl">
      <div className="relative z-10 flex items-center justify-between p-3">
        <button
          onClick={onClose}
          aria-label="Collapse history"
          className="flex h-9 w-9 items-center justify-center rounded-xl text-white/60 transition hover:bg-white/10 hover:text-white"
        >
          <PanelLeftIcon />
        </button>
        <span className="text-sm font-semibold text-white/75">History</span>
      </div>

      <div className="relative z-10 px-3">
        <button
          onClick={onNewChat}
          className="flex w-full items-center justify-center gap-2 rounded-2xl bg-white/90 px-4 py-2.5 text-sm font-medium text-black shadow-lg shadow-black/20 transition hover:bg-white"
        >
          <PlusIcon className="h-4 w-4" />
          New chat
        </button>
      </div>

      <nav className="relative z-10 mt-4 flex-1 space-y-1 overflow-y-auto px-2 pb-4">
        {conversations.map((c) => (
          <button
            key={c.id}
            onClick={() => onSelect(c.id)}
            className={`block w-full rounded-2xl px-3 py-2.5 text-left transition ${
              activeId === c.id
                ? "bg-white/15 shadow-sm"
                : "hover:bg-white/10"
            }`}
          >
            <div className="truncate text-sm font-medium text-white/90">
              {c.title}
            </div>
            <div className="text-xs text-white/45">{formatDate(c.updated_at)}</div>
          </button>
        ))}

        {hasMore && (
          <div className="px-1 pt-1">
            <LoadMoreButton onClick={onLoadMore} loading={loadingMore} />
          </div>
        )}
      </nav>
    </aside>
  );
}
