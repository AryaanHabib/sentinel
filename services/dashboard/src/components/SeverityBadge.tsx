import type { Severity } from "@/lib/types";

const SEVERITY_STYLES: Record<Severity, { dot: string; label: string }> = {
  critical: { dot: "#d03b3b", label: "Critical" },
  high: { dot: "#ec835a", label: "High" },
  medium: { dot: "#fab219", label: "Medium" },
  low: { dot: "#0ca30c", label: "Low" },
  info: { dot: "#94a3b8", label: "Info" },
};

export function severityRank(severity: Severity): number {
  return ["critical", "high", "medium", "low", "info"].indexOf(severity);
}

export default function SeverityBadge({ severity }: { severity: Severity }) {
  const style = SEVERITY_STYLES[severity];
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-2.5 py-1 text-xs font-medium text-slate-200">
      <span
        className="h-2 w-2 shrink-0 rounded-full"
        style={{ backgroundColor: style.dot }}
        aria-hidden
      />
      {style.label}
    </span>
  );
}
