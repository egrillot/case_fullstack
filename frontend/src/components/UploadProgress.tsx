interface UploadProgressProps {
  /** 0–1 fraction, or null while indeterminate. */
  progress: number | null;
  error: string | null;
  filename: string | null;
}

/** A thin glass progress bar shown during a CSV upload (and on error). */
export default function UploadProgress({
  progress,
  error,
  filename,
}: UploadProgressProps) {
  const pct = Math.round((progress ?? 0) * 100);

  return (
    <div className="rounded-2xl bg-white/[0.08] px-3 py-2.5">
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="truncate text-white/80">{filename ?? "Uploading…"}</span>
        {!error && <span className="shrink-0 text-white/55">{pct}%</span>}
      </div>

      {error ? (
        <p className="mt-1 text-xs text-red-300">{error}</p>
      ) : (
        <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-white/15">
          <div
            className="h-full rounded-full bg-white/80 transition-[width] duration-200 ease-out"
            style={{ width: `${pct}%` }}
          />
        </div>
      )}
    </div>
  );
}
