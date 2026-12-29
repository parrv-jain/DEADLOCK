// Generated from the API by `python -m app.export_openapi`. Do not edit.

export type ActionChange = {
  route: string;
  title: string;
  obtains: string;
};

export type ActionStatus = "ready" | "in_progress" | "upcoming" | "completed" | "refused" | "stopped";

export type AiState = "off" | "not_configured" | "configured" | "failing";

export type AiStatus = {
  enabled: boolean;
  configured: boolean;
  available: boolean;
  real_cases: boolean;
  manual_entry: true;
  provider: string;
  max_description_characters: number;
  languages: Language[];
};

export type Ambiguity = {
  reason: AmbiguityReason;
  message: string;
  excerpt: string | null;
  items: string[];
  facts: string[];
};

export type AmbiguityReason = "unclear" | "unsure" | "no_excerpt" | "number_differs";

export type AnalyseRequest = {
  case: CaseState;
  whole_graph?: boolean;
};

export type AnalyseResponse = {
  case: CaseState;
  analysis: Analysis;
  graph: GraphView;
};

export type Analysis = {
  mode: Mode;
  dataset: Dataset;
  as_of: string;
  all_goals_achievable: boolean | null;
  held: string[];
  ready_routes: string[];
  recoverable: string[];
  unreachable: string[];
  unanswered_facts: string[];
  goals: GoalResult[];
  items: ItemResult[];
  routes: RouteResult[];
  cycles: CycleResult[];
  deadlocks: DeadlockResult[];
  notices: string[];
};

export type Answer = "met" | "unmet" | "unknown";

export type AnswerType = "yes_no" | "number";

export type ApiHealth = {
  status: "ok";
  version: string;
  official_rules: RuleCounts;
  scenarios: number;
};

export type ApplicationInProgress = {
  started_on: string;
  fee_paid: boolean;
  paid_paise: number | null;
  visits_done: number;
  time_left: TimeLeft;
  days_left: number | null;
  route: string;
  reported_on: string;
};

export type ApplicationPage = "form" | "portal" | "information";

export type ApplicationResult = "recovered" | "refused" | "stopped";

export type ApplicationStarted = {
  started_on: string;
  fee_paid: boolean;
  paid_paise: number | null;
  visits_done: number;
  time_left: TimeLeft;
  days_left: number | null;
  type: "application_started";
  route: string;
};

export type ApplicationStopped = {
  type: "application_stopped";
  route: string;
  by_mistake: boolean;
};

export type ApplyBy = "online" | "phone" | "post" | "in_person";

export type BalanceScale = {
  best: Totals;
  spread: Totals;
  weights: Weights;
  proven: boolean;
};

export type BalanceWeights = {
  time: number;
  cost: number;
  visits: number;
};

export type BlockReason = "circular" | "missing_prerequisite" | "eligibility_unknown" | "no_verified_route" | "no_known_route" | "route_refused" | "not_eligible";

export type Board = {
  do_now: string[];
  do_next: string[];
  in_progress: string[];
  on_hold: OnHoldItem[];
};

export type Bucket = "in_progress" | "do_now" | "do_next";

export type CaseState = {
  mode: Mode;
  scenario_id: string | null;
  jurisdiction: Jurisdiction;
  held: string[];
  facts: Record<string, boolean | number>;
  goals: string[];
  refused_routes: string[];
  history: PastApplication[];
  in_progress: ApplicationInProgress[];
};

export type CaseStatus = "recovered" | "under_way" | "partly_on_hold" | "on_hold" | "needs_plan";

export type Catalogue = {
  mode: Mode;
  dataset: Dataset;
  scenario_id: string | null;
  as_of: string;
  notice: string;
  documents: CatalogueItem[];
  evidence: CatalogueItem[];
  questions: CatalogueItem[];
  benefits: CatalogueItem[];
  goals: string[];
  jurisdictions: Jurisdiction[];
  objectives: Objective[];
};

export type CatalogueItem = {
  id: string;
  name: string;
  description: string | null;
  kind: ItemKind;
  form: DocumentForm | null;
  answer: AnswerType | null;
  is_goal: boolean;
  verified_routes: number;
  unverified_routes: number;
};

export type Checklist = {
  entries: ChecklistEntry[];
  blocked: Guidance[];
};

export type ChecklistEntry = {
  status: ActionStatus;
  route: string;
  title: string;
  office: string;
  apply_by: ApplyBy[];
  item: string;
  item_name: string;
  step: number | null;
  preparation: Preparation | null;
  links: OfficialLink[];
  other_routes: OtherRoute[];
  to_confirm: string[];
};

export type ClarificationQuestion = {
  id: string;
  question: string;
  question_translated: string | null;
  description: string | null;
  answer: AnswerType;
  for_goals: string[];
};

export type ConditionResult = {
  fact: string;
  description: string;
  answer: Answer;
};

export type Contradiction = {
  subject: "item" | "fact";
  id: string;
  name: string;
  reason: ContradictionReason;
  message: string;
  excerpts: string[];
  confirmed: boolean | number | null;
  stated: boolean | number | null;
};

export type ContradictionReason = "said_both" | "differs_from_confirmed" | "goal_already_held" | "does_not_fit";

export type CycleResult = {
  id: string;
  items: string[];
  routes: string[];
  example: string[];
  status: CycleStatus;
  held_members: string[];
  escape_routes: string[];
  explanation: string;
};

export type CycleStatus = "escaped" | "deadlock" | "blocked";

export type DatabaseStatus = "ok" | "not_configured" | "unavailable" | "needs_migration";

export type Dataset = "official" | "synthetic";

export type DeadlockResult = {
  id: string;
  items: string[];
  routes: string[];
  example: string[];
  possible_escapes: string[];
  explanation: string;
};

export type Difference = {
  before: number | null;
  after: number | null;
  change: number | null;
  before_is_minimum: boolean;
  after_is_minimum: boolean;
};

export type DocumentForm = "original" | "photocopy" | "digital_copy";

export type Duration = {
  days: number;
  immediate: boolean;
  post: PostalTime | null;
  basis: "official" | "estimate";
  note: string | null;
};

export type EdgeType = "option" | "requires" | "obtains" | "eligibility" | "goal";

export type EligibilityCondition = {
  fact: string;
  equals: boolean | null;
  minimum: number | null;
  maximum: number | null;
};

export type ErrorBody = {
  code: "bad_request" | "invalid_request" | "invalid_case" | "unknown_scenario" | "not_found" | "method_not_allowed" | "request_too_large" | "request_too_slow" | "too_many_requests" | "busy" | "ai_not_available" | "ai_demonstration_only" | "ai_unavailable" | "ai_timeout" | "ai_rate_limited" | "ai_quota_reached" | "ai_refused" | "ai_invalid_answer" | "origin_not_allowed" | "no_saved_cases" | "saved_case_not_found" | "saved_plan_not_found" | "saved_case_changed" | "saved_plan_outdated" | "too_many_saved_cases" | "request_reused" | "storage_unavailable" | "storage_failed" | "saved_case_unreadable" | "internal_error";
  message: string;
  details: ErrorDetail[];
};

export type ErrorDetail = {
  field: string | null;
  message: string;
};

export type ErrorResponse = {
  error: ErrorBody;
};

export type ExampleCaseInfo = {
  id: string;
  title: string;
  description: string;
  incident: IncidentType;
  case: CaseState;
  preferences: Preferences;
};

export type ExampleCaseList = {
  notice: string;
  examples: ExampleCaseInfo[];
};

export type Exclusion = "other_jurisdiction" | "not_eligible" | "refused" | "unverified" | "eligibility_unknown" | "unsupported_application";

export type ExtractRequest = {
  description: string;
  case: CaseState;
};

export type ExtractResponse = {
  mode: Mode;
  scenario_id: string | null;
  language: Language;
  incident: IncidentSuggestion | null;
  jurisdiction: JurisdictionSuggestion | null;
  preference: PreferenceSuggestion | null;
  items: ItemSuggestion[];
  facts: FactSuggestion[];
  goals: GoalSuggestion[];
  questions: ClarificationQuestion[];
  ambiguities: Ambiguity[];
  contradictions: Contradiction[];
  warnings: ExtractionWarning[];
};

export type ExtractionWarning = {
  code: ExtractionWarningCode;
  message: string;
};

export type ExtractionWarningCode = "removed_before_sending" | "language_not_tested" | "nothing_found" | "not_covered" | "no_route" | "outside_coverage" | "left_out";

export type FactCorrected = {
  type: "fact_corrected";
  fact: string;
  value: boolean | number | null;
};

export type FactSuggestion = {
  id: string;
  question: string;
  answer: AnswerType;
  value: boolean | number;
  excerpt: string;
  already_confirmed: boolean;
};

export type Fee = {
  paise: number;
  lowest_paise: number | null;
  basis: "official" | "estimate";
  note: string | null;
};

export type GoalBasis = "stated" | "lost";

export type GoalProgress = {
  item: string;
  name: string;
  state: GoalState;
};

export type GoalResult = {
  item: string;
  status: GoalStatus;
  routes: string[];
  reason: BlockReason | null;
  unlock_options: UnlockOptions | null;
  explanation: string;
};

export type GoalState = "recovered" | "planned" | "on_hold" | "open";

export type GoalStatus = "held" | "achievable" | "blocked";

export type GoalSuggestion = {
  id: string;
  name: string;
  basis: GoalBasis;
  excerpt: string;
  already_confirmed: boolean;
};

export type GoalsChanged = {
  type: "goals_changed";
  goals: string[];
};

export type GraphEdge = {
  id: string;
  source: string;
  target: string;
  type: EdgeType;
  in_deadlock: boolean;
};

export type GraphNode = {
  id: string;
  type: NodeType;
  label: string;
  status: string;
  logic: Logic | null;
  at_least: number | null;
  item_kind: ItemKind | null;
  item: string | null;
  rule: string | null;
  in_cycle: boolean;
  in_deadlock: boolean;
};

export type GraphView = {
  nodes: GraphNode[];
  edges: GraphEdge[];
};

export type GroupResult = {
  purpose: string | null;
  options: string[];
  at_least: number;
  available: string[];
  met: boolean;
};

export type Guidance = {
  item: string;
  item_name: string;
  kind: GuidanceKind;
  explanation: string;
  next_steps: string[];
  routes: UnavailableRoute[];
};

export type GuidanceKind = "deadlock" | "missing_prerequisite" | "eligibility_unknown" | "unverified_rules" | "no_known_route" | "refused" | "not_eligible" | "planner_limit";

export type Health = {
  status: "ok" | "degraded";
  database: DatabaseStatus;
};

export type HistoricalPlan = {
  plan: SavedPlanInfo;
  is_newest: boolean;
  comparison: PlanComparison | null;
};

export type HistoryEntry = {
  version: number;
  created_at: string;
  cause: PlanCause;
  event: ApplicationStarted | ProgressUpdated | ApplicationStopped | RouteRefused | ItemRecovered | ItemFound | FactCorrected | GoalsChanged | PreferencesChanged | null;
  outcome: Outcome;
  headline: string;
  totals: Totals | null;
  days_are_minimum: boolean;
  steps: number;
  goals_planned: string[];
  goals_blocked: string[];
  changes: PlanChanges | null;
  as_of: string;
  rules_version: string;
  rules_changed: boolean;
  is_newest: boolean;
};

export type HistorySummary = {
  applications: PastApplicationSummary[];
  paid_paise: number;
  visits: number;
  processing_days: number;
  has_unknown_values: boolean;
  includes_rule_values: boolean;
};

export type IncidentSuggestion = {
  value: IncidentType;
  excerpt: string;
};

export type IncidentType = "flood" | "fire" | "theft" | "other";

export type ItemFound = {
  type: "item_found";
  item: string;
};

export type ItemKind = "document" | "evidence" | "fact" | "benefit";

export type ItemMention = "have" | "lost" | "do_not_have";

export type ItemRecovered = {
  type: "item_recovered";
  item: string;
  route: string | null;
  paid_paise: number | null;
  visits: number | null;
  days: number | null;
};

export type ItemResult = {
  id: string;
  name: string;
  kind: ItemKind;
  status: ItemStatus;
  round: number | null;
  routes: string[];
  unverified_leads: string[];
  reason: BlockReason | null;
  root_causes: string[];
  deadlocks: string[];
  explanation: string;
};

export type ItemStatus = "held" | "in_progress" | "recoverable_now" | "recoverable_later" | "blocked";

export type ItemSuggestion = {
  id: string;
  name: string;
  kind: ItemKind;
  form: DocumentForm | null;
  status: ItemMention;
  excerpt: string;
  already_confirmed: boolean;
};

export type Jurisdiction = "national" | "delhi";

export type JurisdictionSuggestion = {
  value: Jurisdiction;
  excerpt: string;
};

export type Language = "en" | "hi" | "hinglish" | "other";

export type LinkKind = "form" | "portal" | "information" | "evidence";

export type Logic = "any" | "all" | "at_least";

export type Mode = "verified" | "demo";

export type MovedAction = {
  route: string;
  title: string;
  obtains: string;
  number_before: number;
  number_after: number;
  start_day_before: number;
  start_day_after: number;
  order_in_day_before: number;
  order_in_day_after: number;
  bucket_before: Bucket;
  bucket_after: Bucket;
};

export type NodeType = "item" | "group" | "route" | "condition" | "goal";

export type Notification = {
  kind: NotificationKind;
  text: string;
};

export type NotificationKind = "goal_reached" | "goal_unlocked" | "goal_blocked" | "actions_removed" | "actions_added" | "order_changed" | "progress" | "estimate_changed" | "no_plan" | "no_change";

export type Objective = "fastest" | "cheapest" | "fewest_visits" | "balanced";

export type OfficialLink = {
  kind: LinkKind;
  url: string;
  title: string;
  authority: string | null;
  checked_on: string | null;
  is_lead: boolean;
};

export type OnHoldItem = {
  item: string;
  name: string;
  reason: BlockReason;
  explanation: string;
  deadlocks: string[];
  unverified_leads: string[];
  unlock_options: UnlockOptions | null;
};

export type OptionState = "available" | "in_progress" | "planned" | "obtainable" | "unanswered" | "missing";

export type OtherRoute = {
  route: string;
  title: string;
  office: string;
  status: RouteStatus;
  rule_status: RuleStatus;
  why_not: string | null;
};

export type Outcome = "complete" | "partial" | "blocked" | "nothing_to_do" | "time_limit" | "failed";

export type PastApplication = {
  route: string;
  result: ApplicationResult;
  paid_paise: number | null;
  visits: number | null;
  days: number | null;
};

export type PastApplicationSummary = {
  route: string;
  title: string;
  obtains: string;
  result: ApplicationResult;
  paid_paise: PastValue;
  visits: PastValue;
  days: PastValue;
};

export type PastValue = {
  value: number | null;
  basis: ValueBasis;
};

export type Plan = {
  objective: Objective;
  best_for: Objective[];
  is_complete: boolean;
  goals: string[];
  steps: PlanStep[];
  stages: Stage[];
  totals: Totals;
  processing_days: number;
  estimated: string[];
  solver: SolverReport;
  summary: string;
  trade_off: string | null;
  open_ended: string[];
};

export type PlanCause = "first" | "event" | "case_edited" | "planned_again";

export type PlanChanges = {
  removed_actions: RemovedAction[];
  added_actions: ActionChange[];
  kept_actions: string[];
  order_changed: boolean;
  moved_actions: MovedAction[];
  remaining_days: Difference;
  remaining_cost_paise: Difference;
  remaining_visits: Difference;
  same_goals_planned: boolean;
  goals_reached: string[];
  goals_unlocked: string[];
  goals_blocked: string[];
  goals_added: string[];
  goals_dropped: string[];
  notifications: Notification[];
  progress_changed: string[];
};

export type PlanComparison = {
  previous: PreviousPlan;
  changes: PlanChanges;
};

export type PlanRequest = {
  case: CaseState;
  preferences?: Preferences;
  time_limit_seconds?: number | null;
};

export type PlanResponse = {
  case: CaseState;
  preferences: Preferences;
  result: PlanResult;
  board: Board;
  graph: GraphView;
  history: HistorySummary;
  progress: ProgressSummary[];
  checklist: Checklist | null;
  counted_from: string | null;
};

export type PlanResult = {
  outcome: Outcome;
  headline: string;
  objective: Objective;
  mode: Mode;
  dataset: Dataset;
  as_of: string;
  held: string[];
  goals: string[];
  goals_already_held: string[];
  goals_blocked: string[];
  plan: Plan | null;
  alternatives: Plan[];
  solver_runs: [Objective, SolverReport][];
  balance: BalanceScale | null;
  assumptions: string[];
  notices: string[];
  problems: string[];
  analysis: Analysis;
};

export type PlanStep = {
  number: number;
  route: string;
  title: string;
  office: string;
  obtains: string;
  bucket: Bucket;
  start_day: number;
  order_in_day: number;
  finish_day: number;
  duration_days: number;
  duration_basis: "official" | "estimate";
  is_immediate: boolean;
  fee_paise: number;
  fee_lowest_paise: number | null;
  fee_basis: "official" | "estimate";
  visits: number;
  visits_basis: "official" | "estimate";
  uses: Use[];
  after: string[];
  is_goal: boolean;
  instructions: string[];
  limitations: string[];
  sources: Source[];
  rule_status: RuleStatus;
  explanation: string;
  progress: StepProgress | null;
  dates_open: boolean;
};

export type PostalTime = "included" | "extra";

export type PreferenceSuggestion = {
  value: Objective;
  excerpt: string;
};

export type Preferences = {
  objective: Objective;
  weights: BalanceWeights;
};

export type PreferencesChanged = {
  type: "preferences_changed";
  preferences: Preferences;
};

export type Preparation = {
  groups: PreparationGroup[];
  one_item_per_group: boolean;
  conditions: PreparationCondition[];
  is_ready: boolean;
};

export type PreparationCondition = {
  fact: string;
  description: string;
  answer: Answer;
};

export type PreparationGroup = {
  purpose: string | null;
  at_least: number;
  options: PreparationOption[];
  still_needed: number;
};

export type PreparationOption = {
  item: string;
  name: string;
  description: string | null;
  kind: ItemKind;
  form: DocumentForm | null;
  state: OptionState;
  step: number | null;
  chosen: boolean;
};

export type PreviousPlan = {
  outcome: Outcome;
  headline: string;
  plan: Plan | null;
};

export type ProgressSummary = {
  route: string;
  title: string;
  office: string;
  obtains: string;
  started_on: string;
  reported_on: string;
  days_so_far: number;
  time_left: TimeLeft;
  days_left: number | null;
  expected_on: string | null;
  is_overdue: boolean;
  usual_days: number | null;
  usual_days_basis: "official" | "estimate" | null;
  fee_paid: boolean;
  paid_paise: number | null;
  fee_left_paise: number | null;
  visits_done: number;
  visits_left: number | null;
  relied_on: boolean;
  note: string | null;
};

export type ProgressUpdated = {
  started_on: string;
  fee_paid: boolean;
  paid_paise: number | null;
  visits_done: number;
  time_left: TimeLeft;
  days_left: number | null;
  type: "progress_updated";
  route: string;
};

export type Readiness = {
  planning: "ok";
  database: DatabaseStatus;
  ai: AiState;
};

export type RecordEventRequest = {
  event: ApplicationStarted | ProgressUpdated | ApplicationStopped | RouteRefused | ItemRecovered | ItemFound | FactCorrected | GoalsChanged | PreferencesChanged;
  based_on: number;
  request_id: string;
};

export type RecordedEvent = {
  saved: SavedCase;
  event: ApplicationStarted | ProgressUpdated | ApplicationStopped | RouteRefused | ItemRecovered | ItemFound | FactCorrected | GoalsChanged | PreferencesChanged;
  previous: PreviousPlan;
  changes: PlanChanges;
};

export type RemovalReason = "already_held" | "refused" | "not_available" | "blocked" | "replaced" | "not_needed" | "no_plan";

export type RemovedAction = {
  route: string;
  title: string;
  obtains: string;
  reason: RemovalReason;
};

export type ReplanRequest = {
  case: CaseState;
  preferences?: Preferences;
  time_limit_seconds?: number | null;
  event: ApplicationStarted | ProgressUpdated | ApplicationStopped | RouteRefused | ItemRecovered | ItemFound | FactCorrected | GoalsChanged | PreferencesChanged;
};

export type ReplanResponse = {
  case: CaseState;
  preferences: Preferences;
  result: PlanResult;
  board: Board;
  graph: GraphView;
  history: HistorySummary;
  progress: ProgressSummary[];
  checklist: Checklist | null;
  counted_from: string | null;
  event: ApplicationStarted | ProgressUpdated | ApplicationStopped | RouteRefused | ItemRecovered | ItemFound | FactCorrected | GoalsChanged | PreferencesChanged;
  previous: PreviousPlan;
  changes: PlanChanges;
};

export type RequirementGroup = {
  purpose: string | null;
  items: string[];
  at_least: number;
};

export type RouteRefused = {
  type: "route_refused";
  route: string;
  paid_paise: number | null;
  visits: number | null;
  days: number | null;
};

export type RouteResult = {
  id: string;
  title: string;
  office: string;
  obtains: string;
  rule_status: RuleStatus;
  status: RouteStatus;
  round: number | null;
  excluded_because: Exclusion | null;
  conditions: ConditionResult[];
  groups: GroupResult[];
  one_item_per_group: boolean;
  missing: string[];
};

export type RouteStatus = "in_progress" | "ready" | "later" | "blocked" | "excluded" | "not_needed" | "needs_own_result" | "other_in_progress";

export type RuleCounts = {
  total: number;
  verified: number;
  draft: number;
  review_ready: number;
  stale: number;
  rejected: number;
};

export type RuleInfo = {
  id: string;
  title: string;
  obtains: string;
  obtains_name: string;
  jurisdiction: Jurisdiction;
  office: string;
  apply_by: ApplyBy[];
  application_url: string | null;
  application_page: ApplicationPage | null;
  status: RuleStatus;
  status_reason: string | null;
  usable_in_plans: boolean;
  verified_on: string | null;
  eligibility: EligibilityCondition[];
  requires: RequirementGroup[];
  one_item_per_group: boolean;
  fee: Fee | null;
  duration: Duration | null;
  visits: Visits | null;
  instructions: string[];
  limitations: string[];
  conflicts: string[];
  review_notes: string[];
  open_questions: string[];
  sources: Source[];
};

export type RuleList = {
  mode: Mode;
  dataset: Dataset;
  scenario_id: string | null;
  as_of: string;
  notice: string;
  counts: RuleCounts;
  rules: RuleInfo[];
  rejected: RuleInfo[];
};

export type RuleStatus = "draft" | "review_ready" | "verified" | "stale" | "rejected";

export type Running = {
  status: "ok";
};

export type SaveCaseRequest = {
  case: CaseState;
  preferences: Preferences;
  incident?: IncidentType | null;
  request_id: string;
};

export type SavedCase = {
  id: string;
  mode: Mode;
  scenario_id: string | null;
  scenario_title: string | null;
  incident: IncidentType | null;
  created_at: string;
  updated_at: string;
  expires_at: string;
  revision: number;
  case: CaseState;
  preferences: Preferences;
  plan: SavedPlanInfo | null;
};

export type SavedCaseList = {
  retention_days: number;
  most_cases: number;
  cases: SavedCaseSummary[];
};

export type SavedCaseSummary = {
  id: string;
  mode: Mode;
  scenario_title: string | null;
  incident: IncidentType | null;
  created_at: string;
  updated_at: string;
  expires_at: string;
  status: CaseStatus;
  goals: GoalProgress[];
  applications_done: number;
  applications_in_progress: number;
  steps_left: number | null;
  days_left: number | null;
  days_are_minimum: boolean;
};

export type SavedHistory = {
  entries: HistoryEntry[];
  names: Record<string, string>;
};

export type SavedPlanCheck = {
  is_current: boolean;
  case_changed: boolean;
  rules_changed: boolean;
  verifications_changed: boolean;
  changed_routes: string[];
  unusable_routes: string[];
};

export type SavedPlanInfo = {
  version: number;
  created_at: string;
  rules_version: string;
  response: PlanResponse;
  check: SavedPlanCheck;
};

export type ScenarioDetail = {
  id: string;
  title: string;
  description: string;
  held: string[];
  goals: string[];
  case: CaseState;
  preferences: Preferences;
  suggested_events: SuggestedEvent[];
  catalogue: Catalogue;
  rules: RuleInfo[];
};

export type ScenarioList = {
  dataset: "synthetic";
  notice: string;
  scenarios: ScenarioSummary[];
};

export type ScenarioSummary = {
  id: string;
  title: string;
  description: string;
  held: string[];
  goals: string[];
};

export type SolverReport = {
  status: SolverStatus;
  tie_breaks_proven: boolean;
  objective_value: number | null;
  objective_bound: number | null;
  time_limit_seconds: number;
  wall_seconds: number;
};

export type SolverStatus = "optimal" | "feasible" | "infeasible" | "unknown" | "model_invalid";

export type Source = {
  url: string;
  title: string;
  wording: string;
  authority: string | null;
  section: string | null;
  supports: Supports[];
  published_on: string | null;
  accessed_on: string | null;
  checked_on: string | null;
};

export type Stage = {
  start_day: number;
  order_in_day: number;
  routes: string[];
};

export type StepProgress = {
  days_left: number | null;
  fee_paid: boolean;
  visits_done: number;
};

export type SuggestedEvent = {
  label: string;
  event: ApplicationStarted | ProgressUpdated | ApplicationStopped | RouteRefused | ItemRecovered | ItemFound | FactCorrected | GoalsChanged | PreferencesChanged;
};

export type Supports = "result" | "eligibility" | "requires" | "fee" | "duration" | "visits" | "procedure";

export type TimeLeft = "from_rule" | "reported" | "unknown";

export type Totals = {
  elapsed_days: number;
  cost_paise: number;
  visits: number;
};

export type UnavailableRoute = {
  route: string;
  title: string;
  office: string;
  status: RouteStatus;
  rule_status: RuleStatus;
  why_not: string | null;
  item: string;
  item_name: string;
  is_lead: boolean;
  unknown_values: string[];
  open_questions: string[];
  links: OfficialLink[];
};

export type UnlockOptions = {
  sets: string[][];
  complete: boolean;
};

export type UpdateCaseRequest = {
  case: CaseState;
  preferences: Preferences;
  incident?: IncidentType | null;
  based_on: number;
};

export type Use = {
  purpose: string | null;
  items: string[];
};

export type ValueBasis = "reported" | "from_rule" | "unknown";

export type Visits = {
  count: number;
  basis: "official" | "estimate";
  note: string | null;
};

export type Weights = {
  time: number;
  cost: number;
  visits: number;
};
