/**
 * Records ONE clean, uninterrupted open and close of the Freya AI chat as a video (no screenshots or probes running
 * during the animation, so nothing slows it), then extracts a frame every 40ms with Playwright's bundled ffmpeg into
 * /screenshots/ai/frames-open and /screenshots/ai/frames-close.
 *   node scripts/record-ai-animation.mjs http://localhost:3200
 */
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium } from "@playwright/test";

const BASE = process.argv[2] ?? "http://localhost:3200";
const OUT = "screenshots/ai/clean";
fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36";

const browser = await chromium.launch({ channel: "chrome" });
const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, userAgent: UA, recordVideo: { dir: OUT, size: { width: 1280, height: 800 } } });
await ctx.addInitScript(() => localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })));
const page = await ctx.newPage();
const t0 = Date.now();
await page.goto(BASE + "/", { waitUntil: "networkidle" });
await page.waitForSelector('button[aria-label="Open Freya AI"]', { timeout: 15000 });
await wait(800);
await page.hover('button[aria-label="Open Freya AI"]');
await wait(1500); // the pointer reaches the launcher: three.js and the snapshot get ready
const openAt = (Date.now() - t0) / 1000;
await page.click('button[aria-label="Open Freya AI"]');
await page.waitForFunction(() => document.querySelector('[role="dialog"]')?.getAttribute("aria-hidden") === "false", null, { timeout: 8000 });
await wait(1500); // sits open for a moment
const closeAt = (Date.now() - t0) / 1000;
await page.click("[data-ai-close]");
await page.waitForFunction(() => { const b = document.querySelector('button[aria-label^="Open"]'); return !!b && Number(getComputedStyle(b.parentElement).opacity) > 0.95 && !document.querySelector("canvas"); }, null, { timeout: 8000 });
await wait(900);
await ctx.close();
await browser.close();

const video = fs.readdirSync(OUT).find((n) => n.endsWith(".webm"));
fs.renameSync(path.join(OUT, video), path.join(OUT, "ai-open-close-clean.webm"));

// find the ffmpeg that Playwright ships
const cache = path.join(process.env.LOCALAPPDATA ?? os.homedir(), "ms-playwright");
const ffDir = fs.readdirSync(cache).find((d) => d.startsWith("ffmpeg"));
const ffmpeg = path.join(cache, ffDir, "ffmpeg-win64.exe");

const extract = (name, startSec) => {
  const dir = path.join(OUT, name);
  fs.mkdirSync(dir, { recursive: true });
  execFileSync(ffmpeg, ["-y", "-loglevel", "error", "-ss", String(Math.max(0, startSec - 0.12).toFixed(2)), "-t", "1.45", "-i", path.join(OUT, "ai-open-close-clean.webm"), "-r", "25", path.join(dir, "f-%02d.png")]);
  return fs.readdirSync(dir).length;
};
console.log("open frames:", extract("frames-open", openAt), "| close frames:", extract("frames-close", closeAt));
console.log(`video: ${OUT}/ai-open-close-clean.webm (open click at ${openAt.toFixed(2)}s, close click at ${closeAt.toFixed(2)}s)`);
