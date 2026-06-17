import { useCallback, useEffect, useState } from "react";
import type { Message } from "../types";
import { listMessages } from "./api";

const PAGE_SIZE = 25;

/**
 * Loads the messages of a conversation, newest-page first but stored in
 * chronological order (oldest → newest) for a classic chat layout.
 *
 * The API returns messages most-recent-first. We reverse each page and prepend
 * older pages at the top, so "Load more" walks backwards through history while
 * the freshly-sent messages stay at the bottom.
 *
 * Pass `null` (e.g. a brand-new, unsaved chat) to start with an empty list and
 * skip fetching.
 *
 * `skipFetchFor` names a conversation id that was just created locally and is
 * therefore known to be empty on the server — selecting it must NOT fire a
 * fetch that would clobber an optimistically-appended first message.
 */
export function useMessages(
  conversationId: string | null,
  skipFetchFor?: string | null,
) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [total, setTotal] = useState(0);
  // How many messages we've fetched from the server (excludes optimistic sends).
  const [loadedCount, setLoadedCount] = useState(0);

  useEffect(() => {
    if (conversationId === null) {
      setMessages([]);
      setTotal(0);
      setLoadedCount(0);
      return;
    }

    // Just-created conversation: it's empty server-side and may already hold an
    // optimistic message. Mark it loaded (0 fetched) without fetching.
    if (conversationId === skipFetchFor) {
      setTotal(0);
      setLoadedCount(0);
      return;
    }

    let cancelled = false;
    setLoading(true);
    listMessages(conversationId, { limit: PAGE_SIZE, offset: 0 })
      .then((page) => {
        if (cancelled) return;
        // Reverse: API is newest-first, we render oldest-first.
        setMessages([...page.items].reverse());
        setTotal(page.total);
        setLoadedCount(page.items.length);
      })
      .catch(() => {
        // The id is stale (e.g. a conversation in the URL that was since
        // deleted, or a DB reseed). Fall back to an empty thread instead of
        // leaving the app stuck on an unhandled error.
        if (cancelled) return;
        setMessages([]);
        setTotal(0);
        setLoadedCount(0);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
    // Only re-run when the selected conversation changes. `skipFetchFor` is read
    // for the current id; reacting to its later change would force a refetch.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [conversationId]);

  const loadMore = useCallback(async () => {
    if (conversationId === null) return;
    setLoadingMore(true);
    try {
      const page = await listMessages(conversationId, {
        limit: PAGE_SIZE,
        offset: loadedCount,
      });
      // Older messages go to the top, still chronological within the page.
      setMessages((prev) => [...[...page.items].reverse(), ...prev]);
      setTotal(page.total);
      setLoadedCount((c) => c + page.items.length);
    } finally {
      setLoadingMore(false);
    }
  }, [conversationId, loadedCount]);

  /** Optimistically append a just-sent message to the bottom. */
  const append = useCallback((message: Message) => {
    setMessages((prev) => [...prev, message]);
  }, []);

  /**
   * Merge freshly-persisted server messages into the list by id, dropping any
   * optimistic placeholders (which carry client-generated ids). Called after a
   * run finishes so persisted messages — with their artifacts — replace the
   * optimistic user message and the live assistant bubble.
   */
  const reconcile = useCallback(
    async (id?: string) => {
      // The id is passed explicitly by callers that run during a conversation
      // transition (a new conversation), where the captured `conversationId`
      // may still be stale. Fall back to the current one otherwise.
      const target = id ?? conversationId;
      if (target == null) return;
      const page = await listMessages(target, { limit: PAGE_SIZE, offset: 0 });
      const fresh = [...page.items].reverse();
      const freshIds = new Set(fresh.map((m) => m.id));
      setMessages((prev) => {
        // If the fresh page covers the whole conversation, it's authoritative —
        // any prior message not in it was an optimistic placeholder. Otherwise
        // keep older history (messages beyond this page) that the fresh page and
        // its ids don't already include, then append the fresh page.
        const olderHistory =
          fresh.length >= page.total
            ? []
            : prev.filter((m) => !freshIds.has(m.id)).slice(0, prev.length - fresh.length);
        return [...olderHistory, ...fresh];
      });
      setTotal(page.total);
      setLoadedCount(page.items.length);
    },
    [conversationId],
  );

  // More history remains while what we've fetched is below the server total.
  const hasMore = loadedCount < total;

  return { messages, loading, loadingMore, hasMore, loadMore, append, reconcile };
}
