export function EmptyState({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="rounded-xl border border-dashed border-white/10 px-6 py-14 text-center">
      <p className="text-sm font-medium text-slate-300">{title}</p>
      {hint && <p className="mt-1 text-sm text-slate-500">{hint}</p>}
    </div>
  );
}

export function ErrorState({ title, detail }: { title: string; detail?: string }) {
  return (
    <div className="rounded-xl border border-[#d03b3b]/30 bg-[#d03b3b]/[0.06] px-6 py-8 text-center">
      <p className="text-sm font-medium text-slate-200">{title}</p>
      {detail && <p className="mt-1 font-mono text-xs text-slate-500">{detail}</p>}
    </div>
  );
}
