const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

export type Health = {
  status: "ok" | "degraded";
  database: "ok" | "unavailable";
};

/** Returns null when the backend cannot be reached. */
export async function getHealth(): Promise<Health | null> {
  try {
    const response = await fetch(`${BACKEND_URL}/health`, {
      signal: AbortSignal.timeout(5000),
    });
    // 503 still carries a valid body describing what is down.
    if (!response.ok && response.status !== 503) return null;
    return (await response.json()) as Health;
  } catch {
    return null;
  }
}
