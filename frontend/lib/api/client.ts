import type {
  AiStatus,
  Catalogue,
  ErrorResponse,
  ExtractRequest,
  ExtractResponse,
  ExampleCaseList,
  PlanRequest,
  PlanResponse,
  ReplanRequest,
  ReplanResponse,
  RuleList,
  ScenarioDetail,
  ScenarioList,
} from "@/lib/api/schema";

export const API_URL = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000"
).replace(/\/$/, "");

const READ_TIMEOUT_MS = 15_000;
// Replanning may solve twice, for up to 10 seconds each, after waiting for a free slot.
const PLAN_TIMEOUT_MS = 60_000;
// The backend gives the AI service 30 seconds by default.
const EXTRACT_TIMEOUT_MS = 45_000;

export type ApiProblem = {
  kind: "unreachable" | "timeout" | "rejected" | "busy" | "server";
  message: string;
  details: string[];
};

export class ApiError extends Error {
  constructor(readonly problem: ApiProblem) {
    super(problem.message);
    this.name = "ApiError";
  }
}

/** A path under /api/v1 that remembers what it returns. */
export type Path<T> = string & { readonly returns?: T };

function query(values: Record<string, string | null>): string {
  const used = Object.entries(values).filter(
    (entry): entry is [string, string] => entry[1] !== null,
  );
  return used.length ? `?${new URLSearchParams(used)}` : "";
}

/** Without a scenario this means the real rules. The two are never combined. */
function source(scenarioId: string | null): string {
  return query({
    mode: scenarioId ? "demo" : "verified",
    scenario_id: scenarioId,
  });
}

export const paths = {
  documents: (scenarioId: string | null): Path<Catalogue> =>
    `documents${source(scenarioId)}`,
  rules: (scenarioId: string | null): Path<RuleList> =>
    `rules${source(scenarioId)}`,
  scenarios: (): Path<ScenarioList> => "scenarios",
  scenario: (id: string): Path<ScenarioDetail> =>
    `scenarios/${encodeURIComponent(id)}`,
  exampleCases: (): Path<ExampleCaseList> => "example-cases",
  aiStatus: (): Path<AiStatus> => "ai/status",
};

export function get<T>(path: Path<T>, signal?: AbortSignal): Promise<T> {
  return request<T>(path, { signal }, READ_TIMEOUT_MS);
}

function post<T>(
  path: string,
  body: unknown,
  timeoutMs = PLAN_TIMEOUT_MS,
): Promise<T> {
  return request<T>(
    path,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
    timeoutMs,
  );
}

export const api = {
  get,
  plan: (body: PlanRequest) => post<PlanResponse>("plan", body),
  replan: (body: ReplanRequest) => post<ReplanResponse>("replan", body),
  /** Returns suggestions only. The description must not be kept anywhere else. */
  extract: (body: ExtractRequest) =>
    post<ExtractResponse>("extract", body, EXTRACT_TIMEOUT_MS),
};
export type Api = typeof api;

async function request<T>(
  path: string,
  init: RequestInit,
  timeoutMs: number,
): Promise<T> {
  const timeout = AbortSignal.timeout(timeoutMs);
  const signal = init.signal
    ? AbortSignal.any([init.signal, timeout])
    : timeout;
  let response: Response;
  let body: unknown;
  try {
    response = await fetch(`${API_URL}/api/v1/${path}`, { ...init, signal });
    body = await response.json().catch((error: unknown) => {
      if (timeout.aborted) throw error;
      return null;
    });
  } catch (error) {
    if (init.signal?.aborted) throw error;
    throw new ApiError(
      timeout.aborted
        ? {
            kind: "timeout",
            message: "The planning service took too long to answer.",
            details: [],
          }
        : {
            kind: "unreachable",
            message:
              "The planning service cannot be reached. Check your connection, or whether the service is running.",
            details: [],
          },
    );
  }
  if (response.ok && body !== null) return body as T;
  throw new ApiError(describe(response.status, body));
}

function describe(status: number, body: unknown): ApiProblem {
  const error = isErrorResponse(body) ? body.error : null;
  const details = (error?.details ?? []).map((detail) =>
    detail.field ? `${detail.field}: ${detail.message}` : detail.message,
  );
  if (error?.code === "ai_timeout") {
    return { kind: "timeout", message: error.message, details };
  }
  if (status === 503 || status === 429) {
    return {
      kind: "busy",
      message: error?.message ?? "The planning service is busy.",
      details,
    };
  }
  if (status >= 400 && status < 500) {
    return {
      kind: "rejected",
      message: error?.message ?? "The request was not accepted.",
      details,
    };
  }
  return {
    kind: "server",
    message:
      error?.code === "ai_invalid_answer"
        ? error.message
        : "Something went wrong in the planning service.",
    details,
  };
}

function isErrorResponse(body: unknown): body is ErrorResponse {
  return (
    typeof body === "object" &&
    body !== null &&
    "error" in body &&
    typeof (body as ErrorResponse).error?.message === "string"
  );
}
