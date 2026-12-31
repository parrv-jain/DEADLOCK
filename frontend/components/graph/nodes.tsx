import {
  CircleHelp,
  FileText,
  Flag,
  HandHeart,
  Merge,
  Paperclip,
  Repeat,
  Stamp,
  type LucideIcon,
} from "lucide-react";

import type { GraphNode } from "@/lib/api/schema";
import { question } from "@/lib/format";
import type { NodeTone } from "@/lib/graph-view";
import { cn } from "@/lib/utils";

export type NodeData = {
  node: GraphNode;
  tone: NodeTone;
  state: string;
  logic: string | null;
};

export type Kind =
  | "document"
  | "evidence"
  | "benefit"
  | "route"
  | "group"
  | "condition"
  | "goal";

export const KINDS: Record<
  Kind,
  { label: string; icon: LucideIcon; shape: string }
> = {
  goal: { label: "Your goal", icon: Flag, shape: "rounded-full px-5" },
  document: { label: "Document", icon: FileText, shape: "rounded-lg" },
  evidence: { label: "Evidence", icon: Paperclip, shape: "rounded-lg" },
  benefit: { label: "Benefit", icon: HandHeart, shape: "rounded-lg" },
  route: { label: "Route", icon: Stamp, shape: "rounded-none border-l-8" },
  group: {
    label: "Requirement",
    icon: Merge,
    shape: "rounded-2xl border-dotted",
  },
  condition: {
    label: "Condition",
    icon: CircleHelp,
    shape: "rounded-2xl border-dashed",
  },
};

export const TONE_STYLES: Record<NodeTone, string> = {
  held: "border-teal bg-teal text-white",
  running: "border-dashed border-amber bg-card text-ink",
  ready: "border-teal bg-teal-soft text-ink",
  later: "border-amber bg-amber-soft text-ink",
  blocked: "border-red bg-red-soft text-ink",
  deadlock: "border-red bg-red text-white",
  unverified: "border-plum bg-plum-soft text-ink",
  unused: "border-input bg-muted text-muted-foreground",
};

export function kindOf(node: GraphNode): Kind {
  if (node.type !== "item") return node.type;
  if (node.item_kind === "evidence" || node.item_kind === "benefit") {
    return node.item_kind;
  }
  return "document";
}

export const NODE_WIDTH = 224;

/** Reserved height: labels wrap at about 24 characters, up to three lines. */
export function nodeHeight(node: GraphNode, logic: string | null): number {
  const lines = Math.min(3, Math.ceil(node.label.length / 22));
  return 66 + lines * 19 + (logic ? 18 : 0);
}

export function NodeBox({ data }: { data: NodeData }) {
  const { node, tone, state, logic } = data;
  const { icon: Icon, shape, label } = KINDS[kindOf(node)];
  return (
    <div
      className={cn(
        "flex h-full w-full flex-col justify-center border-2 px-3 text-left text-[15px] leading-[19px]",
        shape,
        TONE_STYLES[tone],
      )}
    >
      <p className="flex items-center gap-1.5 text-[13px]">
        <Icon className="size-3.5 shrink-0" aria-hidden />
        <span className="truncate">{label}</span>
        {node.in_cycle && !node.in_deadlock && (
          <Repeat
            className="ml-auto size-4 shrink-0"
            aria-label="Part of a loop with a way out"
          />
        )}
      </p>
      <p className="line-clamp-3 font-bold">{question(node.label)}</p>
      {logic && <p className="text-[13px] font-semibold">{logic}</p>}
      <p className="truncate text-[13px]">{state}</p>
    </div>
  );
}
