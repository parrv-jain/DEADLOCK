import {
  CircleHelp,
  Flame,
  ShieldAlert,
  Waves,
  type LucideIcon,
} from "lucide-react";

import type { Incident } from "@/lib/session";

export const INCIDENT_ICONS: Record<Incident, LucideIcon> = {
  flood: Waves,
  fire: Flame,
  theft: ShieldAlert,
  other: CircleHelp,
};
