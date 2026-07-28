import Link from "next/link";
import { notFound } from "next/navigation";
import { AgentApiError, getReview } from "@/lib/agent-api";
import StatusBadge from "@/components/StatusBadge";
import SeverityBadge, { severityRank } from "@/components/SeverityBadge";
import { ErrorState } from "@/components/EmptyState";
import {
  formatDateTime,
  formatLatency,
  formatPercent,
  formatTokens,
} from "@/lib/format";
import type { Finding, Severity } from "@/lib/types";

export const dynamic = "force-dynamic";

const SEVERITY_ORDER: Severity[] = ["critical", "high", "medium", "low", "info"];

export default async function ReviewDetailPage({ params }: { params: { id: string } }) {
  let review;
  try {
    review = await getReview(params.id);
  } catch (err) {
    return (
      <ErrorState
        title="Couldn't load this review from the agent service"
        detail={err instanceof AgentApiError ? err.message : String(err)}
      />
    );
  }

  if (!review) notFound();

  const grouped = new Map<Severity, Finding[]>();
  for (const finding of review.findings) {
    const list = grouped.get(finding.severity) ?? [];
    list.push(finding);
    grouped.set(finding.severity, list);
  }

  return (
    <div className="space-y-8">
      <div>
        <Link href="/" className="text-sm text-slate-400 hover:text-slate-200">
          ← All reviews
        </Link>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-semibold tracking-tight text-slate-50">
            {review.repo_owner}/{review.repo_name} #{review.pr_number}
          </h1>
          <StatusBadge status={review.status} />
        </div>
        <p className="mt-1 font-mono text-xs text-slate-500">{review.commit_sha}</p>
      </div>

      <dl className="grid grid-cols-2 gap-4 rounded-xl border border-white/10 bg-white/[0.02] p-5 sm:grid-cols-4">
        <Metric label="Model" value={review.model ?? "—"} />
        <Metric label="Tokens" value={formatTokens(review.total_tokens)} />
        <Metric label="Latency" value={formatLatency(review.latency_ms)} />
        <Metric label="Findings" value={String(review.finding_count)} />
        <Metric label="Started" value={formatDateTime(review.started_at)} />
        <Metric label="Completed" value={formatDateTime(review.completed_at)} />
      </dl>

      {review.summary && (
        <div className="rounded-xl border border-white/10 bg-white/[0.02] p-5">
          <p className="text-sm text-slate-300">{review.summary}</p>
        </div>
      )}

      <div className="space-y-6">
        {review.findings.length === 0 ? (
          <p className="text-sm text-slate-500">No findings were reported for this review.</p>
        ) : (
          SEVERITY_ORDER.filter((sev) => grouped.has(sev)).map((severity) => (
            <FindingGroup key={severity} severity={severity} findings={grouped.get(severity)!} />
          ))
        )}
      </div>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-1 text-sm font-medium text-slate-200">{value}</dd>
    </div>
  );
}

function FindingGroup({ severity, findings }: { severity: Severity; findings: Finding[] }) {
  return (
    <section>
      <div className="mb-3 flex items-center gap-2">
        <SeverityBadge severity={severity} />
        <span className="text-sm text-slate-500">
          {findings.length} finding{findings.length === 1 ? "" : "s"}
        </span>
      </div>
      <div className="space-y-3">
        {findings
          .slice()
          .sort((a, b) => severityRank(a.severity) - severityRank(b.severity))
          .map((finding) => (
            <FindingCard key={finding.id} finding={finding} />
          ))}
      </div>
    </section>
  );
}

function FindingCard({ finding }: { finding: Finding }) {
  const location =
    finding.diff_position != null
      ? `position ${finding.diff_position}`
      : finding.line_start != null
        ? finding.line_start === finding.line_end
          ? `line ${finding.line_start}`
          : `lines ${finding.line_start}–${finding.line_end}`
        : null;

  return (
    <div className="rounded-xl border border-white/10 bg-white/[0.03] p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="font-medium text-slate-100">{finding.title}</p>
          <p className="mt-0.5 truncate font-mono text-xs text-slate-500">
            {finding.file_path}
            {location && <span className="text-slate-600"> · {location}</span>}
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          {finding.category && (
            <span className="rounded-full border border-white/10 px-2.5 py-1 text-xs text-slate-400">
              {finding.category}
            </span>
          )}
          {finding.confidence != null && (
            <span className="text-xs text-slate-500">{formatPercent(finding.confidence)} confidence</span>
          )}
        </div>
      </div>
      {finding.description && <p className="mt-3 text-sm text-slate-300">{finding.description}</p>}
      {finding.suggestion && (
        <p className="mt-2 text-sm text-slate-400">
          <span className="font-medium text-slate-300">Suggestion: </span>
          {finding.suggestion}
        </p>
      )}
    </div>
  );
}
