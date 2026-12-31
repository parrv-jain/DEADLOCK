"use client";

import {
  BookCheck,
  FlaskConical,
  FolderClosed,
  ListChecks,
  Play,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { LogoMark } from "@/components/logo";
import { useSession } from "@/lib/hooks";
import { cn } from "@/lib/utils";

type Entry = { href: string; label: string; icon: LucideIcon };

const LINKS: Entry[] = [
  { href: "/cases", label: "My cases", icon: FolderClosed },
  { href: "/demo", label: "Demo", icon: FlaskConical },
  { href: "/rules", label: "Rules", icon: BookCheck },
];

export function SiteHeader() {
  const path = usePathname();
  const { session } = useSession();
  const links: Entry[] = [
    session
      ? { href: "/plan", label: "My plan", icon: ListChecks }
      : { href: "/start", label: "Start", icon: Play },
    ...LINKS,
  ];
  return (
    <header className="border-b bg-card print:hidden">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-x-6 px-4 sm:px-6">
        <Link
          href="/"
          className="flex min-h-14 items-center gap-2.5 text-lg font-extrabold tracking-wide sm:min-h-16"
        >
          <LogoMark className="size-7" />
          DEADLOCK
        </Link>
        <nav aria-label="Main" className="-mx-2 flex max-sm:pb-2 sm:gap-1">
          {links.map(({ href, label, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current={path === href ? "page" : undefined}
              className={cn(
                "flex min-h-11 items-center gap-2 rounded-lg px-2.5 font-semibold text-muted-foreground transition-colors hover:bg-muted hover:text-ink sm:px-3.5",
                path === href && "bg-teal-soft text-teal hover:bg-teal-soft hover:text-teal",
              )}
            >
              <Icon className="size-4 max-sm:hidden" aria-hidden />
              {label}
            </Link>
          ))}
        </nav>
      </div>
    </header>
  );
}
