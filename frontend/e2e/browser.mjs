/** A small driver for the Chrome or Edge that is already installed, over its DevTools protocol. */
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const BROWSERS = [
  process.env.BROWSER_PATH,
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
  "/usr/bin/google-chrome",
  "/usr/bin/chromium",
];
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** Give a `profile` folder to come back later as the same browser. It is then not deleted. */
export async function openBrowser(shots, kept = null) {
  const path = BROWSERS.find((entry) => entry && existsSync(entry));
  if (!path) throw new Error("No Chrome or Edge found. Set BROWSER_PATH.");
  const profile = kept ?? mkdtempSync(join(tmpdir(), "deadlock-e2e-"));
  const portFile = join(profile, "DevToolsActivePort");
  rmSync(portFile, { force: true }); // From the last time.
  const child = spawn(
    path,
    [
      "--headless=new",
      "--remote-debugging-port=0",
      `--user-data-dir=${profile}`,
      "--no-first-run",
      "--hide-scrollbars",
      // For example to trust the certificate of a trial.
      ...(process.env.BROWSER_ARGS?.split(" ") ?? []),
      "about:blank",
    ],
    { stdio: "ignore" },
  );
  for (let i = 0; i < 300 && !existsSync(portFile); i += 1) await sleep(100);
  await sleep(200);
  const [port] = readFileSync(portFile, "utf8").split("\n");
  const targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
  const socket = new WebSocket(
    targets.find((target) => target.type === "page").webSocketDebuggerUrl,
  );
  await new Promise((resolve) => socket.addEventListener("open", resolve));

  let next = 0;
  const waiting = new Map();
  const errors = [];
  /** Prepared answers by the end of the address. See `answer`. */
  const answers = new Map();
  // The page may give up a request before it is answered.
  const cancelled = () => {};
  socket.addEventListener("message", ({ data }) => {
    const message = JSON.parse(data);
    if (message.id) {
      const { resolve, reject } = waiting.get(message.id);
      waiting.delete(message.id);
      if (message.error) reject(new Error(message.error.message));
      else resolve(message.result);
    } else if (message.method === "Fetch.requestPaused") {
      const { requestId, request } = message.params;
      const path = [...answers.keys()].find((end) => request.url.endsWith(end));
      if (!path || request.method === "OPTIONS") {
        send("Fetch.continueRequest", { requestId }).catch(cancelled);
        return;
      }
      const { status, body } = answers.get(path);
      send("Fetch.fulfillRequest", {
        requestId,
        responseCode: status,
        responseHeaders: [
          { name: "Access-Control-Allow-Origin", value: "*" },
          { name: "Content-Type", value: "application/json" },
        ],
        body: Buffer.from(JSON.stringify(body)).toString("base64"),
      }).catch(cancelled);
    } else if (
      message.method === "Log.entryAdded" &&
      message.params.entry.source === "security"
    ) {
      // For example a script or a style that the page's own Content-Security-Policy refuses.
      errors.push(message.params.entry.text);
    } else if (message.method === "Runtime.exceptionThrown") {
      const details = message.params.exceptionDetails;
      errors.push(details.exception?.description ?? details.text);
    } else if (
      message.method === "Runtime.consoleAPICalled" &&
      message.params.type === "error"
    ) {
      errors.push(
        message.params.args.map((arg) => arg.value ?? arg.description).join(" "),
      );
    }
  });
  const send = (method, params = {}) =>
    new Promise((resolve, reject) => {
      next += 1;
      waiting.set(next, { resolve, reject });
      socket.send(JSON.stringify({ id: next, method, params }));
    });
  await send("Runtime.enable");
  await send("Page.enable");
  await send("Log.enable");
  await send("Network.enable");
  // Smooth scrolling would move controls away while they are being clicked. A dark system
  // setting must not change the app, which has one light theme.
  await send("Emulation.setEmulatedMedia", {
    features: [
      { name: "prefers-reduced-motion", value: "reduce" },
      { name: "prefers-color-scheme", value: "dark" },
    ],
  });

  async function evaluate(expression) {
    const { result, exceptionDetails } = await send("Runtime.evaluate", {
      expression,
      awaitPromise: true,
      returnByValue: true,
    });
    if (exceptionDetails) {
      throw new Error(exceptionDetails.exception?.description);
    }
    return result.value;
  }

  async function until(expression, what, seconds = 15) {
    for (let i = 0; i < seconds * 10; i += 1) {
      const value = await evaluate(expression).catch(() => null);
      if (value) return value;
      await sleep(100);
    }
    const text = await evaluate("document.body.innerText");
    throw new Error(`Timed out: ${what}\nPage says:\n${text.slice(0, 1500)}`);
  }

  // Next.js keeps pages that were left in the DOM, hidden. Only what is visible counts.
  const find = (name, within = "body") => `(() => {
    const name = ${JSON.stringify(name)};
    const scope = [...document.querySelectorAll(${JSON.stringify(within)})].filter((e) => e.checkVisibility());
    const all = scope.flatMap((s) => [...s.querySelectorAll("a,button,label,summary,[role=tab]")]);
    const label = (e) => (e.getAttribute("aria-label") ?? e.innerText).trim();
    const seen = all.filter((e) => e.checkVisibility() && !e.disabled);
    return seen.find((e) => label(e) === name) ?? seen.find((e) => label(e).startsWith(name));
  })()`;

  return {
    errors,
    evaluate,
    until,
    send,
    goto: async (url) => {
      await send("Page.navigate", { url });
      await until(
        `document.readyState === "complete" && location.href.startsWith(${JSON.stringify(url)})`,
        url,
      );
    },
    /** Replaces the server's answer to one address. Null lets requests through again. */
    answer: async (path, body, status = 200) => {
      if (body === null) answers.delete(path);
      else answers.set(path, { status, body });
      if (answers.size) {
        await send("Fetch.enable", {
          patterns: [...answers.keys()].map((end) => ({ urlPattern: `*${end}` })),
        });
      } else {
        await send("Fetch.disable");
      }
    },
    /** Types into the visible field with this label. */
    type: async (label, text) => {
      const field = `(() => {
        const label = [...document.querySelectorAll("label")].find((e) => e.checkVisibility() && e.innerText.startsWith(${JSON.stringify(label)}));
        return label && document.getElementById(label.htmlFor);
      })()`;
      await until(`Boolean(${field})`, `field “${label}”`);
      await evaluate(`(() => { const e = ${field}; e.focus(); e.select?.(); })()`);
      if (text) await send("Input.insertText", { text });
      else await evaluate(`document.execCommand("delete")`);
    },
    /** Picks an option of the visible list with this label, by its text. */
    choose: async (label, option) => {
      const done = await evaluate(`(() => {
        const label = [...document.querySelectorAll("label")].find((e) => e.checkVisibility() && e.innerText.startsWith(${JSON.stringify(label)}));
        const select = label && document.getElementById(label.htmlFor);
        const wanted = select && [...select.options].find((o) => o.text === ${JSON.stringify(option)});
        if (!wanted) return false;
        Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set.call(select, wanted.value);
        select.dispatchEvent(new Event("change", { bubbles: true }));
        return true;
      })()`);
      if (!done) throw new Error(`No option “${option}” in “${label}”`);
    },
    see: (text, seconds) =>
      until(
        `document.body.innerText.toLowerCase().includes(${JSON.stringify(text.toLowerCase())})`,
        `text “${text}”`,
        seconds,
      ),
    has: (text) =>
      evaluate(
        `document.body.innerText.toLowerCase().includes(${JSON.stringify(text.toLowerCase())})`,
      ),
    /** A real mouse click, so a covered or off-screen control fails as it would for a person. */
    click: async (name, within) => {
      await until(`Boolean(${find(name, within)})`, `control “${name}”`);
      const point = `(() => {
        const e = ${find(name, within)};
        e.scrollIntoView({ block: "center", behavior: "instant" });
        const r = e.getBoundingClientRect();
        const x = r.x + r.width / 2, y = r.y + r.height / 2;
        const hit = document.elementFromPoint(x, y);
        return hit && (e.contains(hit) || hit.contains(e)) ? { x, y } : null;
      })()`;
      await until(`Boolean(${point})`, `“${name}” to be uncovered`);
      // The page may still be scrolling. Click only once the control stands still.
      let at = null;
      for (let i = 0; i < 40; i += 1) {
        const now = await evaluate(point);
        if (at && now && at.x === now.x && at.y === now.y) break;
        at = now;
        await sleep(70);
      }
      for (const type of ["mousePressed", "mouseReleased"]) {
        await send("Input.dispatchMouseEvent", {
          type,
          ...at,
          button: "left",
          clickCount: 1,
        });
      }
    },
    press: async (key, code = key) => {
      const windowsVirtualKeyCode = { Tab: 9, Enter: 13, Escape: 27 }[key];
      for (const type of ["keyDown", "keyUp"]) {
        await send("Input.dispatchKeyEvent", {
          type,
          key,
          code,
          windowsVirtualKeyCode,
          ...(key === "Enter" && type === "keyDown" ? { text: "\r" } : {}),
        });
      }
    },
    size: (width, height) =>
      send("Emulation.setDeviceMetricsOverride", {
        width,
        height,
        deviceScaleFactor: 1,
        mobile: false,
      }),
    offline: async (offline) => {
      await send("Network.emulateNetworkConditions", {
        offline,
        latency: 0,
        downloadThroughput: -1,
        uploadThroughput: -1,
      });
      // It takes effect a little later. A click before that would still get through.
      await until(`navigator.onLine === ${!offline}`, "the connection to change");
    },
    shot: async (name, full = true) => {
      await sleep(350);
      const { data } = await send("Page.captureScreenshot", {
        format: "png",
        captureBeyondViewport: full,
        ...(full && {
          clip: {
            x: 0,
            y: 0,
            scale: 1,
            ...(await evaluate(
              "({width: innerWidth, height: document.documentElement.scrollHeight})",
            )),
          },
        }),
      });
      writeFileSync(join(shots, `${name}.png`), Buffer.from(data, "base64"));
    },
    close: async () => {
      const closed = new Promise((resolve) => child.once("exit", resolve));
      // Not awaited: the browser can be gone before it answers. Its exit is what counts.
      send("Browser.close").catch(() => {});
      await Promise.race([closed, sleep(5000)]);
      child.kill();
      if (kept) return;
      try {
        rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
      } catch {
        // Windows can hold on to files of a browser that has just closed. Not a failed walkthrough.
        console.warn(`Temporary browser profile left behind: ${profile}`);
      }
    },
  };
}
