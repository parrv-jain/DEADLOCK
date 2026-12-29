/**
 * Places a directed graph in columns, from left to right. Only drawing: it decides nothing about
 * the recovery itself. Nodes in one column never overlap, because each keeps its own height.
 */
export type Box = { id: string; width: number; height: number };
export type Link = { source: string; target: string };
export type Point = { x: number; y: number };

const COLUMN_GAP = 48;
const ROW_GAP = 22;
const SWEEPS = 12;

export function layoutGraph(boxes: Box[], links: Link[]): Map<string, Point> {
  const known = new Set(boxes.map((box) => box.id));
  const usable = links.filter(
    (link) =>
      known.has(link.source) &&
      known.has(link.target) &&
      link.source !== link.target,
  );
  const forward = withoutLoops(boxes, usable);
  const columns = intoColumns(boxes, forward);
  const next = neighbours(boxes, forward, "source", "target");
  const previous = neighbours(boxes, forward, "target", "source");

  // Middle of each box. Start stacked, then pull boxes towards their neighbours.
  const middle = new Map<string, number>();
  for (const column of columns) stack(column, middle, () => 0);
  for (let sweep = 0; sweep < SWEEPS; sweep += 1) {
    const towards = sweep % 2 === 0 ? previous : next;
    const order = sweep % 2 === 0 ? columns : [...columns].reverse();
    for (const column of order) {
      stack(column, middle, (box) => {
        const near = towards.get(box.id) ?? [];
        if (!near.length) return middle.get(box.id) ?? 0;
        const total = near.reduce((sum, id) => sum + (middle.get(id) ?? 0), 0);
        return total / near.length;
      });
    }
  }

  const points = new Map<string, Point>();
  let left = 0;
  for (const column of columns) {
    const width = Math.max(...column.map((box) => box.width));
    for (const box of column) {
      points.set(box.id, {
        x: left + (width - box.width) / 2,
        y: (middle.get(box.id) ?? 0) - box.height / 2,
      });
    }
    left += width + COLUMN_GAP;
  }
  return points;
}

/** Orders a column by where each box wants to be, then spreads it out without overlaps. */
function stack(
  column: Box[],
  middle: Map<string, number>,
  wish: (box: Box) => number,
) {
  const wanted = new Map(column.map((box) => [box.id, wish(box)]));
  column.sort((a, b) => wanted.get(a.id)! - wanted.get(b.id)!);
  let bottom = -Infinity;
  let drift = 0;
  for (const box of column) {
    const y = Math.max(
      wanted.get(box.id)!,
      bottom + ROW_GAP + box.height / 2,
    );
    middle.set(box.id, y);
    drift += y - wanted.get(box.id)!;
    bottom = y + box.height / 2;
  }
  // Pushing only ever goes down, so move the whole column back up by the average push.
  for (const box of column) {
    middle.set(box.id, middle.get(box.id)! - drift / column.length);
  }
}

function neighbours(
  boxes: Box[],
  links: Link[],
  from: keyof Link,
  to: keyof Link,
): Map<string, string[]> {
  const found = new Map<string, string[]>(boxes.map((box) => [box.id, []]));
  for (const link of links) found.get(link[from])!.push(link[to]);
  return found;
}

/** Leaves out the links that close a loop, since columns need a beginning and an end. */
function withoutLoops(boxes: Box[], links: Link[]): Link[] {
  const outgoing = new Map<string, Link[]>(boxes.map((box) => [box.id, []]));
  const incoming = new Map<string, number>(boxes.map((box) => [box.id, 0]));
  for (const link of links) {
    outgoing.get(link.source)!.push(link);
    incoming.set(link.target, incoming.get(link.target)! + 1);
  }
  const state = new Map<string, "open" | "done">();
  const kept: Link[] = [];
  const visit = (id: string) => {
    state.set(id, "open");
    for (const link of outgoing.get(id)!) {
      if (state.get(link.target) === "open") continue;
      kept.push(link);
      if (!state.has(link.target)) visit(link.target);
    }
    state.set(id, "done");
  };
  // Beginnings first, so that as few links as possible count as going back.
  const starts = [...boxes].sort(
    (a, b) =>
      Number(incoming.get(a.id)! > 0) - Number(incoming.get(b.id)! > 0),
  );
  for (const box of starts) if (!state.has(box.id)) visit(box.id);
  return kept;
}

function intoColumns(boxes: Box[], links: Link[]): Box[][] {
  const next = neighbours(boxes, links, "source", "target");
  const waiting = new Map<string, number>(boxes.map((box) => [box.id, 0]));
  for (const link of links) {
    waiting.set(link.target, waiting.get(link.target)! + 1);
  }
  const rank = new Map<string, number>(boxes.map((box) => [box.id, 0]));
  const order = boxes.filter((box) => !waiting.get(box.id)).map((b) => b.id);
  for (let index = 0; index < order.length; index += 1) {
    for (const id of next.get(order[index])!) {
      rank.set(id, Math.max(rank.get(id)!, rank.get(order[index])! + 1));
      waiting.set(id, waiting.get(id)! - 1);
      if (waiting.get(id) === 0) order.push(id);
    }
  }
  // Move each box as far right as what follows it allows, which keeps the links short.
  for (const id of [...order].reverse()) {
    const after = next.get(id)!.map((target) => rank.get(target)!);
    if (after.length) rank.set(id, Math.min(...after) - 1);
  }
  const columns: Box[][] = [];
  for (const box of boxes) (columns[rank.get(box.id)!] ??= []).push(box);
  return columns.filter(Boolean);
}
