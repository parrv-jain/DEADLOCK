import type { Metadata, Viewport } from "next";
import {
  Atkinson_Hyperlegible_Mono,
  Atkinson_Hyperlegible_Next,
} from "next/font/google";
import Link from "next/link";
import { Suspense } from "react";

import { SiteHeader } from "@/components/site-header";
import { StartingNotice } from "@/components/starting-notice";
import "./globals.css";

const text = Atkinson_Hyperlegible_Next({
  variable: "--font-atkinson",
  subsets: ["latin", "latin-ext"],
  adjustFontFallback: false,
  fallback: ["system-ui", "sans-serif"],
});
const numbers = Atkinson_Hyperlegible_Mono({
  variable: "--font-atkinson-mono",
  subsets: ["latin", "latin-ext"],
  adjustFontFallback: false,
  fallback: ["system-ui", "sans-serif"],
});

export const metadata: Metadata = {
  title: { default: "DEADLOCK", template: "%s | DEADLOCK" },
  description:
    "Lost several documents at once? DEADLOCK works out which one to recover first, and what to do when an office refuses.",
};
export const viewport: Viewport = { themeColor: "#ffffff" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${text.variable} ${numbers.variable} antialiased`}>
      <body className="flex min-h-dvh flex-col">
        <a
          href="#main"
          className="sr-only z-50 rounded-lg bg-card p-3 font-bold focus:not-sr-only focus:absolute focus:left-3 focus:top-3"
        >
          Skip to content
        </a>
        <Suspense fallback={<div className="h-16 border-b bg-card" />}>
          <SiteHeader />
        </Suspense>
        <StartingNotice />
        <main id="main" tabIndex={-1} className="flex-1 outline-none">
          {children}
        </main>
        <footer className="on-navy mt-16 bg-navy text-navy-muted print:hidden">
          <div className="mx-auto grid max-w-7xl gap-6 px-4 py-10 text-sm sm:px-6 md:grid-cols-[1fr_1fr_auto]">
            <p>
              <strong className="block text-base text-white">DEADLOCK</strong>
              Guidance, not legal advice. Offices make the final decision. It is
              not a government service.
            </p>
            <p>
              <strong className="block text-base text-white">
                Keep your numbers to yourself
              </strong>
              Never enter Aadhaar, PAN or other ID numbers. The app does not ask
              for them.
            </p>
            <nav aria-label="Footer" className="flex gap-x-6 md:flex-col">
              <Link href="/start" className="min-h-8 hover:underline">
                Start
              </Link>
              <Link href="/demo" className="min-h-8 hover:underline">
                Demo
              </Link>
              <Link href="/rules" className="min-h-8 hover:underline">
                Rules
              </Link>
            </nav>
          </div>
        </footer>
      </body>
    </html>
  );
}
