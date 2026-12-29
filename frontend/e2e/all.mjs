/**
 * All walkthroughs, from nothing to nothing: builds the website, starts a backend with a database
 * that exists only for this, runs them, and ends everything again. For CI and for one command on
 * any system.
 *
 *     node e2e/all.mjs                    all seven
 *     node e2e/all.mjs saved security     only these
 *
 * It needs Chrome or Edge, and a PostgreSQL server in DATABASE_URL or backend/.env, on this
 * computer. Your own database is not opened. PYTHON names another Python than backend/.venv.
 * Afterwards, the finished website belongs to the test backend: run `npm run build` once more.
 */
import { spawn } from "node:child_process";
import { createWriteStream, existsSync, mkdirSync } from "node:fs";
import { connect } from "node:net";
import { fileURLToPath } from "node:url";

const ALL = ["run", "describe", "same-day", "real-rules", "saved", "progress", "security"];
const SITE = "http://localhost:3100";
const API = "http://127.0.0.1:8100";
const ORDERS = "http://127.0.0.1:8101";
const folder = (path) => fileURLToPath(new URL(path, import.meta.url));
const FRONTEND = folder("..");
const BACKEND = folder("../../backend");
const LOGS = folder("logs");

const wanted = process.argv.slice(2);
const unknown = wanted.filter((name) => !ALL.includes(name));
if (unknown.length) throw new Error(`No such walkthrough: ${unknown}. There are: ${ALL}`);
const chosen = ALL.filter((name) => !wanted.length || wanted.includes(name));
const python =
  process.env.PYTHON ??
  ["../../backend/.venv/Scripts/python.exe", "../../backend/.venv/bin/python"]
    .map(folder)
    .find(existsSync) ??
  "python3";
const environment = { ...process.env, SITE_URL: SITE, NEXT_TELEMETRY_DISABLED: "1" };
delete environment.AI_LIVE; // The recorded answer, always.

function run(command, args, cwd, extra = {}, log = null) {
  const child = spawn(command, args, {
    cwd,
    env: { ...environment, ...extra },
    stdio: log ? ["ignore", "pipe", "pipe"] : "inherit",
  });
  if (log) {
    const file = createWriteStream(`${LOGS}/${log}.log`);
    child.stdout.pipe(file);
    child.stderr.pipe(file);
  }
  child.ended = new Promise((resolve) => {
    child.on("error", (error) => {
      console.error(`${command}: ${error.message}`);
      resolve(1);
    });
    child.on("exit", (code) => resolve(code ?? 1));
  });
  return child;
}
const node = (...args) => run(process.execPath, args, FRONTEND);
const next = "node_modules/next/dist/bin/next";

const taken = (address) =>
  new Promise((resolve) => {
    const { hostname, port } = new URL(address);
    const socket = connect(Number(port), hostname);
    socket.on("connect", () => resolve(socket.destroy() && true));
    socket.on("error", () => resolve(false));
  });

async function answers(address, child, name) {
  let gone = false;
  child.ended.then(() => (gone = true));
  for (let i = 0; i < 240 && !gone; i += 1) {
    if (await fetch(address).then((r) => r.ok, () => false)) return;
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error(`${name} did not start. See e2e/logs/${name}.log`);
}

for (const address of [SITE, API, ORDERS]) {
  if (await taken(address)) throw new Error(`${address} is in use. End that program first.`);
}
mkdirSync(LOGS, { recursive: true });
const failed = [];
let backend, website;
try {
  // As in production: the browser talks only to the website, which passes requests on.
  Object.assign(environment, { NEXT_PUBLIC_API_URL: "same-origin", API_PROXY_URL: API });
  for (const step of [[next, "build"], ["scripts/pin-inline-scripts.mjs"]]) {
    if (await node(...step).ended) throw new Error("The website could not be built");
  }
  backend = run(python, ["-m", "tests.saved_cases_stack"], BACKEND, { PYTHONUNBUFFERED: "1" }, "backend");
  await answers(`${API}/api/v1/health`, backend, "backend");
  website = run(process.execPath, [next, "start", "-p", "3100"], FRONTEND, {}, "website");
  await answers(SITE, website, "website");
  for (const name of chosen) {
    console.log(`\n=== ${name}`);
    if (await node(`e2e/${name}.mjs`).ended) failed.push(name);
  }
} finally {
  website?.kill();
  // Its own way to end, because it still has to delete its database.
  await fetch(`${ORDERS}/end`, { method: "POST" }).catch(() => backend?.kill("SIGINT"));
  await Promise.all([website?.ended, backend?.ended]);
}
console.log(`\n${chosen.length - failed.length} of ${chosen.length} walkthroughs passed.`);
if (failed.length) {
  console.error(`Failed: ${failed.join(", ")}`);
  process.exitCode = 1;
}
