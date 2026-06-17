import { useCallback, useEffect, useState } from "react";
import type { Conversation } from "../types";
import { listConversations } from "./api";

const PAGE_SIZE = 25;

/**
 * Loads the conversation history with offset pagination. `loadMore` appends the
 * next page; `hasMore` is true while more rows remain on the server.
 */
export function useConversations() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [total, setTotal] = useState(0);

  const refresh = useCallback(async () => {
    const page = await listConversations({ limit: PAGE_SIZE, offset: 0 });
    setConversations(page.items);
    setTotal(page.total);
  }, []);

  useEffect(() => {
    refresh().finally(() => setLoading(false));
  }, [refresh]);

  const loadMore = useCallback(async () => {
    setLoadingMore(true);
    try {
      // Offset by what we already hold so a freshly-prepended conversation
      // doesn't shift the window and cause a duplicate.
      const page = await listConversations({
        limit: PAGE_SIZE,
        offset: conversations.length,
      });
      setConversations((prev) => [...prev, ...page.items]);
      setTotal(page.total);
    } finally {
      setLoadingMore(false);
    }
  }, [conversations.length]);

  /** Optimistically add a freshly-created conversation to the top. */
  const prepend = useCallback((conversation: Conversation) => {
    setConversations((prev) => [conversation, ...prev]);
    setTotal((t) => t + 1);
  }, []);

  /** Update a conversation's title in place (e.g. agent auto-title). */
  const rename = useCallback((id: string, title: string) => {
    setConversations((prev) =>
      prev.map((c) => (c.id === id ? { ...c, title } : c)),
    );
  }, []);

  const hasMore = conversations.length < total;

  return {
    conversations,
    loading,
    loadingMore,
    hasMore,
    total,
    refresh,
    loadMore,
    prepend,
    rename,
  };
}
