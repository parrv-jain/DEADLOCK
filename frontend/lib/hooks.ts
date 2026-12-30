"use client";

import { useCallback, useEffect, useState, useSyncExternalStore } from "react";

import { ApiError, get, type ApiProblem, type Path } from "@/lib/api/client";
import { today } from "@/lib/format";
import { sessionStore } from "@/lib/session";

export function useSession() {
  return useSyncExternalStore(
    sessionStore.subscribe,
    sessionStore.getState,
    sessionStore.getServerState,
  );
}

type Loaded<T> = {
  data: T | null;
  problem: ApiProblem | null;
  retry: () => void;
};

/** Reads from the API, and again when `version` changes. Pass null to wait. */
export function useApi<T>(path: Path<T> | null, version = 0): Loaded<T> {
  const [attempt, setAttempt] = useState(0);
  const [reply, setReply] = useState<{
    key: string;
    data: T | null;
    problem: ApiProblem | null;
  } | null>(null);
  const key = `${version}:${attempt}:${path}`;

  useEffect(() => {
    if (path === null) return;
    const controller = new AbortController();
    get(path, controller.signal).then(
      (data) => setReply({ key, data, problem: null }),
      (error: unknown) => {
        if (controller.signal.aborted) return;
        const problem: ApiProblem =
          error instanceof ApiError
            ? error.problem
            : { kind: "server", message: "Something went wrong.", details: [] };
        setReply({ key, data: null, problem });
      },
    );
    return () => controller.abort();
  }, [path, key]);

  const retry = useCallback(() => setAttempt((count) => count + 1), []);
  const current = reply?.key === key ? reply : null;
  return {
    data: current?.data ?? null,
    problem: current?.problem ?? null,
    retry,
  };
}

function onReturn(listener: () => void) {
  document.addEventListener("visibilitychange", listener);
  return () => document.removeEventListener("visibilitychange", listener);
}

/** Today's date. Read again when the tab comes back into view, perhaps on another day. */
export function useToday(): string | null {
  return useSyncExternalStore(onReturn, today, () => null);
}
