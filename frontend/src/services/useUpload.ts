import { useCallback, useState } from "react";
import type { CsvFile } from "../types";
import { uploadCsvFiles } from "./api";

export interface UploadState {
  uploading: boolean;
  /** 0–1 progress fraction, or null when idle. */
  progress: number | null;
  error: string | null;
  /** Label for what's uploading — a filename, or "N files". */
  filename: string | null;
}

const IDLE: UploadState = {
  uploading: false,
  progress: null,
  error: null,
  filename: null,
};

/** A human label for the batch being uploaded. */
function batchLabel(files: File[]): string {
  return files.length === 1 ? files[0].name : `${files.length} files`;
}

/**
 * Drives a CSV upload (one or more files) with progress. `onUploaded` is called
 * once per persisted CsvFile on success (e.g. to prepend each to a list).
 */
export function useUpload(onUploaded?: (file: CsvFile) => void) {
  const [state, setState] = useState<UploadState>(IDLE);

  const upload = useCallback(
    async (files: File | File[]) => {
      const list = Array.isArray(files) ? files : [files];
      if (list.length === 0) return [];

      const label = batchLabel(list);
      setState({ uploading: true, progress: 0, error: null, filename: label });
      try {
        const created = await uploadCsvFiles(list, (fraction) =>
          setState((s) => ({ ...s, progress: fraction })),
        );
        setState(IDLE);
        // Prepend newest first so the list stays most-recent-first.
        for (const file of [...created].reverse()) onUploaded?.(file);
        return created;
      } catch (err) {
        setState({
          uploading: false,
          progress: null,
          error: err instanceof Error ? err.message : "Upload failed",
          filename: label,
        });
        return [];
      }
    },
    [onUploaded],
  );

  const reset = useCallback(() => setState(IDLE), []);

  return { ...state, upload, reset };
}
