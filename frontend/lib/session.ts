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
  HistoricalPlan,
  Plan,
  PlanResponse,
  Preferences,
  ReplanRequest,
  ReplanResponse,
  SavedCase,
  SavedPlanCheck,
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
  /** The saved case that these answers belong to. Confirming them changes it. */
  editing: Editing | null;
};

/** `gone`: it cannot be opened any more, so confirming makes a plan in this tab only. */
export type Editing = { id: string; revision: number; gone: boolean };

export type LogEntry = { label: string; headline: string; notes: string[] };

/** Where the plan is saved, and which state of it this tab shows. Contains no secret. */
export type SavedRef = {
  id: string;
  revision: number;
  version: number;
  updatedAt: string;
  expiresAt: string;
  check: SavedPlanCheck;
  /** It cannot be opened any more: deleted, expired, or the cookie is lost. */
  gone: boolean;
  /** Another tab changed it, and this one has just caught up. */
  changedElsewhere: boolean;
};

export type Session = {
  incident: Incident | null;
  scenario: ScenarioRef | null;
  response: PlanResponse;
  /** The last replanning, until dismissed. */
  latest:
    (Pick<ReplanResponse, "changes" | "previous"> & { label: string }) | null;
  log: LogEntry[];
  /** Null while the plan exists only in this tab. */
  saved: SavedRef | null;
};

export type State = {
  /** False until the browser's storage has been read. */
  ready: boolean;
  draft: Draft;
  session: Session | null;
  /** What is being worked on. While set, no other request is started. */
  pending: string | null;
  problem: ApiProblem | null;
  /** Why the saved case could not be compared with the copy in this tab. */
  unchecked: ApiProblem | null;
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
      in_progress: [],
    },
    preferences: {
      objective: "fastest",
      weights: { time: 1, cost: 1, visits: 1 },
    },
    chosen: [],
    editing: null,
  };
}

function savedRef(saved: SavedCase): SavedRef | null {
  return (
    saved.plan && {
      id: saved.id,
      revision: saved.revision,
      version: saved.plan.version,
      updatedAt: saved.updated_at,
      expiresAt: saved.expires_at,
      check: saved.plan.check,
      gone: false,
      changedElsewhere: false,
    }
  );
}

/** What the server has saved is what the tab shows. */
function sessionOf(
  saved: SavedCase,
  more: Partial<Pick<Session, "latest" | "log">> = {},
): Session {
  if (!saved.plan) throw new Error("A saved case without a plan");
  return {
    incident: saved.incident,
    scenario:
      saved.scenario_id === null
        ? null
        : {
            id: saved.scenario_id,
            title: saved.scenario_title ?? saved.scenario_id,
          },
    response: saved.plan.response,
    latest: null,
    log: [],
    saved: savedRef(saved),
    ...more,
  };
}

/** Fills in what a copy from before an update of this app does not have yet. */
function upToDate(response: PlanResponse): PlanResponse {
  const { case: current, board, result } = response;
  const plan = (old: Plan): Plan => ({ ...old, open_ended: old.open_ended ?? [] });
  return {
    ...response,
    case: { ...current, in_progress: current.in_progress ?? [] },
    board: { ...board, in_progress: board.in_progress ?? [] },
    result: {
      ...result,
      plan: result.plan && plan(result.plan),
      alternatives: result.alternatives.map(plan),
    },
    progress: response.progress ?? [],
    checklist: response.checklist ?? null,
    counted_from: response.counted_from ?? null,
  };
}

const INITIAL: State = {
  ready: false,
  draft: emptyDraft(),
  session: null,
  pending: null,
  problem: null,
  unchecked: null,
  ...NOTHING_DESCRIBED,
};

type Storage = Pick<globalThis.Storage, "getItem" | "setItem" | "removeItem">;

export function createSessionStore(client: Api, storage: () => Storage | null) {
  let state = INITIAL;
  /** Changes on reset, so that a late reply cannot bring an old session back. */
  let generation = 0;
  /** The ID of a request without a confirmed answer. Trying again must not count twice. */
  let unanswered: { content: string; id: string } | null = null;
  /** The tab has just received the saved case, so there is no need to ask again. */
  let fresh = false;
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
        const empty = emptyDraft();
        const draft = {
          ...empty,
          ...saved.draft,
          case: { ...empty.case, ...saved.draft.case },
        };
        const session = saved.session
          ? {
              ...saved.session,
              response: upToDate(saved.session.response),
              saved: saved.session.saved ?? null,
            }
          : null;
        return { draft, session };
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
    failed: (problem: ApiProblem) => Partial<State> = (problem) => ({ problem }),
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
      set({ ...failed(problemOf(error)), pending: null });
      return false;
    }
  }

  const problemOf = (error: unknown): ApiProblem =>
    error instanceof ApiError
      ? error.problem
      : { kind: "server", message: "Something went wrong.", details: [] };

  function requestId(content: unknown): string {
    const text = JSON.stringify(content);
    if (unanswered?.content !== text) {
      unanswered = { content: text, id: crypto.randomUUID() };
    }
    return unanswered.id;
  }

  /** Remembers that the saved case has gone. The copy in this tab stays until the user decides. */
  function markGone(id: string): Partial<State> {
    const { session, draft } = state;
    return {
      ...(session?.saved?.id === id && {
        session: { ...session, saved: { ...session.saved, gone: true } },
      }),
      ...(draft.editing?.id === id && {
        draft: { ...draft, editing: { ...draft.editing, gone: true } },
      }),
    };
  }

  /** Like `run`, for one saved case. */
  function runSaved<T>(
    id: string,
    label: string,
    request: () => Promise<T>,
    apply: (reply: T) => Partial<State>,
  ) {
    return run(
      label,
      request,
      (reply) => {
        unanswered = null;
        fresh = true;
        return { unchecked: null, ...apply(reply) };
      },
      (problem) => ({
        problem,
        ...(problem.kind === "gone" && markGone(id)),
      }),
    );
  }

  /** Makes a new plan of a saved case, and says how it differs from the one shown before. */
  async function planAgain(id: string, before: number | null) {
    const saved = await client.saved.plan(id);
    const comparison =
      before === null || before === saved.plan?.version
        ? null
        : await client
            .get(paths.savedPlan(id, before))
            // The plan is saved. Without the comparison only the summary of changes is missing.
            .then((old: HistoricalPlan) => old.comparison, () => null);
    return { saved, comparison };
  }

  function planned(
    { saved, comparison }: Awaited<ReturnType<typeof planAgain>>,
    label: string,
  ): Session {
    const log = state.session?.saved?.id === saved.id ? state.session.log : [];
    if (!comparison) return sessionOf(saved, { log });
    return sessionOf(saved, {
      latest: { label, ...comparison },
      log: [...log, entry(label, saved.plan!.response, comparison.changes)],
    });
  }

  function entry(
    label: string,
    response: PlanResponse,
    changes?: ReplanResponse["changes"],
  ): LogEntry {
    return {
      label,
      headline: response.result.headline,
      notes: changes?.notifications.map((note) => note.text) ?? [],
    };
  }

  /** Changes the saved answers, then plans. The answers stay saved if the planning fails. */
  function confirmSaved(draft: Draft, { id, revision }: Editing) {
    const shown = state.session?.saved;
    const before = shown?.id === id ? shown.version : null;
    return runSaved(
      id,
      "Saving your answers and planning again",
      async () => {
        const saved = await client.saved.update(id, {
          case: draft.case,
          preferences: draft.preferences,
          incident: draft.incident,
          based_on: revision,
        });
        try {
          return { ...(await planAgain(id, before)), problem: null };
        } catch (error) {
          return { saved, comparison: null, problem: problemOf(error) };
        }
      },
      ({ problem, ...reply }) => ({
        session: planned(reply, "Changed your answers"),
        draft: emptyDraft(),
        problem,
      }),
    );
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
            editing: null,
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
          editing: null,
        },
        problem: null,
        ...NOTHING_DESCRIBED,
      });
    },

    /** The user has checked the answers. Nothing is planned before this. */
    confirm() {
      const { draft } = state;
      if (draft.editing && !draft.editing.gone) {
        return confirmSaved(draft, draft.editing);
      }
      return run(
        "Working out your recovery plan",
        () => client.plan({ case: draft.case, preferences: draft.preferences }),
        (response) => ({
          session: {
            incident: draft.incident,
            scenario: draft.scenario,
            response,
            latest: null,
            log: [entry("First plan", response)],
            saved: null,
          },
          ...(draft.editing && { draft: { ...draft, editing: null } }),
        }),
      );
    },

    send(event: ReplanEvent, label: string) {
      const { session } = state;
      if (!session) return Promise.resolve(false);
      const { saved } = session;
      if (saved) {
        if (saved.gone || !saved.check.is_current) return Promise.resolve(false);
        const body = { event, based_on: saved.version };
        return runSaved(
          saved.id,
          "Saving this and updating your plan",
          () =>
            client.saved.record(saved.id, {
              ...body,
              request_id: requestId([saved.id, body]),
            }),
          ({ saved: after, changes, previous }) => ({
            session: sessionOf(after, {
              latest: { label, changes, previous },
              log: [
                ...session.log,
                entry(label, after.plan!.response, changes),
              ],
            }),
          }),
        );
      }
      const { case: current, preferences } = session.response;
      return run(
        "Updating your plan",
        () => client.replan({ case: current, preferences, event }),
        ({ changes, previous, ...response }) => ({
          session: {
            ...session,
            response,
            latest: { label, changes, previous },
            log: [...session.log, entry(label, response, changes)],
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
          editing: session.saved && !session.saved.gone
            ? {
                id: session.saved.id,
                revision: session.saved.revision,
                gone: false,
              }
            : null,
        },
        problem: null,
        ...NOTHING_DESCRIBED,
      });
    },

    /** Leaves the saved case as it is. */
    cancelEditing() {
      set({ draft: emptyDraft(), problem: null, ...NOTHING_DESCRIBED });
    },

    /** The user has read what is stored, and asked for it. */
    saveCase() {
      const { session } = state;
      if (!session || session.saved) return Promise.resolve(false);
      const { incident, response } = session;
      const body = {
        case: response.case,
        preferences: response.preferences,
        incident,
      };
      return run(
        "Saving your case",
        () => client.saved.save({ ...body, request_id: requestId(body) }),
        (saved) => {
          unanswered = null;
          fresh = true;
          const { latest, log } = session;
          return { session: sessionOf(saved, { latest, log }), unchecked: null };
        },
      );
    },

    /** Shows the newest state of a saved case, in place of what this tab had. */
    openSaved(id: string) {
      return runSaved(
        id,
        "Opening your case",
        async () => {
          const saved = await client.get(paths.savedCase(id));
          return saved.plan ? saved : client.saved.plan(id);
        },
        (saved) => ({
          session: sessionOf(saved),
          ...(state.draft.editing?.id === id && { draft: emptyDraft() }),
        }),
      );
    },

    /** Compares the copy in this tab with what is saved. Quiet: other work goes first. */
    async refreshSaved(asked = false) {
      const shown = state.session?.saved;
      if (!shown || shown.gone || state.pending) return;
      if (fresh && !asked) {
        fresh = false;
        return;
      }
      const started = generation;
      const isStillShown = () =>
        started === generation &&
        !state.pending &&
        state.session?.saved === shown;
      try {
        const saved = await client.get(paths.savedCase(shown.id));
        if (!isStillShown()) return;
        const same =
          saved.revision === shown.revision &&
          saved.plan?.version === shown.version;
        const { latest, log } = state.session!;
        const next = sessionOf(saved, { latest: same ? latest : null, log });
        set({
          unchecked: null,
          session: {
            ...next,
            saved: { ...next.saved!, changedElsewhere: !same },
          },
        });
      } catch (error) {
        if (!isStillShown()) return;
        const problem = problemOf(error);
        set(
          problem.kind === "gone"
            ? { unchecked: null, ...markGone(shown.id) }
            : { unchecked: problem },
        );
      }
    },

    /** Plans the same answers with the current rules, from today on. Earlier plans stay. */
    remakePlan() {
      const { session } = state;
      if (!session) return Promise.resolve(false);
      const { saved } = session;
      if (!saved) {
        const { case: current, preferences } = session.response;
        return run(
          "Making a new plan",
          () => client.plan({ case: current, preferences }),
          (response) => ({
            session: {
              ...session,
              response,
              latest: null,
              log: [...session.log, entry("Made a new plan", response)],
            },
          }),
        );
      }
      return runSaved(
        saved.id,
        "Making a new plan",
        () => planAgain(saved.id, saved.version),
        (reply) => ({ session: planned(reply, "Made a new plan") }),
      );
    },

    /** For good. Also removes the copy in this tab. */
    deleteSaved(id: string) {
      return runSaved(
        id,
        "Deleting your case",
        () => client.saved.remove(id),
        () => ({
          ...(state.session?.saved?.id === id && { session: null }),
          ...(state.draft.editing?.id === id && { draft: emptyDraft() }),
        }),
      );
    },

    /** Only when the user asks for it: goes on with the copy in this tab, which is not saved. */
    keepInTab() {
      const { session } = state;
      if (session?.saved) {
        set({
          session: { ...session, saved: null },
          problem: null,
          unchecked: null,
        });
      }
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
