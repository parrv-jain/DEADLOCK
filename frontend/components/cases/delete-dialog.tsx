import { Problem } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import type { ApiProblem } from "@/lib/api/client";

export function DeleteDialog({
  title,
  busy,
  problem,
  onDelete,
  onClose,
}: {
  /** The case, in words. */
  title: string;
  busy: boolean;
  problem: ApiProblem | null;
  onDelete: () => void;
  onClose: () => void;
}) {
  return (
    <Dialog
      open
      onClose={onClose}
      title="Delete this case for good?"
      description={
        <>
          <p className="font-bold text-ink">{title}</p>
          <p className="mt-2">
            Your answers, every plan and the whole history are deleted. Nobody
            can bring them back.
          </p>
        </>
      }
    >
      {problem && (
        <div className="mb-4">
          <Problem problem={problem} note="The case has not been deleted." />
        </div>
      )}
      <div className="flex flex-wrap gap-3">
        <Button variant="destructive" disabled={busy} onClick={onDelete}>
          {busy ? "Deleting…" : "Delete for good"}
        </Button>
        <Button variant="outline" onClick={onClose}>
          Keep it
        </Button>
      </div>
    </Dialog>
  );
}
