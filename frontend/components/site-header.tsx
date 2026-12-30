"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { LogoMark } from "@/components/logo";
import { useSession } from "@/lib/hooks";
import { cn } from "@/lib/utils";

const LINKS = [
  { href: "/demo", label: "Demo" },
  { href: "/rules", label: "Rules" },
];

export function SiteHeader() {
  const path = usePathname();
  const { session } = useSession();
  const links = [
    session
      ? { href: "/plan", label: "My plan" }
      : { href: "/start", label: "Start" },
    { href: "/cases", label: "My cases" },
    ...LINKS,
  ];
  return (
    <header className="border-b bg-card print:hidden">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-x-6 px-4 sm:px-6">
        <Link
          href="/"
          className="flex min-h-14 items-center gap-2 text-lg font-extrabold tracking-wide"
        >
          <LogoMark className="size-7" />
          DEADLOCK
        </Link>
        <nav aria-label="Main" className="-mx-2 flex">
          {links.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              aria-current={path === link.href ? "page" : undefined}
              className={cn(
                "flex min-h-11 items-center border-b-3 border-transparent px-2 font-semibold sm:px-3 text-muted-foreground hover:text-ink sm:min-h-14",
                path === link.href && "border-teal text-ink",
              )}
            >
              {link.label}
            </Link>
          ))}
        </nav>
      </div>
    </header>
  );
}
