"use client";

import "@xyflow/react/style.css";

import {
  Background,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
  type ReactFlowInstance,
} from "@xyflow/react";
import { LockKeyhole, Maximize2, Repeat, X } from "lucide-react";
import { useId, useMemo, useRef, useState } from "react";

import { NodeDetails } from "@/components/graph/node-details";
import {
  KINDS,
  NODE_WIDTH,
  NodeBox,
  nodeHeight,
  TONE_STYLES,
  type NodeData,
} from "@/components/graph/nodes";
import { DependencyList } from "@/components/graph/dependency-list";
import { Notice } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { Fold } from "@/components/ui/fold";
import type { GraphView, PlanResponse, RuleInfo } from "@/lib/api/schema";
import { list } from "@/lib/format";
import { layoutGraph } from "@/lib/graph-layout";
import {
  graphForGoal,
  graphForPlan,
  logicText,
  nodeState,
  TONE_LABELS,
  type NodeTone,
} from "@/lib/graph-view";
import type { NameOf } from "@/lib/view";

type FlowNode = Node<NodeData, "box">;

const MAP_COLORS: Record<NodeTone, string> = {
  held: "var(--teal)",
  running: "var(--amber)",
  ready: "#8fc4bd",
  later: "#e0b569",
  blocked: "#dd9a91",
  deadlock: "var(--red)",
  unverified: "#b8a2d1",
  unused: "#c3c2ba",
};

function BoxNode({ data }: NodeProps<FlowNode>) {
  return (
    <>
      <Handle
        type="target"
        position={Position.Left}
        isConnectable={false}
        className="opacity-0"
      />
      <NodeBox data={data} />
      <Handle
        type="source"
        position={Position.Right}
        isConnectable={false}
        className="opacity-0"
      />
    </>
  );
}

const READABLE = 0.62;

/** Shows all if it stays readable. Otherwise opens at the deadlock, or where the work begins. */
function openAt(
  flow: ReactFlowInstance<FlowNode, Edge>,
  canvas: HTMLElement | null,
) {
  const nodes = flow.getNodes();
  if (!canvas || !nodes.length) return;
  const all = flow.getNodesBounds(nodes);
  const { clientWidth, clientHeight } = canvas;
  const zoom = Math.min(clientWidth / all.width, clientHeight / all.height) * 0.92;
  if (zoom >= READABLE) {
    void flow.fitView({ padding: 0.05, maxZoom: 1 });
    return;
  }
  const locked = nodes.filter((entry) => entry.data.node.in_deadlock);
  const first = nodes.filter((entry) => entry.position.x === all.x);
  const area = flow.getNodesBounds(locked.length ? locked : first);
  void flow.setViewport({
    x: 24 - area.x * READABLE,
    y: clientHeight / 2 - (area.y + area.height / 2) * READABLE,
    zoom: READABLE,
  });
}

const NODE_TYPES = { box: BoxNode };

function toFlow(
  graph: GraphView,
  response: PlanResponse,
): { nodes: FlowNode[]; edges: Edge[] } {
  const routes = new Map(
    response.result.analysis.routes.map((route) => [route.id, route]),
  );
  const boxes = graph.nodes.map((node) => {
    const incoming = graph.edges.filter((edge) => edge.target === node.id);
    const { tone, label } = nodeState(
      node,
      node.rule ? routes.get(node.rule) : undefined,
    );
    const logic = logicText(node, incoming.length);
    return {
      node,
      tone,
      state: label,
      logic,
      height: nodeHeight(node, logic),
    };
  });
  const places = layoutGraph(
    boxes.map(({ node, height }) => ({
      id: node.id,
      width: NODE_WIDTH,
      height,
    })),
    graph.edges,
  );
  return {
    nodes: boxes.map(({ height, ...data }) => ({
      id: data.node.id,
      type: "box",
      position: places.get(data.node.id) ?? { x: 0, y: 0 },
      width: NODE_WIDTH,
      height,
      data,
      ariaLabel: `${data.node.label}, ${data.state}`,
    })),
    edges: graph.edges.map((edge) => {
      const color = edge.in_deadlock ? "var(--red)" : "var(--input)";
      return {
        id: edge.id,
        source: edge.source,
        target: edge.target,
        focusable: false,
        style: {
          stroke: color,
          strokeWidth: edge.in_deadlock ? 3.5 : 1.5,
          strokeDasharray: edge.type === "eligibility" ? "5 5" : undefined,
        },
        markerEnd: { type: MarkerType.ArrowClosed, color },
      };
    }),
  };
}

export function GraphPanel({
  response,
  rules,
  nameOf,
}: {
  response: PlanResponse;
  rules: RuleInfo[];
  nameOf: NameOf;
}) {
  const { graph, result } = response;
  const { plan, analysis, goals } = result;
  const selectId = useId();
  const canvas = useRef<HTMLDivElement>(null);
  const instance = useRef<ReactFlowInstance<FlowNode, Edge> | null>(null);
  const [view, setView] = useState(
    analysis.deadlocks.length || !plan ? "all" : "plan",
  );
  const [selected, setSelected] = useState<string | null>(null);

  const flow = useMemo(() => {
    const shown =
      view === "plan" && plan
        ? graphForPlan(graph, plan)
        : view === "all"
          ? graph
          : graphForGoal(graph, view);
    return toFlow(shown, response);
  }, [view, plan, graph, response]);

  const node = graph.nodes.find((entry) => entry.id === selected);
  const loops = analysis.cycles.filter((cycle) => cycle.status !== "deadlock");
  if (!graph.nodes.length) {
    return <Notice title="There is nothing to draw for this case" />;
  }
  return (
    <section aria-labelledby="graph" className="space-y-4">
      <h2 id="graph" className="text-2xl font-bold">
        What depends on what
      </h2>
      <p className="max-w-3xl text-muted-foreground">
        Arrows lead from what you need to what you get. Drag to move
        around, and select a box for details.
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <label htmlFor={selectId} className="font-bold">
          Show
        </label>
        <select
          id={selectId}
          value={view}
          onChange={(event) => {
            setView(event.target.value);
            setSelected(null);
          }}
          className="h-11 max-w-full rounded-lg border border-input bg-card px-3"
        >
          {plan && <option value="plan">Only my plan</option>}
          <option value="all">Everything we checked</option>
          <optgroup label="All ways to one goal">
            {goals.map((goal) => (
              <option key={goal} value={goal}>
                {nameOf(goal)}
              </option>
            ))}
          </optgroup>
        </select>
        <Button
          variant="outline"
          onClick={() =>
            void instance.current?.fitView({ padding: 0.05, maxZoom: 1 })
          }
        >
          <Maximize2 aria-hidden />
          Fit to view
        </Button>
        <p className="text-sm text-muted-foreground">
          {flow.nodes.length} boxes, {flow.edges.length} arrows
        </p>
      </div>

      {analysis.deadlocks.map((deadlock) => (
        <p
          key={deadlock.id}
          className="flex items-start gap-2 rounded-lg bg-red p-3 text-white"
        >
          <LockKeyhole className="mt-0.5 size-5 shrink-0" aria-hidden />
          <span>
            <strong>Genuine deadlock:</strong>{" "}
            {list(deadlock.items.map(nameOf))}. Shown in solid red.
          </span>
        </p>
      ))}
      {loops.length > 0 && (
        <p className="flex items-start gap-2 rounded-lg border bg-card p-3">
          <Repeat className="mt-0.5 size-5 shrink-0" aria-hidden />
          <span>
            <strong>Loops that are not deadlocks</strong> carry this sign. The
            documents depend on each other, but something from outside opens the
            loop, or would open it.
          </span>
        </p>
      )}

      <div
        ref={canvas}
        className="relative h-[70dvh] min-h-96 overflow-hidden rounded-xl border bg-card">
        <ReactFlow<FlowNode>
          key={view}
          nodes={flow.nodes.map((entry) => ({
            ...entry,
            selected: entry.id === selected,
            className:
              entry.id === selected
                ? "outline-4 outline-offset-2 outline-ink"
                : undefined,
          }))}
          edges={flow.edges}
          nodeTypes={NODE_TYPES}
          onNodesChange={(changes) => {
            // Clicks and the keyboard both arrive here.
            for (const change of changes) {
              if (change.type === "select" && change.selected) {
                setSelected(change.id);
              }
            }
          }}
          onPaneClick={() => setSelected(null)}
          nodesDraggable={false}
          nodesConnectable={false}
          deleteKeyCode={null}
          onInit={(created) => {
            instance.current = created;
            openAt(created, canvas.current);
          }}
          fitViewOptions={{ padding: 0.05, maxZoom: 1 }}
          minZoom={0.1}
          maxZoom={2}
          preventScrolling={false}
          zoomOnScroll={false}
        >
          <Background gap={24} />
          <Controls showInteractive={false} />
          <MiniMap<FlowNode>
            pannable
            zoomable
            ariaLabel="Overview map"
            className="max-md:hidden"
            nodeColor={(entry) => MAP_COLORS[entry.data.tone]}
          />
        </ReactFlow>
        {node && (
          <div
            role="region"
            aria-label="Details"
            className="absolute inset-x-0 bottom-0 z-10 max-h-[60%] overflow-y-auto border-t-2 border-ink bg-card p-4 md:inset-x-auto md:inset-y-0 md:right-0 md:max-h-none md:w-80 md:border-t-0 md:border-l-2"
          >
            <button
              type="button"
              onClick={() => setSelected(null)}
              aria-label="Close details"
              className="float-right -mt-1 -mr-1 grid size-10 cursor-pointer place-items-center rounded-lg hover:bg-muted"
            >
              <X className="size-5" aria-hidden />
            </button>
            <NodeDetails
              node={node}
              response={response}
              rules={rules}
              nameOf={nameOf}
            />
          </div>
        )}
      </div>
      <Legend />
      <div className="rounded-xl border bg-card p-4">
        <Fold title="The same as a list, without the drawing" className="">
          <DependencyList response={response} nameOf={nameOf} />
        </Fold>
      </div>
    </section>
  );
}

function Legend() {
  return (
    <div className="grid gap-4 rounded-xl border bg-card p-4 md:grid-cols-2">
      <div>
        <h3 className="font-bold">Shapes</h3>
        <ul className="mt-2 flex flex-wrap gap-2 text-sm">
          {Object.values(KINDS).map(({ label, icon: Icon, shape }) => (
            <li
              key={label}
              className={`flex items-center gap-1.5 border-2 border-input px-2.5 py-1 ${shape}`}
            >
              <Icon className="size-4" aria-hidden />
              {label}
            </li>
          ))}
        </ul>
      </div>
      <div>
        <h3 className="font-bold">Colours</h3>
        <ul className="mt-2 flex flex-wrap gap-2 text-sm">
          {(Object.keys(TONE_LABELS) as NodeTone[]).map((tone) => (
            <li
              key={tone}
              className={`rounded-md border-2 px-2.5 py-1 ${TONE_STYLES[tone]}`}
            >
              {TONE_LABELS[tone]}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
