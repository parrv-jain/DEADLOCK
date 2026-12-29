import type { AnswerType } from "@/lib/api/schema";

const RUPEES = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 0,
  maximumFractionDigits: 2,
});

export function rupees(paise: number): string {
  return RUPEES.format(paise / 100);
}

export function count(value: number, one: string, many = `${one}s`): string {
  return `${value} ${value === 1 ? one : many}`;
}

export function answerText(value: boolean | number | undefined): string {
  if (value === undefined) return "Not answered";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return String(value);
}

/** Digits only, up to the three that the API accepts. Null if it is not a valid answer. */
export function parseNumberAnswer(text: string): number | null {
  return /^\d{1,3}$/.test(text.trim()) ? Number(text) : null;
}

/** Rupees as typed, such as "150" or "150.50", in paise. Null if it is not an amount. */
export function parseRupees(text: string): number | null {
  const match = /^(\d{1,7})(?:\.(\d{1,2}))?$/.exec(text.trim());
  if (!match) return null;
  return Number(match[1]) * 100 + Number((match[2] ?? "").padEnd(2, "0"));
}

export function parseCount(text: string): number | null {
  return /^\d{1,4}$/.test(text.trim()) ? Number(text) : null;
}

export function isAnswered(
  type: AnswerType | null,
  value: boolean | number | undefined,
): boolean {
  return typeof value === (type === "number" ? "number" : "boolean");
}

/** The API joins a question and its answer with a colon, as in "Registered?: yes". */
export function question(text: string): string {
  return text.replaceAll("?:", "?");
}

export function list(names: string[], joiner = "and"): string {
  if (names.length < 2) return names.join("");
  return `${names.slice(0, -1).join(", ")} ${joiner} ${names.at(-1)}`;
}

/** Calendar date from the API, without a time zone shifting it to the day before. */
export function date(iso: string): string {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });
}

/** Today's date at the offices, as the backend counts it. */
export function today(): string {
  return new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
}
