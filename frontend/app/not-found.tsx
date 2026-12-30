import Link from "next/link";

import { PageTitle } from "@/components/ui/basics";
import { buttonVariants } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-16 sm:px-6">
      <PageTitle title="This page does not exist">
        The address may be wrong. Your plan, if you have one, is not affected.
      </PageTitle>
      <Link href="/" className={buttonVariants({ className: "mt-6" })}>
        Go to the start page
      </Link>
    </div>
  );
}
