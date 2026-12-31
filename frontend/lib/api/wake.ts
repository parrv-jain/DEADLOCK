/**
 * Free hosting stops the planning service after a quiet quarter of an hour, and starting it takes
 * a minute or longer. So after a pause, this asks a harmless question until it answers, and only
 * then lets the real request go. Nothing that changes something is ever sent twice.
 */
type Parts = {
  /** Whether the service answers. */
  ask: () => Promise<boolean>;
  now?: () => number;
  pause?: (ms: number) => Promise<void>;
};

/** Below the quarter of an hour after which the service is stopped. */
const TRUSTED_FOR_MS = 10 * 60_000;
export const LONGEST_START_MS = 180_000;
const PAUSE_MS = 3_000;
/** A service that is awake answers sooner, and then nobody has to read anything. */
const SAY_SO_AFTER_MS = 2_500;

export function createWaker({
  ask,
  now = Date.now,
  pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms)),
}: Parts) {
  let answeredAt = -Infinity;
  let waiting: Promise<boolean> | null = null;
  let slow = false;
  const listeners = new Set<() => void>();
  const show = (value: boolean) => {
    slow = value;
    listeners.forEach((listener) => listener());
  };

  async function start(): Promise<boolean> {
    const giveUpAt = now() + LONGEST_START_MS;
    const notice = setTimeout(() => show(true), SAY_SO_AFTER_MS);
    try {
      for (;;) {
        if (await ask().catch(() => false)) {
          answeredAt = now();
          return true;
        }
        if (now() + PAUSE_MS >= giveUpAt) return false;
        await pause(PAUSE_MS);
      }
    } finally {
      clearTimeout(notice);
      waiting = null;
      if (slow) show(false);
    }
  }

  return {
    /** False if it did not start in time. All requests wait for the same start. */
    awake(): Promise<boolean> {
      if (now() - answeredAt < TRUSTED_FOR_MS) return Promise.resolve(true);
      return (waiting ??= start());
    },
    answered() {
      answeredAt = now();
    },
    isSlow: () => slow,
    subscribe(listener: () => void) {
      listeners.add(listener);
      return () => void listeners.delete(listener);
    },
  };
}
