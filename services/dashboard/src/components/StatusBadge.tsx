import type { ReviewStatus } from "@/lib/types";

const STATUS_STYLES: Record<ReviewStatus, { dot: string; label: string; pulse?: boolean }> = {
  completed: { dot: "#0ca30c", label: "Completed" },
  running: { dot: "#3987e5", label: "Running", pulse: true },
  pending: { dot: "#94a3b8", label: "Pending" },
  failed: { dot: "#d03b3b", label: "Failed" },
};

export default function StatusBadge({ status }: { status: ReviewStatus }) {
  const style = STATUS_STYLES[status] ?? STATUS_STYLES.pending;
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-2.5 py-1 text-xs font-medium text-slate-200">
      <span className="relative flex h-2 w-2 shrink-0" aria-hidden>
        {style.pulse && (
          <span
            className="absolute inline-flex h-full w-full animate-ping rounded-full opacity-60"
            style={{ backgroundColor: style.dot }}
          />
        )}
        <span
          className="relative inline-flex h-2 w-2 rounded-full"
          style={{ backgroundColor: style.dot }}
        />
      </span>
      {style.label}
    </span>
  );
}
