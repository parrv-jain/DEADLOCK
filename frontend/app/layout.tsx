import type { Metadata, Viewport } from "next";
import {
  Atkinson_Hyperlegible_Mono,
  Atkinson_Hyperlegible_Next,
} from "next/font/google";
import { Suspense } from "react";

import { SiteHeader } from "@/components/site-header";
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
        <Suspense fallback={<div className="h-14 border-b bg-card" />}>
          <SiteHeader />
        </Suspense>
        <main id="main" tabIndex={-1} className="flex-1 outline-none">
          {children}
        </main>
        <footer className="mt-16 border-t bg-card print:hidden">
          <div className="mx-auto max-w-7xl space-y-1 px-4 py-6 text-sm text-muted-foreground sm:px-6">
            <p>
              DEADLOCK gives guidance, not legal advice. Offices make the final
              decision. It is not a government service.
            </p>
            <p>
              Never enter Aadhaar, PAN or other ID numbers. The app does not ask
              for them.
            </p>
          </div>
        </footer>
      </body>
    </html>
  );
}
