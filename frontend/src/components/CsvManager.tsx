import { useRef } from "react";
import type { CsvFile } from "../types";
import { formatBytes, formatDate } from "../lib/format";
import { PanelRightIcon, UploadIcon } from "./icons";
import LoadMoreButton from "./LoadMoreButton";
import UploadProgress from "./UploadProgress";

interface CsvManagerProps {
  files: CsvFile[];
  onUpload: (files: File[]) => void;
  onClose: () => void;
  uploading: boolean;
  progress: number | null;
  uploadError: string | null;
  uploadingName: string | null;
  hasMore: boolean;
  loadingMore: boolean;
  onLoadMore: () => void;
}

/** Slide-over panel: upload a CSV and browse all uploaded files (S3). */
export default function CsvManager({
  files,
  onUpload,
  onClose,
  uploading,
  progress,
  uploadError,
  uploadingName,
  hasMore,
  loadingMore,
  onLoadMore,
}: CsvManagerProps) {
  const inputRef = useRef<HTMLInputElement>(null);

  return (
    <div className="liquid-glass flex h-full w-80 flex-col rounded-3xl">
      <div className="relative z-10 flex items-center justify-between p-3">
        <div className="flex items-center gap-2 pl-1">
          <h2 className="text-sm font-semibold text-white/75">Datasets</h2>
          <span className="rounded-full bg-white/15 px-2 py-0.5 text-xs text-white/65">
            {files.length}
          </span>
        </div>
        <button
          onClick={onClose}
          aria-label="Collapse datasets"
          className="flex h-9 w-9 items-center justify-center rounded-xl text-white/60 transition hover:bg-white/10 hover:text-white"
        >
          <PanelRightIcon />
        </button>
      </div>

      {/* Upload dropzone */}
      <div className="relative z-10 px-3">
        <button
          onClick={() => inputRef.current?.click()}
          disabled={uploading}
          className="flex w-full flex-col items-center gap-1.5 rounded-2xl border border-dashed border-white/25 bg-white/5 px-4 py-6 text-center transition hover:border-white/40 hover:bg-white/10 disabled:cursor-not-allowed disabled:opacity-60"
        >
          <UploadIcon className="text-white/70" />
          <span className="text-sm font-medium text-white/80">Upload CSV</span>
          <span className="text-xs text-white/45">One or more · stored on S3</span>
        </button>
        <input
          ref={inputRef}
          type="file"
          accept=".csv"
          multiple
          className="hidden"
          onChange={(e) => {
            const files = Array.from(e.target.files ?? []);
            if (files.length) onUpload(files);
            e.target.value = "";
          }}
        />

        {(uploading || uploadError) && (
          <div className="mt-3">
            <UploadProgress
              progress={progress}
              error={uploadError}
              filename={uploadingName}
            />
          </div>
        )}
      </div>

      {/* File list */}
      <div className="relative z-10 mt-4 flex-1 space-y-2 overflow-y-auto px-3 pb-4">
        {files.map((file) => (
          <div
            key={file.id}
            className="rounded-2xl bg-white/[0.08] px-3 py-2.5 transition hover:bg-white/15"
          >
            <div className="truncate text-sm font-medium text-white/90">
              {file.filename}
            </div>
            <div className="mt-0.5 flex items-center gap-2 text-xs text-white/45">
              <span>{formatBytes(file.size_bytes)}</span>
              {file.row_count != null && (
                <>
                  <span>·</span>
                  <span>
                    {file.row_count}×{file.column_count}
                  </span>
                </>
              )}
            </div>
            <div className="text-xs text-white/35">
              {formatDate(file.uploaded_at)}
            </div>
          </div>
        ))}

        {hasMore && (
          <LoadMoreButton onClick={onLoadMore} loading={loadingMore} />
        )}
      </div>
    </div>
  );
}
