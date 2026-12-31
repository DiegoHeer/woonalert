// Fails the build when a guide no longer says what the code does.
import { globSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { CHECK_TIMES, WORDS } from "../src/motion/bot-words.ts";

const root = fileURLToPath(new URL("../../", import.meta.url));
const read = (path) => readFileSync(root + path, "utf8");
const files = (pattern) => globSync(pattern, { cwd: root });
const guide = (path) => read(`docs/src/content/docs/${path}.md`);

const INTERNAL = ["debug", "database_path", "telegram_api_url", "delivery_seconds", "rijnmond_url", "haaglanden_url"];
const CALLBACK = "/accounts/oidc/pocket-id/login/callback/";

function missingSettings() {
  const names = [...read("config/env.py").matchAll(/^ {4}(\w+): /gm)].map((match) => match[1]);
  const settings = guide("reference/settings");
  return names.filter((name) => !INTERNAL.includes(name) && !settings.includes(`\`${name.toUpperCase()}\``));
}

function wrongCheckTimes() {
  const line = read("homes/checking.py").match(/^CHECK_TIMES = .*$/m)[0];
  const hours = line.match(/for hour in \(([^)]*)\)/)[1].split(", ").map((hour) => `${hour}:00`);
  const others = [...line.matchAll(/time\((\d+), (\d+)\)/g)].map(([, hour, minute]) => `${hour}:${minute.padStart(2, "0")}`);
  const inCode = [...hours, ...others];
  const inGuide = guide("use/alerts").match(/eight times a day:([^.]*)\./)[1].match(/\b\d{1,2}:\d{2}\b/g);
  return [...differences(inCode, inGuide), ...differences(inCode, CHECK_TIMES)];
}

const differences = (left, right) => [
  ...left.filter((one) => !right.includes(one)),
  ...right.filter((one) => !left.includes(one)),
];

const guidesWithoutCallback = () =>
  files("docs/src/content/docs/sign-in/*.md").filter((path) => !read(path).includes(CALLBACK));

const missingStartFiles = () =>
  files("docs/src/content/docs/**/*.{md,mdx}")
    .flatMap((path) => [...read(path).matchAll(/woonalert\/main\/(\S+)/g)].map((match) => match[1]))
    .filter((path) => files(path).length === 0);

function unknownBotWords() {
  const code = files("{bot,homes,panel}/**/*.py").map(read).join("\n");
  return Object.values(WORDS)
    .map(({ text, code: inCode }) => inCode ?? text)
    .filter((words) => !code.includes(words));
}

function wrongRents() {
  const inCode = read("bot/setup.py").match(/for rent in \(([^)]*)\)/)[1].split(", ");
  return inCode.filter((rent) => WORDS[`rent${rent}`]?.text !== `up to €${Number(rent).toLocaleString("en")}`);
}

function requestsToOtherServers() {
  const loaded = /<(?:script|img|iframe|source)\b[^>]*\bsrc="(?:https?:)?\/\/[^"]+"|<link\b(?=[^>]*rel="(?:stylesheet|preload|icon)")[^>]*href="https?:[^"]+"/g;
  return files("docs/dist/**/*.html").flatMap((path) => read(path).match(loaded) ?? []);
}

const checks = {
  "settings missing in reference/settings.md": missingSettings,
  "wrong check times in use/alerts.md or bot-words.ts": wrongCheckTimes,
  "sign-in guides without the callback address": guidesWithoutCallback,
  "start files that do not exist": missingStartFiles,
  "words that the bot does not say": unknownBotWords,
  "rents of the bot that the drawings do not have": wrongRents,
  "requests to other servers": requestsToOtherServers,
};

const problems = Object.entries(checks).flatMap(([name, run]) => run().map((found) => `${name}: ${found}`));
if (problems.length) {
  console.error(problems.join("\n"));
  process.exit(1);
}
console.log(`docs: ${Object.keys(checks).length} checks passed`);
