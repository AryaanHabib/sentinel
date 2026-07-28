interface StatTileProps {
  label: string;
  value: string;
  hint?: string;
  delta?: {
    text: string;
    good: boolean;
  };
}

export default function StatTile({ label, value, hint, delta }: StatTileProps) {
  return (
    <div className="rounded-xl border border-white/10 bg-white/[0.03] px-5 py-4">
      <p className="text-sm text-slate-400">{label}</p>
      <div className="mt-2 flex items-baseline gap-2">
        <span className="text-3xl font-semibold text-slate-50">{value}</span>
        {delta && (
          <span className={`text-sm font-medium ${delta.good ? "text-[#0ca30c]" : "text-[#d03b3b]"}`}>
            {delta.text}
          </span>
        )}
      </div>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}
