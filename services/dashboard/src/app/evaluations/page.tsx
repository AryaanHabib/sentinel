import { DbError, getEvalRuns, getLatestEvalRun } from "@/lib/db";
import StatTile from "@/components/StatTile";
import TrendLineChart from "@/components/charts/TrendLineChart";
import { EmptyState, ErrorState } from "@/components/EmptyState";
import {
  formatCost,
  formatDateTime,
  formatLatency,
  formatPercent,
  formatShortDate,
} from "@/lib/format";
import type { EvalRun } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function EvaluationsPage() {
  let runs: EvalRun[];
  let latest: EvalRun | null;
  try {
    [runs, latest] = await Promise.all([getEvalRuns(), getLatestEvalRun()]);
  } catch (err) {
    return (
      <div className="space-y-6">
        <PageHeader />
        <ErrorState
          title="Couldn't load eval runs from Postgres"
          detail={err instanceof DbError ? err.message : String(err)}
        />
      </div>
    );
  }

  const completedRuns = runs.filter((r) => r.status === "completed" && r.f1 != null);
  const previous = completedRuns.length >= 2 ? completedRuns[completedRuns.length - 2] : null;

  if (completedRuns.length === 0 || !latest) {
    return (
      <div className="space-y-6">
        <PageHeader />
        <EmptyState
          title="No completed eval runs yet"
          hint="Run `make eval` to score the agent against the fixtures in services/agent/eval."
        />
      </div>
    );
  }

  const costData = completedRuns.map((r) => ({
    x: formatShortDate(r.created_at),
    value: r.avg_cost_usd ?? 0,
    label: formatCost(r.avg_cost_usd),
  }));
  const latencyData = completedRuns.map((r) => ({
    x: formatShortDate(r.created_at),
    value: r.avg_latency_ms ?? 0,
    label: formatLatency(r.avg_latency_ms),
  }));

  return (
    <div className="space-y-8">
      <PageHeader latestRunName={latest.name} latestRunDate={formatDateTime(latest.created_at)} />

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
        <StatTile
          label="Precision"
          value={formatPercent(latest.precision)}
          delta={delta(latest.precision, previous?.precision)}
        />
        <StatTile
          label="Recall"
          value={formatPercent(latest.recall)}
          delta={delta(latest.recall, previous?.recall)}
        />
        <StatTile label="F1" value={formatPercent(latest.f1)} delta={delta(latest.f1, previous?.f1)} />
        <StatTile label="Avg cost / run" value={formatCost(latest.avg_cost_usd)} />
        <StatTile label="Avg latency / run" value={formatLatency(latest.avg_latency_ms)} />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <ChartCard title="Cost per eval run">
          <TrendLineChart data={costData} color="#3987e5" unit="usd" />
        </ChartCard>
        <ChartCard title="Latency per eval run">
          <TrendLineChart data={latencyData} color="#199e70" unit="ms" />
        </ChartCard>
      </div>

      <RunsTable runs={completedRuns} />
    </div>
  );
}

function delta(current: number | null, prev: number | null | undefined) {
  if (current == null || prev == null) return undefined;
  const diff = current - prev;
  if (Math.abs(diff) < 0.005) return undefined;
  const sign = diff > 0 ? "+" : "";
  return { text: `${sign}${(diff * 100).toFixed(0)}pt vs previous`, good: diff > 0 };
}

function PageHeader({ latestRunName, latestRunDate }: { latestRunName?: string; latestRunDate?: string }) {
  return (
    <div>
      <h1 className="text-2xl font-semibold tracking-tight text-slate-50">Evaluations</h1>
      <p className="mt-1 text-sm text-slate-400">
        Precision, recall, and F1 of the review agent against the fixture suite in{" "}
        <code className="rounded bg-white/10 px-1 py-0.5 text-xs">services/agent/eval</code>.
        {latestRunName && (
          <>
            {" "}
            Latest run: <span className="text-slate-300">{latestRunName}</span> ({latestRunDate}).
          </>
        )}
      </p>
    </div>
  );
}

function ChartCard({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-white/10 bg-white/[0.02] p-5">
      <h2 className="text-sm font-medium text-slate-300">{title}</h2>
      <div className="mt-4">{children}</div>
    </div>
  );
}

function RunsTable({ runs }: { runs: EvalRun[] }) {
  const rows = runs.slice().reverse();
  return (
    <div className="overflow-x-auto rounded-xl border border-white/10 bg-white/[0.02]">
      <div className="min-w-[760px]">
        <div className="grid grid-cols-[1.4fr_0.9fr_0.7fr_0.7fr_0.7fr_0.9fr_0.9fr] gap-4 border-b border-white/10 px-5 py-3 text-xs font-medium uppercase tracking-wide text-slate-500">
          <span>Run</span>
          <span>Model</span>
          <span className="text-right">Precision</span>
          <span className="text-right">Recall</span>
          <span className="text-right">F1</span>
          <span className="text-right">Avg cost</span>
          <span className="text-right">Avg latency</span>
        </div>
        <div className="divide-y divide-white/5">
          {rows.map((run) => (
            <div
              key={run.id}
              className="grid grid-cols-[1.4fr_0.9fr_0.7fr_0.7fr_0.7fr_0.9fr_0.9fr] items-center gap-4 px-5 py-3 text-sm"
            >
              <span className="truncate text-slate-300">{formatDateTime(run.created_at)}</span>
              <span className="text-slate-400">{run.model}</span>
              <span className="text-right tabular-nums text-slate-300">{formatPercent(run.precision)}</span>
              <span className="text-right tabular-nums text-slate-300">{formatPercent(run.recall)}</span>
              <span className="text-right tabular-nums text-slate-300">{formatPercent(run.f1)}</span>
              <span className="text-right tabular-nums text-slate-300">{formatCost(run.avg_cost_usd)}</span>
              <span className="text-right tabular-nums text-slate-300">
                {formatLatency(run.avg_latency_ms)}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
