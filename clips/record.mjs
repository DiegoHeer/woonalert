// Makes every clip of the website and the README. Run it with `make clips`.
import { spawn } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import { Film } from "./film.mjs";

const root = fileURLToPath(new URL("../", import.meta.url));
const out = `${root}docs/public/clips`;
const work = mkdtempSync(join(tmpdir(), "woonalert-clips-"));
const PANEL = { port: 4401, url: "http://127.0.0.1:4401" };
const SITE = "http://website.example/woonalert/"; // no server: the browser gets the built files
const MOST_BYTES = 2_500_000;
const SIZE = { width: 1000, height: 640 };

async function today(page) {
  await page.goto(PANEL.url);
  const film = new Film(page, work);
  await film.hold(1.6);
  await film.click(page.locator("button.window.failed"));
  await film.hold(2);
  await film.click(page.locator(".checks:popover-open button"));
  await film.click(page.locator("button.window.sent").first());
  await film.hold(1.6);
  await film.click(page.locator(".checks:popover-open button"));
  await film.scrollTo(330);
  await film.hold(2.4);
  return film;
}

async function addPerson(page) {
  await page.goto(`${PANEL.url}/people/`);
  const film = new Film(page, work);
  await film.hold(1.2);
  await film.click(page.getByRole("link", { name: "Add a person" }));
  await film.type(page.getByLabel("Name"), "Sam");
  await film.click(page.getByRole("button", { name: "Save and make invite link" }));
  await film.hold(1.4);
  await film.moveTo(page.getByRole("button", { name: "Copy" }));
  await film.hold(2.4);
  return film;
}

async function whyNot(page) {
  await page.goto(`${PANEL.url}/homes/`);
  const film = new Film(page, work);
  await film.hold(1.2);
  await film.click(page.getByRole("button", { name: "Hidden" }));
  await film.hold(0.8);
  await film.click(page.locator("summary").first());
  await film.hold(3);
  return film;
}

async function story(page) {
  await page.route(`${SITE}**`, (route) => {
    const path = route.request().url().slice(SITE.length).replace(/\/$/, "/index.html");
    return route.fulfill({ path: `${root}docs/dist/${path}` });
  });
  await page.goto(`${SITE}en/`); // the README is in English
  const player = page.locator('[data-motion="story"][data-ready]');
  const frame = player.locator("[data-frame]");
  // On a dark page, the light website would show at the corners and the edges of the clip.
  await page.addStyleTag({ content: "[data-frame] { border-radius: 0 !important } body { background: #0a2a20 !important }" });
  const film = new Film(page, work, frame);
  const show = (time) => player.evaluate((root, detail) => root.dispatchEvent(new CustomEvent("motion:show", { detail })), time);
  const seconds = Number(await player.getAttribute("data-seconds"));
  const still = Number(await player.getAttribute("data-still"));
  for (let time = 0.3; time < seconds - 0.3; time += 0.1) {
    await show(time);
    await film.picture(100);
  }
  await show(still);
  await film.picture(100);
  return film;
}

const clips = { today, "add-person": addPerson, "why-not": whyNot, story };

function startPanel() {
  const args = ["run", "--with", "time-machine==3.6.0", "python", "clips/demo.py", String(PANEL.port)];
  const child = spawn("uv", args, {
    cwd: root,
    env: { ...process.env, TMPDIR: work },
    detached: true, // so that stop() also reaches the Python process that uv starts
    stdio: ["ignore", "pipe", "ignore"],
  });
  const cookie = new Promise((resolve, reject) => {
    child.stdout.once("data", (data) => resolve(String(data).trim()));
    child.once("exit", () => reject(new Error("The demo panel stopped. Start clips/demo.py by hand to see why.")));
  });
  const stop = () => {
    if (child.exitCode === null && child.signalCode === null) process.kill(-child.pid, "SIGKILL");
  };
  return { cookie, stop };
}

async function ready(url) {
  for (let attempt = 0; attempt < 60; attempt++) {
    if (await fetch(url).then((answer) => answer.ok, () => false)) return;
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(`${url} does not answer`);
}

async function make(browser, name, cookie) {
  const context = await browser.newContext({ viewport: SIZE, colorScheme: "light", locale: "en-GB" });
  await context.addCookies([{ name: "sessionid", value: cookie, url: PANEL.url }]);
  const film = await clips[name](await context.newPage());
  film.save(`${out}/${name}`, 85);
  const { size } = statSync(`${out}/${name}.webp`);
  console.log(`${name}: ${(size / 1e6).toFixed(2)} MB`);
  if (size > MOST_BYTES) throw new Error(`${name} is larger than ${MOST_BYTES / 1e6} MB`);
}

mkdirSync(out, { recursive: true });
const chosen = process.argv.length > 2 ? process.argv.slice(2) : Object.keys(clips);
const panel = startPanel();

function cleanUp() {
  panel.stop();
  rmSync(work, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
}

for (const signal of ["SIGINT", "SIGTERM"]) {
  process.once(signal, () => {
    cleanUp();
    process.exit(1);
  });
}

let browser;
try {
  const cookie = await panel.cookie;
  browser = await chromium.launch();
  await ready(`${PANEL.url}/login/`);
  await Promise.all(chosen.map((name) => make(browser, name, cookie)));
} finally {
  await browser?.close();
  cleanUp();
}
