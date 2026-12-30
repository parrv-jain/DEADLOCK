/** Two hooks caught in each other, with the way out marked. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden fill="none">
      <path
        d="M20 5H8a3 3 0 0 0-3 3v9a3 3 0 0 0 3 3h7"
        stroke="var(--foreground)"
        strokeWidth="4"
        strokeLinecap="round"
      />
      <path
        d="M12 27h12a3 3 0 0 0 3-3v-9a3 3 0 0 0-3-3h-7"
        stroke="var(--teal)"
        strokeWidth="4"
        strokeLinecap="round"
      />
    </svg>
  );
}
