"use client";

import {
  ChevronDown,
  ChevronRight,
  CircleCheck,
  CircleX,
  PencilLine,
  Search,
  UserCheck,
  type LucideIcon,
} from "lucide-react";
import { useId, useState, type ReactNode } from "react";

import { ModeBanner } from "@/components/mode-banner";
import { Button } from "@/components/ui/button";
import { RuleDetails } from "@/components/rules/rule-details";
import {
  IconTile,
  Loading,
  Notice,
  Panel,
  Problem,
  Status,
  type TileTone,
} from "@/components/ui/basics";
import { paths } from "@/lib/api/client";
import type {
  Catalogue,
  RuleInfo,
  RuleList,
  RuleStatus,
} from "@/lib/api/schema";
import { count } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { RULE_STATUS, type Tone } from "@/lib/labels";
import {
  CATEGORIES,
  categoryOf,
  filterRules,
  NO_FILTER,
  type Category,
  type RuleFilter,
} from "@/lib/rules";
import { cn } from "@/lib/utils";

const TONES: Record<RuleStatus, Tone> = {
  draft: "pending",
  review_ready: "neutral",
  verified: "good",
  stale: "pending",
  rejected: "blocked",
};

const TILES: {
  status: RuleStatus;
  title: string;
  icon: LucideIcon;
  tone: TileTone;
  text: string;
}[] = [
  {
    status: "verified",
    title: "Verified",
    icon: CircleCheck,
    tone: "teal",
    text: "Confirmed by a person. Used in plans.",
  },
  {
    status: "review_ready",
    title: "Awaiting human review",
    icon: UserCheck,
    tone: "neutral",
    text: "Complete, but nobody has confirmed it.",
  },
  {
    status: "draft",
    title: "Unverified drafts",
    icon: PencilLine,
    tone: "amber",
    text: "Something official is still missing.",
  },
  {
    status: "rejected",
    title: "Ruled out",
    icon: CircleX,
    tone: "red",
    text: "Official pages say that it does not work.",
  },
];

export function RuleBrowser() {
  const [scenarioId, setScenarioId] = useState<string | null>(null);
  const scenarios = useApi(paths.scenarios());
  const rules = useApi(paths.rules(scenarioId));
  const catalogue = useApi(paths.documents(scenarioId));
  const id = useId();
  const chosen = scenarios.data?.scenarios.find((s) => s.id === scenarioId);
  const problem = rules.problem ?? catalogue.problem;
  return (
    <div className="mt-8 space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <label htmlFor={id} className="font-bold">
          Show
        </label>
        <select
          id={id}
          value={scenarioId ?? ""}
          onChange={(event) => setScenarioId(event.target.value || null)}
          className="h-11 max-w-full rounded-lg border border-input bg-card px-3"
        >
          <option value="">Real rules (Delhi and national)</option>
          <optgroup label="Fictional rules of a demonstration">
            {scenarios.data?.scenarios.map((scenario) => (
              <option key={scenario.id} value={scenario.id}>
                {scenario.title}
              </option>
            ))}
          </optgroup>
        </select>
      </div>
      {/* Real rules get their own notice below, with the number that is verified. */}
      {scenarioId && <ModeBanner mode="demo" scenario={chosen ?? null} />}
      {problem ? (
        <Problem
          problem={problem}
          onRetry={() => {
            rules.retry();
            catalogue.retry();
          }}
        />
      ) : rules.data && catalogue.data ? (
        <Rules
          key={scenarioId}
          listing={rules.data}
          catalogue={catalogue.data}
        />
      ) : (
        <Loading>Loading rules…</Loading>
      )}
    </div>
  );
}

export function Rules({
  listing,
  catalogue,
}: {
  listing: RuleList;
  catalogue: Catalogue;
}) {
  const names = new Map(
    [
      ...catalogue.documents,
      ...catalogue.evidence,
      ...catalogue.questions,
      ...catalogue.benefits,
    ].map((item) => [item.id, item.name]),
  );
  const nameOf = (item: string) => names.get(item) ?? item;
  const searchId = useId();
  const [filter, setFilter] = useState<RuleFilter>(NO_FILTER);
  /** Groups that the user opened or closed. All others follow the filter. */
  const [toggled, setToggled] = useState<Record<string, boolean>>({});
  const { counts, mode } = listing;
  const all = [...listing.rules, ...listing.rejected];
  const shown = filterRules(listing.rules, filter);
  const rejected = filterRules(listing.rejected, filter);
  const groups = new Map<string, RuleInfo[]>();
  for (const rule of shown) {
    groups.set(rule.obtains_name, [
      ...(groups.get(rule.obtains_name) ?? []),
      rule,
    ]);
  }
  const filtered = Object.values(filter).some(Boolean);
  const isOpen = (name: string) =>
    toggled[name] ?? (filtered || groups.size <= 3);
  const allOpen = [...groups.keys()].every(isOpen);
  const change = (changes: Partial<RuleFilter>) => {
    setToggled({});
    setFilter({ ...filter, ...changes });
  };
  return (
    <>
      {mode === "verified" && counts.verified === 0 && (
        <Notice
          tone="pending"
          title={`None of the ${counts.total} real routes is verified yet`}
        >
          They were researched on official pages, but nobody has confirmed them.
          Treat each one as a lead, and check it with the office before you act.
        </Notice>
      )}
      {mode === "verified" &&
        counts.verified > 0 &&
        counts.verified < counts.total && (
          <Notice
            tone="pending"
            title={`${counts.verified} of ${counts.total} real routes verified so far`}
          >
            Only these enter a plan. Treat every other one as a lead, and check
            it with the office before you act.
          </Notice>
        )}
      {mode === "verified" && (
        <p className="max-w-3xl text-muted-foreground">
          {listing.notice} DEADLOCK is not a government service. Rules, fees and
          times change, and the office always decides. Confirm them on the
          official page linked with each route.
        </p>
      )}
      {mode === "verified" ? (
        <ul
          aria-label="Routes by status"
          className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"
        >
          {TILES.map(({ status, title, icon, tone, text }) => (
            <li
              key={status}
              className="flex items-start gap-3 rounded-xl border bg-card p-4 shadow-card"
            >
              <IconTile icon={icon} tone={tone} />
              <div>
                <p className="font-bold">
                  <span className="block text-2xl leading-tight tabular-nums">
                    {status === "rejected"
                      ? listing.rejected.length
                      : counts[status]}
                  </span>{" "}
                  {title}
                </p>
                <p className="text-sm text-muted-foreground">{text}</p>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-muted-foreground">
          {count(counts.total, "route")}: {counts.verified} verified,{" "}
          {count(counts.draft, "unverified draft")}. “Verified” here is part of
          the fiction.
        </p>
      )}
      {counts.stale > 0 && (
        <p>
          {count(counts.stale, "route")}{" "}
          {counts.stale === 1 ? "was" : "were"} checked too long ago, and{" "}
          {counts.stale === 1 ? "is" : "are"} out of date.
        </p>
      )}
      {all.length > 0 && (
        <Panel
          aria-label="Find a route"
          className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
        >
          <div className="relative sm:col-span-2 lg:col-span-4">
            <label htmlFor={searchId} className="text-sm font-bold">
              Search
            </label>
            <Search
              className="pointer-events-none absolute bottom-3 left-3 size-5 text-muted-foreground"
              aria-hidden
            />
            <input
              id={searchId}
              type="search"
              value={filter.search}
              autoComplete="off"
              placeholder="Document, route or office"
              onChange={(event) => change({ search: event.target.value })}
              className="mt-1 h-11 w-full rounded-lg border border-input bg-card pr-3 pl-10"
            />
          </div>
          {mode === "verified" && (
            <Filter
              label="Category"
              value={filter.category}
              options={(Object.keys(CATEGORIES) as Category[])
                .filter((key) => all.some((rule) => categoryOf(rule) === key))
                .map((key) => [key, CATEGORIES[key]])}
              onChange={(category) => change({ category })}
            />
          )}
          <Filter
            label="Document"
            value={filter.document}
            options={[
              ...new Map(all.map((rule) => [rule.obtains, rule.obtains_name])),
            ]}
            onChange={(document) => change({ document })}
          />
          <Filter
            label="Area"
            value={filter.jurisdiction}
            options={[
              ["national", "All of India"],
              ["delhi", "Delhi only"],
            ]}
            onChange={(jurisdiction) => change({ jurisdiction })}
          />
          <Filter
            label="Status"
            value={filter.status}
            options={(Object.keys(RULE_STATUS) as RuleStatus[])
              .filter((status) => all.some((rule) => rule.status === status))
              .map((status) => [status, RULE_STATUS[status]])}
            onChange={(status) => change({ status })}
          />
        </Panel>
      )}
      <div className="flex min-h-11 flex-wrap items-center justify-between gap-3">
        <p role="status" className="font-semibold">
          {count(shown.length + rejected.length, "route")} shown
        </p>
        <div className="flex flex-wrap gap-2">
          {filtered && (
            <Button variant="outline" size="sm" onClick={() => change(NO_FILTER)}>
              Clear the search
            </Button>
          )}
          {groups.size > 0 && (
            <Button
              variant="outline"
              size="sm"
              onClick={() =>
                setToggled(
                  Object.fromEntries(
                    [...groups.keys()].map((name) => [name, !allOpen]),
                  ),
                )
              }
            >
              {allOpen ? "Close all groups" : "Open all groups"}
            </Button>
          )}
        </div>
      </div>
      {shown.length + rejected.length === 0 && (
        <Notice
          title={
            all.length ? "No route matches" : "There are no rules to show"
          }
        >
          {all.length > 0 && "Search for something else, or choose “All” in one of the lists above."}
        </Notice>
      )}
      {[...groups].map(([name, rules]) => (
        <Group
          key={name}
          name={name}
          rules={rules}
          open={isOpen(name)}
          onToggle={() =>
            setToggled((before) => ({ ...before, [name]: !isOpen(name) }))
          }
        >
          {rules.map((rule) => (
            <RuleEntry key={rule.id} rule={rule} nameOf={nameOf} />
          ))}
        </Group>
      ))}
      {rejected.length > 0 && (
        <Panel>
          <h2 className="text-xl font-bold">Looks like a way, but is not</h2>
          <p className="mt-1 text-muted-foreground">
            Official pages rule these out. They are never used or offered.
          </p>
          <div className="mt-2 divide-y">
            {rejected.map((rule) => (
              <RuleEntry key={rule.id} rule={rule} nameOf={nameOf} />
            ))}
          </div>
        </Panel>
      )}
    </>
  );
}

/** One document with its routes. Closed groups say how many there are and in which state. */
function Group({
  name,
  rules,
  open,
  onToggle,
  children,
}: {
  name: string;
  rules: RuleInfo[];
  open: boolean;
  onToggle: () => void;
  children: ReactNode;
}) {
  const id = useId();
  const states = (Object.keys(RULE_STATUS) as RuleStatus[])
    .map((status) => ({
      status,
      amount: rules.filter((rule) => rule.status === status).length,
    }))
    .filter(({ amount }) => amount > 0);
  return (
    <section className="rounded-xl border bg-card shadow-card">
      <h2>
        <button
          type="button"
          aria-expanded={open}
          aria-controls={id}
          onClick={onToggle}
          className="flex min-h-14 w-full cursor-pointer flex-wrap items-center gap-x-4 gap-y-2 rounded-xl px-4 py-3 text-left hover:bg-muted sm:px-6"
        >
          <ChevronDown
            className={cn(
              "size-5 shrink-0 text-teal transition-transform",
              !open && "-rotate-90",
            )}
            aria-hidden
          />
          <span className="min-w-0 flex-1 basis-48 text-lg font-bold">
            {name}
            <span className="block text-sm font-normal text-muted-foreground">
              {count(rules.length, "route")}
            </span>
          </span>
          {!open &&
            states.map(({ status, amount }) => (
              <Status key={status} tone={TONES[status]}>
                {amount} {RULE_STATUS[status].toLowerCase()}
                {status === "draft" && amount > 1 && "s"}
              </Status>
            ))}
        </button>
      </h2>
      <div id={id} hidden={!open} className="divide-y border-t px-4 sm:px-6">
        {children}
      </div>
    </section>
  );
}

function RuleEntry({
  rule,
  nameOf,
}: {
  rule: RuleInfo;
  nameOf: (item: string) => string;
}) {
  return (
    <details className="group py-1">
      <summary className="flex min-h-12 cursor-pointer flex-wrap items-center gap-x-4 gap-y-1 py-2">
        <ChevronRight
          className="size-5 shrink-0 text-teal transition-transform group-open:rotate-90"
          aria-hidden
        />
        <span className="min-w-0 flex-1 basis-48 font-semibold group-open:font-bold">
          {rule.title}
        </span>
        <Status tone={TONES[rule.status]}>{RULE_STATUS[rule.status]}</Status>
      </summary>
      <div className="pb-4">
        <RuleDetails rule={rule} nameOf={nameOf} />
      </div>
    </details>
  );
}

function Filter<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T | "";
  options: [T, string][];
  onChange: (value: T | "") => void;
}) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="text-sm font-bold">
        {label}
      </label>
      <select
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value as T | "")}
        className="mt-1 h-11 w-full rounded-lg border border-input bg-card px-3"
      >
        <option value="">All</option>
        {options.map(([option, text]) => (
          <option key={option} value={option}>
            {text}
          </option>
        ))}
      </select>
    </div>
  );
}
