import {
  Banknote,
  Copy,
  FileCheck,
  IdCard,
  Smartphone,
  type LucideIcon,
} from "lucide-react";

import type { CatalogueItem } from "@/lib/api/schema";

/** What form a thing has, as a picture. The name beside it says the same in words. */
export function itemIcon({
  kind,
  form,
}: Pick<CatalogueItem, "kind" | "form">): LucideIcon {
  if (kind === "benefit") return Banknote;
  if (form === "photocopy") return Copy;
  if (form === "digital_copy") return Smartphone;
  return kind === "document" ? IdCard : FileCheck;
}
