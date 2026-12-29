/** What can be done with a step or with an application in progress. */
export type StepAction =
  | "start"
  | "progress"
  | "stop"
  | "recovered"
  | "refused"
  | "requirements"
  | "source";

/** By route, because an application in progress need not be a step of the plan. */
export type OpenStep = { action: StepAction; route: string };
export type OnAction = (action: StepAction, route: string) => void;
