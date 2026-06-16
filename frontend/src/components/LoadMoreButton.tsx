interface LoadMoreButtonProps {
  onClick: () => void;
  loading: boolean;
  label?: string;
}

/** A small glass "Load more" button used at the end of paginated lists. */
export default function LoadMoreButton({
  onClick,
  loading,
  label = "Load more",
}: LoadMoreButtonProps) {
  return (
    <button
      onClick={onClick}
      disabled={loading}
      className="w-full rounded-2xl bg-white/[0.06] px-3 py-2 text-xs font-medium text-white/60 transition hover:bg-white/10 hover:text-white/90 disabled:cursor-not-allowed disabled:opacity-50"
    >
      {loading ? "Loading…" : label}
    </button>
  );
}
