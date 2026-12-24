#!/usr/bin/env node
// End-to-end proof: boot the official Solana OS wasm in two real browser tabs
// (iframes), install the app on both, turn on emulator Wi-Fi and press the
// parent page's hardware keys. Requires `node tools/build_site.mjs` first.
import { chromium } from "playwright-core";
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const root = process.cwd();
const port = 23000 + Math.floor(Math.random() * 3000);
const server = spawn("python3", ["-m", "http.server", String(port), "--bind", "127.0.0.1", "--directory", root], { stdio: "ignore" });
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const chromeCandidates = [
  process.env.CHROME,
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/Applications/Chromium.app/Contents/MacOS/Chromium",
  "/usr/bin/google-chrome",
  "/usr/bin/chromium",
  "/usr/bin/chromium-browser",
].filter(Boolean);
const executablePath = chromeCandidates.find(existsSync);
if (!executablePath) throw new Error("Set CHROME to a Chromium executable");

const pageErrors = [];
let browser;
try {
  await sleep(700);
  browser = await chromium.launch({ executablePath, headless: true, args: ["--no-sandbox"] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1100 } });
  page.on("pageerror", (error) => pageErrors.push(error.message));
  await page.goto(`http://127.0.0.1:${port}/site/play/`, { waitUntil: "domcontentloaded" });

  await page.waitForFunction(() => {
    const frames = [...document.querySelectorAll(".badge iframe")];
    return frames.length === 2 && frames.every((frame) => {
      const api = frame.contentWindow?.emuApi;
      return api && (api.ready || api.error);
    });
  }, null, { timeout: 90000, polling: 250 });

  const ids = await page.evaluate(() => [...document.querySelectorAll(".badge iframe")]
    .map((frame) => frame.contentWindow.emuApi.badgeId));
  if (!ids.every((id) => /^[A-Za-z0-9]{6}$/.test(id || "")) || ids[0] === ids[1]) {
    throw new Error(`Both badges need distinct six-character ids, got ${ids}`);
  }
  console.log(`ready: badges ${ids.join(" and ")}`);

  const appState = (index) => page.evaluate((i) => {
    const api = document.querySelectorAll(".badge iframe")[i].contentWindow.emuApi;
    return api.appData()?.state ?? null;
  }, index);
  const waitState = (index, expected) => page.waitForFunction(({ index, expected }) => {
    const api = document.querySelectorAll(".badge iframe")[index].contentWindow.emuApi;
    const state = api.appData()?.state;
    return state && Object.entries(expected).every(([key, value]) => state[key] === value);
  }, { index, expected }, { timeout: 6000, polling: 100 });
  const press = async (index, key) => {
    await page.locator(".badge").nth(index).locator(`[data-key="${key}"]`).click();
  };

  await waitState(0, { index: 1, clock: 0, winner: "" });
  await waitState(1, { index: 1, clock: 0, winner: "" });
  console.log("boot: both badges start on dino 1 with no peer state");

  // A preview must not broadcast: wait past two heartbeats and check both sides.
  await press(0, "right");
  await sleep(1800);
  const preview0 = await appState(0);
  const preview1 = await appState(1);
  if (preview0.index !== 1 || preview1.index !== 1 || preview1.clock !== 0) {
    throw new Error(`preview leaked to the mesh: ${JSON.stringify({ preview0, preview1 })}`);
  }
  console.log("preview: LEFT/RIGHT is local; the shared state and peer clock did not move");

  await press(0, "select");
  await waitState(1, { index: 2, clock: 1, winner: ids[0] });
  await waitState(0, { index: 2, clock: 1, winner: ids[0] });
  console.log("sync 1→2: badge 01 SELECT moved badge 02 to Ptero Glide");

  await press(1, "left");
  await press(1, "left");
  await press(1, "select");
  await waitState(0, { index: 4, clock: 2, winner: ids[1] });
  await waitState(1, { index: 4, clock: 2, winner: ids[1] });
  console.log("sync 2→4: badge 02 wrapped LEFT and SELECT moved both to Egg Tumble");

  const readout = await page.locator("#readout").textContent();
  if (!/Both badges are on the mesh/.test(readout || "")) {
    throw new Error(`playground did not announce mesh readiness: ${readout}`);
  }
  await sleep(300);
  mkdirSync(join(root, "docs", "emulator"), { recursive: true });
  await page.screenshot({ path: join(root, "docs", "emulator", "two-badges.png"), fullPage: true });
  await page.locator(".badge").nth(0).screenshot({ path: join(root, "docs", "emulator", "badge-01.png") });

  // CANCEL closes the app; running again must restore the last shared dino.
  await press(1, "back");
  await page.waitForFunction(() => {
    const api = document.querySelectorAll(".badge iframe")[1].contentWindow.emuApi;
    return api.current() === "launcher";
  }, null, { timeout: 3000 });
  await page.evaluate(() => document.querySelectorAll(".badge iframe")[1]
    .contentWindow.emuApi.cmd("lua run dino-sync"));
  await sleep(1200);
  await waitState(1, { index: 4, clock: 2, winner: ids[1] });
  console.log("relaunch: CANCEL exits and Egg Tumble survives in storage");

  for (const index of [0, 1]) {
    await page.evaluate((i) => document.querySelectorAll(".badge iframe")[i]
      .contentWindow.emuApi.cmd("lua mem"), index);
  }
  await sleep(800);
  const logs = await page.evaluate(() => [...document.querySelectorAll(".badge iframe")]
    .map((frame) => frame.contentWindow.emuApi.log));
  const combined = logs.flat().join("\n");
  if (/Script error|Out of memory|took too long|low on memory|Aborted\(/i.test(combined)) {
    throw new Error(`firmware reported an app error:\n${combined.slice(-3000)}`);
  }
  if (pageErrors.length) throw new Error(`browser errors: ${pageErrors.join("; ")}`);

  // Keep only firmware lines about this app; never commit emulator claim URLs.
  const curated = logs.flat().filter((line) =>
    /dino-sync|mesh channel 6|lua mem|heap:|instructions|^lua\b/i.test(line) &&
    !/claim=|secret|server=|owner=/.test(line));
  writeFileSync(join(root, "docs", "emulator", "console.txt"),
    [...new Set(curated)].join("\n") + "\n");

  console.log("firmware: no script errors, OOM, long callbacks or browser errors");
  console.log(`screenshots: docs/emulator/two-badges.png, docs/emulator/badge-01.png`);
  console.log(`console: ${curated.length} relevant lines`);
  console.log("PASS");
} finally {
  if (browser) await browser.close();
  server.kill();
}
