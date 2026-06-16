import { useCallback, useEffect, useState } from "react";
import type { CsvFile } from "../types";
import { listCsvFiles } from "./api";

const PAGE_SIZE = 25;

/**
 * Loads the uploaded CSV files with offset pagination. `loadMore` appends the
 * next page; `hasMore` is true while more rows remain on the server.
 */
export function useCsvFiles() {
  const [files, setFiles] = useState<CsvFile[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [total, setTotal] = useState(0);

  const refresh = useCallback(async () => {
    const page = await listCsvFiles({ limit: PAGE_SIZE, offset: 0 });
    setFiles(page.items);
    setTotal(page.total);
  }, []);

  useEffect(() => {
    refresh().finally(() => setLoading(false));
  }, [refresh]);

  const loadMore = useCallback(async () => {
    setLoadingMore(true);
    try {
      const page = await listCsvFiles({
        limit: PAGE_SIZE,
        offset: files.length,
      });
      setFiles((prev) => [...prev, ...page.items]);
      setTotal(page.total);
    } finally {
      setLoadingMore(false);
    }
  }, [files.length]);

  /** Add a freshly-uploaded file to the top of the list. */
  const prepend = useCallback((file: CsvFile) => {
    setFiles((prev) => [file, ...prev]);
    setTotal((t) => t + 1);
  }, []);

  const hasMore = files.length < total;

  return {
    files,
    loading,
    loadingMore,
    hasMore,
    total,
    refresh,
    loadMore,
    prepend,
  };
}
