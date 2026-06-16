import { useRef, useState } from "react";
import { UploadIcon } from "./icons";
import UploadProgress from "./UploadProgress";

interface NoDatasetsModalProps {
  onUpload: (files: File[]) => void;
  onDismiss: () => void;
  uploading: boolean;
  progress: number | null;
  uploadError: string | null;
  uploadingName: string | null;
}

/** Keep only .csv files from a dropped/selected set. */
function csvOnly(files: FileList | File[]): File[] {
  return Array.from(files).filter((f) => f.name.toLowerCase().endsWith(".csv"));
}

/**
 * Shown when no CSV has been uploaded yet. Invites the user to upload their
 * first dataset(s) via a drag & drop zone (or a file picker), with inline
 * progress.
 */
export default function NoDatasetsModal({
  onUpload,
  onDismiss,
  uploading,
  progress,
  uploadError,
  uploadingName,
}: NoDatasetsModalProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    if (uploading) return;
    const files = csvOnly(e.dataTransfer.files);
    if (files.length) onUpload(files);
  };

  return (
    <div className="fixed inset-0 z-30 flex items-center justify-center p-6">
      <div className="absolute inset-0 cursor-default bg-black/40 backdrop-blur-sm"/>

      <div className="liquid-glass-strong relative z-10 w-full max-w-md rounded-3xl p-6 text-center">
        <div className="relative z-10 flex flex-col items-center">
          <h2 className="text-lg font-semibold text-white">
            Upload your first dataset
          </h2>
          <p className="mt-1 text-sm text-white/60">
            You need at least one CSV before you can ask questions about your data.
          </p>

          {/* Drag & drop zone (also opens the file picker on click). */}
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            disabled={uploading}
            onDragOver={(e) => {
              e.preventDefault();
              if (!uploading) setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
            className={`mt-5 flex w-full flex-col items-center gap-2 rounded-2xl border border-dashed px-4 py-8 text-center transition disabled:cursor-not-allowed disabled:opacity-60 ${
              dragging
                ? "border-white/60 bg-white/15"
                : "border-white/25 bg-white/5 hover:border-white/40 hover:bg-white/10"
            }`}
          >
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white/10">
              <UploadIcon className="text-white/80" />
            </div>
            <span className="text-sm font-medium text-white/85">
              Drag & drop your CSVs here
            </span>
            <span className="text-xs text-white/45">
              or click to browse · multiple files supported
            </span>
          </button>
          <input
            ref={inputRef}
            type="file"
            accept=".csv"
            multiple
            className="hidden"
            onChange={(e) => {
              const files = csvOnly(e.target.files ?? []);
              if (files.length) onUpload(files);
              e.target.value = "";
            }}
          />

          {(uploading || uploadError) && (
            <div className="mt-4 w-full text-left">
              <UploadProgress
                progress={progress}
                error={uploadError}
                filename={uploadingName}
              />
            </div>
          )}

          {!uploading && (
            <button
              onClick={onDismiss}
              className="mt-4 text-xs text-white/50 transition hover:text-white/80"
            >
              Maybe later
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
