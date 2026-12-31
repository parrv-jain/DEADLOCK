import { apiAddress } from "@/lib/api/address";
import { createWaker } from "@/lib/api/wake";
import type {
  AiStatus,
  Catalogue,
  ErrorResponse,
  ExtractRequest,
  ExtractResponse,
  ExampleCaseList,
  HistoricalPlan,
  PlanRequest,
  PlanResponse,
  RecordedEvent,
  RecordEventRequest,
  ReplanRequest,
  ReplanResponse,
  RuleList,
  SaveCaseRequest,
  SavedCase,
  SavedCaseList,
  SavedHistory,
  ScenarioDetail,
  ScenarioList,
  UpdateCaseRequest,
} from "@/lib/api/schema";

/** Empty if the API is under this website's own address. */
export const API_URL = apiAddress(process.env.NEXT_PUBLIC_API_URL);

const READ_TIMEOUT_MS = 15_000;
// Replanning may solve twice, for up to 10 seconds each, after waiting for a free slot.
const PLAN_TIMEOUT_MS = 60_000;
// The backend gives the AI service 30 seconds by default.
const EXTRACT_TIMEOUT_MS = 45_000;

// Longer than most starts, so that one question is usually enough.
const START_TIMEOUT_MS = 60_000;

/** Only where the service sleeps. Elsewhere, a service that does not answer is reported at once. */
const MAY_SLEEP = process.env.NEXT_PUBLIC_API_MAY_SLEEP === "true";
export const waker = createWaker({
  ask: async () => {
    const response = await fetch(`${API_URL}/api/v1/health`, {
      signal: AbortSignal.timeout(START_TIMEOUT_MS),
    });
    // A refusal is an answer too. Pages that others show meanwhile are not JSON.
    return typeof (await response.json()) === "object";
  },
});

export type ApiProblem = {
  kind:
    | "unreachable"
    | "timeout"
    | "rejected"
    | "busy"
    | "server"
    /** The saved case is newer than what is shown, or its plan is out of date. */
    | "conflict"
    /** This browser cannot open the saved case (any more). */
    | "gone";
  message: string;
  details: string[];
};

export class ApiError extends Error {
  constructor(readonly problem: ApiProblem) {
    super(problem.message);
    this.name = "ApiError";
  }
}

/** Saved cases need the cookie, so they go through this website. See next.config.ts. */
const SAVED = "sessions";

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
  savedCases: (): Path<SavedCaseList> => SAVED,
  savedCase: (id: string): Path<SavedCase> => `${SAVED}/${id}`,
  savedHistory: (id: string): Path<SavedHistory> => `${SAVED}/${id}/history`,
  savedPlan: (id: string, version: number): Path<HistoricalPlan> =>
    `${SAVED}/${id}/plans/${version}`,
};

export function get<T>(path: Path<T>, signal?: AbortSignal): Promise<T> {
  return request<T>(path, { signal }, READ_TIMEOUT_MS);
}

function post<T>(
  path: string,
  body: unknown,
  timeoutMs = PLAN_TIMEOUT_MS,
  method: "POST" | "PUT" = "POST",
): Promise<T> {
  return request<T>(
    path,
    {
      method,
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
  /** Only the cases of this browser. Its key is an HttpOnly cookie that no script can read. */
  saved: {
    /** The key comes first, so that a save whose answer was lost can be repeated. */
    save: async (body: SaveCaseRequest) => {
      await post<null>(`${SAVED}/key`, {}, READ_TIMEOUT_MS);
      return post<SavedCase>(SAVED, body);
    },
    update: (id: string, body: UpdateCaseRequest) =>
      post<SavedCase>(`${SAVED}/${id}`, body, READ_TIMEOUT_MS, "PUT"),
    /** Plans the saved answers with the current rules. */
    plan: (id: string) => post<SavedCase>(`${SAVED}/${id}/plans`, {}),
    record: (id: string, body: RecordEventRequest) =>
      post<RecordedEvent>(`${SAVED}/${id}/events`, body),
    remove: (id: string) =>
      request<null>(`${SAVED}/${id}`, { method: "DELETE" }, READ_TIMEOUT_MS),
  },
};
export type Api = typeof api;

async function request<T>(
  path: string,
  init: RequestInit,
  timeoutMs: number,
): Promise<T> {
  if (MAY_SLEEP) {
    const awake = await waker.awake();
    init.signal?.throwIfAborted();
    if (!awake) throw new ApiError(DID_NOT_START);
  }
  const timeout = AbortSignal.timeout(timeoutMs);
  const signal = init.signal
    ? AbortSignal.any([init.signal, timeout])
    : timeout;
  const saved = path.split("/")[0] === SAVED;
  const site = saved ? "" : API_URL;
  const unreachable = new ApiError(saved ? SAVED_UNREACHABLE : UNREACHABLE);
  let response: Response;
  let body: unknown;
  try {
    response = await fetch(`${site}/api/v1/${path}`, { ...init, signal });
    if (response.status === 204) {
      waker.answered();
      return null as T;
    }
    body = await response.json().catch((error: unknown) => {
      if (timeout.aborted) throw error;
      return null;
    });
  } catch (error) {
    if (init.signal?.aborted) throw error;
    if (!timeout.aborted) throw unreachable;
    throw new ApiError({
      kind: "timeout",
      message: "The planning service took too long to answer.",
      details: [],
    });
  }
  if (response.ok && body !== null) {
    waker.answered();
    return body as T;
  }
  // The website answers for the planning service while that is not running, but not as JSON.
  if (site === "" && response.status >= 500 && !isErrorResponse(body)) {
    throw unreachable;
  }
  throw new ApiError(describe(response.status, body));
}

const UNREACHABLE: ApiProblem = {
  kind: "unreachable",
  message:
    "The planning service cannot be reached. Check your connection, or whether the service is running.",
  details: [],
};

const DID_NOT_START: ApiProblem = {
  kind: "timeout",
  message:
    "The planning service did not start in time. Nothing you entered is lost. Wait a minute, then try again.",
  details: [],
};

const SAVED_UNREACHABLE: ApiProblem = {
  kind: "unreachable",
  message:
    "Your saved cases cannot be reached right now. They are not lost. Try again in a moment.",
  details: [],
};

const SAVED_PROBLEMS: Partial<
  Record<ErrorResponse["error"]["code"], ApiProblem["kind"]>
> = {
  storage_unavailable: "unreachable",
  saved_case_changed: "conflict",
  saved_plan_outdated: "conflict",
  no_saved_cases: "gone",
  saved_case_not_found: "gone",
  storage_failed: "server",
  saved_case_unreadable: "server",
};

function describe(status: number, body: unknown): ApiProblem {
  const error = isErrorResponse(body) ? body.error : null;
  const details = (error?.details ?? []).map((detail) =>
    detail.field ? `${detail.field}: ${detail.message}` : detail.message,
  );
  const savedKind = error && SAVED_PROBLEMS[error.code];
  if (savedKind) return { kind: savedKind, message: error.message, details };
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
