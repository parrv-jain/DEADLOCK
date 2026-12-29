"use client";

import Link from "next/link";

import { PageTitle } from "@/components/ui/basics";
import { buttonVariants } from "@/components/ui/button";

export default function ErrorPage() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-16 sm:px-6">
      <PageTitle title="This page could not be shown">
        Your answers are still in this browser tab.
      </PageTitle>
      {/* A full reload, since the page itself is what broke. */}
      <a href="" className={buttonVariants({ className: "mt-6 mr-3" })}>
        Load the page again
      </a>
      <Link href="/" className={buttonVariants({ variant: "outline" })}>
        Go to the start page
      </Link>
    </div>
  );
}
