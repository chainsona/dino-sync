#!/usr/bin/env node
// Static-site checks that do not need to boot the emulator:
//   node tests/site.test.mjs
// Requires `node tools/build_site.mjs` first and Playwright Core + a Chromium.
import { chromium } from "playwright-core";
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";

const root = process.cwd();
const port = 23400 + Math.floor(Math.random() * 400);
const server = spawn("python3", ["-m", "http.server", String(port), "--bind", "127.0.0.1", "--directory", root], { stdio: "ignore" });
const base = `http://127.0.0.1:${port}/site/`;
const chrome = [
  process.env.CHROME,
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/Applications/Chromium.app/Contents/MacOS/Chromium",
  "/usr/bin/google-chrome",
  "/usr/bin/chromium",
].filter(Boolean).find(existsSync);
if (!chrome) throw new Error("Set CHROME to a Chromium executable");
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
let browser;

try {
  await sleep(600);
  browser = await chromium.launch({ executablePath: chrome, headless: true, args: ["--no-sandbox"] });
  for (const [name, width, height] of [["desktop", 1440, 1000], ["mobile", 390, 844]]) {
    const page = await browser.newPage({ viewport: { width, height } });
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    await page.goto(base, { waitUntil: "networkidle" });
    const report = await page.evaluate(() => {
      const imgs = [...document.images].map((img) => ({
        src: img.getAttribute("src"), ok: img.complete && img.naturalWidth > 0, alt: img.alt,
      }));
      const localLinks = [...document.querySelectorAll("a[href]")].map((a) => a.getAttribute("href"))
        .filter((href) => href && !href.startsWith("http") && !href.startsWith("#"));
      const hashes = [...document.querySelectorAll('a[href^="#"]')].map((a) => a.getAttribute("href"));
      return {
        title: document.title,
        overflow: document.documentElement.scrollWidth > innerWidth,
        h1: document.querySelector("h1")?.innerText,
        imgs,
        localLinks: [...new Set(localLinks)],
        hashes,
        buttonText: [...document.querySelectorAll(".button")].map((a) => a.textContent.trim()),
      };
    });
    if (report.overflow) throw new Error(`${name}: horizontal overflow at ${width}px`);
    if (!report.title.includes("Dino Sync") || !report.h1.includes("ONE TWEET")) throw new Error(`${name}: wrong content`);
    for (const image of report.imgs) {
      if (!image.ok || !image.alt) throw new Error(`${name}: image missing or no alt: ${image.src}`);
    }
    for (const hash of report.hashes) {
      const id = hash.slice(1);
      const found = await page.locator(`#${id}`).count();
      if (!found) throw new Error(`${name}: missing anchor target ${hash}`);
    }
    for (const link of report.localLinks) {
      const response = await page.request.get(new URL(link, base).href);
      if (!response.ok()) throw new Error(`${name}: local link failed ${link} -> ${response.status()}`);
    }
    if (errors.length) throw new Error(`${name}: ${errors.join("; ")}`);
    console.log(`ok   ${name}: ${report.imgs.length} images loaded, ${report.localLinks.length} local links, no overflow`);
    await page.close();
  }

  for (const path of ["live/", "play/", "favicon.svg"]) {
    const response = await fetch(base + path);
    if (!response.ok) throw new Error(`${path} -> ${response.status}`);
    console.log(`ok   served ${path} (${response.status})`);
  }
  console.log("PASS site");
} finally {
  if (browser) await browser.close();
  server.kill();
}
