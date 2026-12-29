/**
 * Everything the app remembers, in one store outside React so that it can be tested alone.
 * The API is stateless: this store holds the case and swaps it for the one each reply returns.
 */
import {
  ApiError,
  api,
  paths,
  type Api,
  type ApiProblem,
} from "@/lib/api/client";
import type {
  CaseState,
  ExampleCaseInfo,
  ExtractResponse,
  PlanResponse,
  Preferences,
  ReplanRequest,
  ReplanResponse,
} from "@/lib/api/schema";
import { applyReview, startReview, type Review } from "@/lib/review";
import { firstOpenStep } from "@/lib/wizard";

export type ReplanEvent = ReplanRequest["event"];
export type Incident = "flood" | "fire" | "theft" | "other";
export type ScenarioRef = { id: string; title: string };

export type Method = "describe" | "manual";
export type Chosen = "area" | "objective";

/** Answers in the wizard, before anything is confirmed. */
export type Draft = {
  step: number;
  method: Method | null;
  incident: Incident | null;
  scenario: ScenarioRef | null;
  case: CaseState;
  preferences: Preferences;
  /** Answers that have a default value, once the user has really chosen them. */
  chosen: Chosen[];
};

export type LogEntry = { label: string; headline: string; notes: string[] };

export type Session = {
  incident: Incident | null;
  scenario: ScenarioRef | null;
  response: PlanResponse;
  /** The last replanning, until dismissed. */
  latest:
    (Pick<ReplanResponse, "changes" | "previous"> & { label: string }) | null;
  log: LogEntry[];
};

export type State = {
  /** False until the browser's storage has been read. */
  ready: boolean;
  draft: Draft;
  session: Session | null;
  /** What is being worked on. While set, no other request is started. */
  pending: string | null;
  problem: ApiProblem | null;
  /** The user's own words and what was read from them. Only in memory, never in storage. */
  description: string;
  reading: Reading | null;
};

/** Suggestions, and what the user has made of them so far. */
export type Reading = { extraction: ExtractResponse; review: Review };

const NOTHING_DESCRIBED = { description: "", reading: null };

export const CONFIRM_STEP = 4;
export const STORAGE_KEY = "deadlock.session.v1";

export function emptyDraft(): Draft {
  return {
    step: 0,
    method: null,
    incident: null,
    scenario: null,
    case: {
      mode: "verified",
      scenario_id: null,
      jurisdiction: "delhi",
      held: [],
      facts: {},
      goals: [],
      refused_routes: [],
      history: [],
    },
    preferences: {
      objective: "fastest",
      weights: { time: 1, cost: 1, visits: 1 },
    },
    chosen: [],
  };
}

const INITIAL: State = {
  ready: false,
  draft: emptyDraft(),
  session: null,
  pending: null,
  problem: null,
  ...NOTHING_DESCRIBED,
};

type Storage = Pick<globalThis.Storage, "getItem" | "setItem" | "removeItem">;

export function createSessionStore(client: Api, storage: () => Storage | null) {
  let state = INITIAL;
  /** Changes on reset, so that a late reply cannot bring an old session back. */
  let generation = 0;
  const listeners = new Set<() => void>();

  function set(changes: Partial<State>) {
    state = { ...state, ...changes };
    if (state.ready && ("draft" in changes || "session" in changes)) save();
    listeners.forEach((listener) => listener());
  }

  function save() {
    try {
      const { draft, session } = state;
      storage()?.setItem(STORAGE_KEY, JSON.stringify({ draft, session }));
    } catch {
      // Storage can be full or switched off. The app then only forgets on reload.
    }
  }

  function restore(): Partial<State> {
    try {
      const saved = JSON.parse(storage()?.getItem(STORAGE_KEY) ?? "null");
      if (saved?.draft?.case && saved.draft.preferences) {
        const draft = { ...emptyDraft(), ...saved.draft };
        return { draft, session: saved.session ?? null };
      }
    } catch {
      // Unreadable: start fresh.
    }
    return {};
  }

  /** Runs one request at a time. On failure everything stays as it was, plus a message. */
  async function run<T>(
    label: string,
    request: () => Promise<T>,
    apply: (reply: T) => Partial<State>,
  ): Promise<boolean> {
    if (state.pending) return false;
    const started = generation;
    set({ pending: label, problem: null });
    try {
      const reply = await request();
      if (started !== generation) return false;
      set({ ...apply(reply), pending: null });
      return true;
    } catch (error) {
      if (started !== generation) return false;
      const problem: ApiProblem =
        error instanceof ApiError
          ? error.problem
          : { kind: "server", message: "Something went wrong.", details: [] };
      set({ pending: null, problem });
      return false;
    }
  }

  return {
    getState: () => state,
    getServerState: () => INITIAL,

    subscribe(listener: () => void) {
      listeners.add(listener);
      if (!state.ready) set({ ...restore(), ready: true });
      return () => void listeners.delete(listener);
    },

    updateDraft(change: (draft: Draft) => Draft) {
      set({ draft: change(state.draft), problem: null });
    },

    /** Leaves a demonstration. Nothing of it may stay. */
    startOwnCase() {
      set({ draft: emptyDraft(), problem: null, ...NOTHING_DESCRIBED });
    },

    setDescription(description: string) {
      set({ description, problem: null });
    },

    /** Asks for suggestions. The draft stays as it is until the user accepts them. */
    readDescription() {
      const { description, draft } = state;
      if (!description.trim()) return Promise.resolve(false);
      return run(
        "Reading your description",
        () => client.extract({ description, case: draft.case }),
        (extraction) => ({
          reading: {
            extraction,
            review: startReview(state.draft, extraction),
          },
        }),
      );
    },

    /** Stops waiting. A late reply is ignored. The text stays. */
    stopReading() {
      if (!state.pending) return;
      generation += 1;
      set({ pending: null });
    },

    changeReview(change: (review: Review) => Review) {
      const { reading } = state;
      if (reading) {
        set({ reading: { ...reading, review: change(reading.review) } });
      }
    },

    discardReading() {
      set({ reading: null, problem: null });
    },

    /** The user has checked the suggestions. They become answers, which are still to confirm. */
    acceptReading() {
      const { reading, draft } = state;
      if (!reading) return;
      const { extraction, review } = reading;
      if (
        extraction.mode !== draft.case.mode ||
        extraction.scenario_id !== draft.case.scenario_id
      ) {
        set({ reading: null });
        return;
      }
      const next = applyReview(draft, review);
      set({
        draft: { ...next, step: firstOpenStep(next) ?? CONFIRM_STEP },
        problem: null,
        ...NOTHING_DESCRIBED,
      });
    },

    /**
     * Fills the wizard with a demonstration and opens the confirmation step. To describe it
     * instead, the wizard starts with an empty case under the same invented rules.
     */
    loadScenario(id: string, describe = false) {
      return run(
        "Loading the demonstration",
        () => client.get(paths.scenario(id)),
        (scenario) => ({
          draft: {
            step: describe ? 0 : CONFIRM_STEP,
            method: describe ? "describe" : "manual",
            incident: null,
            scenario: { id: scenario.id, title: scenario.title },
            case: describe
              ? { ...scenario.case, held: [], facts: {}, goals: [] }
              : scenario.case,
            preferences: scenario.preferences,
            chosen: [],
          },
          ...NOTHING_DESCRIBED,
        }),
      );
    },

    /** An invented person under the real rules. From here on it is treated like an own case. */
    loadExample(example: ExampleCaseInfo) {
      set({
        draft: {
          step: CONFIRM_STEP,
          method: "manual",
          incident: example.incident,
          scenario: null,
          case: example.case,
          preferences: example.preferences,
          chosen: ["area", "objective"],
        },
        problem: null,
        ...NOTHING_DESCRIBED,
      });
    },

    /** The user has checked the answers. Nothing is planned before this. */
    confirm() {
      const { draft } = state;
      return run(
        "Working out your recovery plan",
        () => client.plan({ case: draft.case, preferences: draft.preferences }),
        (response) => ({
          session: {
            incident: draft.incident,
            scenario: draft.scenario,
            response,
            latest: null,
            log: [
              {
                label: "First plan",
                headline: response.result.headline,
                notes: [],
              },
            ],
          },
        }),
      );
    },

    send(event: ReplanEvent, label: string) {
      const { session } = state;
      if (!session) return Promise.resolve(false);
      const { case: current, preferences } = session.response;
      return run(
        "Updating your plan",
        () => client.replan({ case: current, preferences, event }),
        ({ changes, previous, ...response }) => ({
          session: {
            ...session,
            response,
            latest: { label, changes, previous },
            log: [
              ...session.log,
              {
                label,
                headline: response.result.headline,
                notes: changes.notifications.map((note) => note.text),
              },
            ],
          },
        }),
      );
    },

    /** Puts the current case back into the wizard, with past work kept. */
    editAnswers() {
      const { session } = state;
      if (!session) return;
      set({
        draft: {
          step: CONFIRM_STEP,
          method: "manual",
          incident: session.incident,
          scenario: session.scenario,
          case: session.response.case,
          preferences: session.response.preferences,
          chosen: ["area", "objective"],
        },
        problem: null,
        ...NOTHING_DESCRIBED,
      });
    },

    dismissLatest() {
      if (state.session) set({ session: { ...state.session, latest: null } });
    },

    dismissProblem() {
      set({ problem: null });
    },

    reset() {
      generation += 1;
      try {
        storage()?.removeItem(STORAGE_KEY);
      } catch {
        // Nothing was stored.
      }
      state = { ...INITIAL, ready: true, draft: emptyDraft() };
      listeners.forEach((listener) => listener());
    },
  };
}

/** Session storage: gone when the tab is closed, and never shared with other tabs. */
export const sessionStore = createSessionStore(api, () =>
  typeof window === "undefined" ? null : window.sessionStorage,
);
