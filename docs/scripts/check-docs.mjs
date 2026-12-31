// Fails the build when a guide no longer says what the code does.
import { globSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { CHECK_TIMES, RENTS, WORDS } from "../src/motion/bot-words.ts";

const root = fileURLToPath(new URL("../../", import.meta.url));
const read = (path) => readFileSync(root + path, "utf8");
const files = (pattern) => globSync(pattern, { cwd: root });
const DOCS = "docs/src/content/docs/";
const inBothLanguages = (path) => [`${DOCS}${path}.md`, `${DOCS}en/${path}.md`].map(read);

const INTERNAL = ["debug", "database_path", "telegram_api_url", "delivery_seconds", "rijnmond_url", "haaglanden_url", "address_url"];
const CALLBACK = "/accounts/oidc/pocket-id/login/callback/";

function missingSettings() {
  const names = [...read("config/env.py").matchAll(/^ {4}(\w+): /gm)].map((match) => match[1]);
  const wanted = names.filter((name) => !INTERNAL.includes(name)).map((name) => `\`${name.toUpperCase()}\``);
  return inBothLanguages("reference/settings").flatMap((guide) => wanted.filter((name) => !guide.includes(name)));
}

function wrongCheckTimes() {
  const line = read("homes/checking.py").match(/^CHECK_TIMES = .*$/m)[0];
  const hours = line.match(/for hour in \(([^)]*)\)/)[1].split(", ").map((hour) => `${hour}:00`);
  const others = [...line.matchAll(/time\((\d+), (\d+)\)/g)].map(([, hour, minute]) => `${hour}:${minute.padStart(2, "0")}`);
  const inCode = [...hours, ...others];
  const inGuides = inBothLanguages("use/alerts").map(
    (guide) => guide.match(/(?:eight times a day|acht keer per dag)[^:]*:([^.]*)\./)[1].match(/\b\d{1,2}:\d{2}\b/g),
  );
  return [...inGuides, CHECK_TIMES].flatMap((times) => differences(inCode, times));
}

const differences = (left, right) => [
  ...left.filter((one) => !right.includes(one)),
  ...right.filter((one) => !left.includes(one)),
];

const guidesWithoutCallback = () =>
  files(`${DOCS}**/sign-in/*.md`).filter((path) => !read(path).includes(CALLBACK));

const missingStartFiles = () =>
  files(`${DOCS}**/*.{md,mdx}`)
    .flatMap((path) => [...read(path).matchAll(/woonalert\/main\/(\S+)/g)].map((match) => match[1]))
    .filter((path) => files(path).length === 0);

const oneCommand = (text) => new Set(text.match(/^docker run -d .*$/gm));

function otherOneCommands() {
  const [command] = oneCommand(read("README.md"));
  const guides = ["getting-started/quickstart", "server/backup-and-upgrade"].flatMap(inBothLanguages);
  return guides.flatMap((guide) => differences([command], [...oneCommand(guide)]));
}

function unknownBotWords() {
  const code = files("{bot,homes,panel}/**/*.py").map(read).join("\n");
  const translations = read("locale/nl/LC_MESSAGES/django.po")
    .split("\n\n")
    .filter((entry) => !entry.includes("#, fuzzy"))
    .map((entry) => entry.split(/^msgstr/m));
  const quoted = (words, startOnly) => `"${words}${startOnly ? "" : '"'}`;
  return Object.values(WORDS).flatMap(({ en, nl, startOnly }) => {
    const [english, dutch] = [quoted(en, startOnly), quoted(nl, startOnly)];
    const translated = translations.some(([from, ...to]) => from.includes(english) && to.join("").includes(dutch));
    return [...(code.includes(english) ? [] : [en]), ...(translated ? [] : [nl])];
  });
}

function guidesInOneLanguage() {
  const all = files(`${DOCS}**/*.{md,mdx}`).map((path) => path.slice(DOCS.length));
  const english = all.filter((path) => path.startsWith("en/")).map((path) => path.slice(3));
  return differences(all.filter((path) => !path.startsWith("en/")), english);
}

function wrongRents() {
  const inCode = read("bot/setup.py").match(/for rent in \(([^)]*)\)/)[1].split(", ");
  return differences(inCode.map(Number), RENTS);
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
  "one-line starts that differ from the README": otherOneCommands,
  "guides in one language only": guidesInOneLanguage,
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
