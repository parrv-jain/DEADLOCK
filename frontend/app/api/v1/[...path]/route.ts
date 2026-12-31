import { passOn } from "@/lib/api/hosted";

/**
 * Used only with API_PROXY_SECRET. Without it, the `rewrites` in next.config.ts come first and
 * nothing arrives here.
 */
const handle = (request: Request) => passOn(request);

export { handle as DELETE, handle as GET, handle as POST, handle as PUT };
