import type { ReviewDetail, ReviewSummary } from "./types";

const AGENT_URL =
  process.env.AGENT_INTERNAL_URL ?? process.env.NEXT_PUBLIC_AGENT_URL ?? "http://localhost:8000";

export class AgentApiError extends Error {
  constructor(message: string, readonly cause?: unknown) {
    super(message);
    this.name = "AgentApiError";
  }
}

async function agentFetch<T>(path: string): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${AGENT_URL}${path}`, { cache: "no-store" });
  } catch (err) {
    throw new AgentApiError(`Could not reach the agent service at ${AGENT_URL}`, err);
  }
  if (!res.ok) {
    throw new AgentApiError(`Agent API responded ${res.status} for ${path}`);
  }
  return (await res.json()) as T;
}

export async function getReviews(): Promise<ReviewSummary[]> {
  return agentFetch<ReviewSummary[]>("/reviews?limit=100");
}

export async function getReview(id: string): Promise<ReviewDetail | null> {
  try {
    return await agentFetch<ReviewDetail>(`/reviews/${id}`);
  } catch (err) {
    if (err instanceof AgentApiError && err.message.includes(" 404 ")) {
      return null;
    }
    throw err;
  }
}
