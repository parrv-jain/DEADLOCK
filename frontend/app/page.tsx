import { Suspense } from "react";
import { connection } from "next/server";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { getHealth } from "@/lib/api/health";

async function BackendStatus() {
  await connection();
  const health = await getHealth();
  if (!health) {
    return <Badge variant="destructive">Backend unreachable</Badge>;
  }
  return (
    <div className="flex gap-2">
      <Badge variant={health.status === "ok" ? "default" : "destructive"}>
        Backend: {health.status}
      </Badge>
      <Badge variant={health.database === "ok" ? "default" : "destructive"}>
        Database: {health.database}
      </Badge>
    </div>
  );
}

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-xl flex-1 flex-col justify-center gap-6 p-6">
      <div>
        <h1 className="text-3xl font-semibold tracking-tight">DEADLOCK</h1>
        <p className="text-muted-foreground">
          Find out which lost document to recover first.
        </p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>System status</CardTitle>
        </CardHeader>
        <CardContent>
          <Suspense fallback={<p>Checking…</p>}>
            <BackendStatus />
          </Suspense>
        </CardContent>
      </Card>
    </main>
  );
}
