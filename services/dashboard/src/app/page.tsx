import Link from "next/link";
import { AgentApiError, getReviews } from "@/lib/agent-api";
import StatusBadge from "@/components/StatusBadge";
import { EmptyState, ErrorState } from "@/components/EmptyState";
import { formatDateTime, formatLatency, formatTokens, shortSha } from "@/lib/format";

export const dynamic = "force-dynamic";

const GRID_COLS = "grid-cols-[1.8fr_0.7fr_1fr_0.9fr_0.9fr_0.9fr_1.1fr]";

export default async function ReviewsPage() {
  let reviews;
  try {
    reviews = await getReviews();
  } catch (err) {
    return (
      <div className="space-y-6">
        <PageHeader />
        <ErrorState
          title="Couldn't load reviews from the agent service"
          detail={err instanceof AgentApiError ? err.message : String(err)}
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader count={reviews.length} />

      {reviews.length === 0 ? (
        <EmptyState
          title="No reviews yet"
          hint="Reviews appear here once a pull_request webhook is processed, or after running `make seed`."
        />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-white/10 bg-white/[0.02]">
          <div className="min-w-[860px]">
            <div
              className={`grid ${GRID_COLS} gap-4 border-b border-white/10 px-5 py-3 text-xs font-medium uppercase tracking-wide text-slate-500`}
            >
              <span>Repository</span>
              <span>PR</span>
              <span>Status</span>
              <span className="text-right">Findings</span>
              <span className="text-right">Tokens</span>
              <span className="text-right">Latency</span>
              <span className="text-right">Updated</span>
            </div>
            <div className="divide-y divide-white/5">
              {reviews.map((review) => (
                <Link
                  key={review.id}
                  href={`/reviews/${review.id}`}
                  className={`grid ${GRID_COLS} items-center gap-4 px-5 py-4 text-sm transition-colors hover:bg-white/[0.04]`}
                >
                  <span className="min-w-0">
                    <span className="block truncate font-medium text-slate-100">
                      {review.repo_owner}/{review.repo_name}
                    </span>
                    <span className="block truncate font-mono text-xs text-slate-500">
                      {shortSha(review.commit_sha)}
                    </span>
                  </span>
                  <span className="text-slate-300">#{review.pr_number}</span>
                  <span>
                    <StatusBadge status={review.status} />
                  </span>
                  <span className="text-right text-slate-300">{review.finding_count}</span>
                  <span className="text-right tabular-nums text-slate-300">
                    {formatTokens(review.total_tokens)}
                  </span>
                  <span className="text-right tabular-nums text-slate-300">
                    {formatLatency(review.latency_ms)}
                  </span>
                  <span className="text-right text-slate-500">{formatDateTime(review.created_at)}</span>
                </Link>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function PageHeader({ count }: { count?: number }) {
  return (
    <div className="flex items-end justify-between">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-50">Reviews</h1>
        <p className="mt-1 text-sm text-slate-400">
          Automated pull request reviews performed by the Sentinel agent.
        </p>
      </div>
      {count != null && count > 0 && (
        <p className="text-sm text-slate-500">
          {count} review{count === 1 ? "" : "s"}
        </p>
      )}
    </div>
  );
}
