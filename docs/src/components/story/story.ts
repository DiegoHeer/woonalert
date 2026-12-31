import { createChat } from "../../motion/chat";
import { attachPlayer } from "../../motion/player";
import { mix, overshoot, progress, pulse, slowEnd, slowEnds } from "../../motion/time";
import { HOMES } from "./homes";

const WIDE = { width: 1000, height: 600, homesLeft: 36, homeStep: 104, homesTop: 330, sites: { rijnmond: 320, haaglanden: 510 }, phone: { x: 815, y: 420 }, curve: 160 };
const NARROW = { width: 340, height: 860, homesLeft: 6, homeStep: 83, homesTop: 172, sites: { rijnmond: 50, haaglanden: 205 }, phone: { x: 170, y: 560 }, curve: 330 };
const WIDE_FROM = 860; // below this width the letters of the wide picture get too small
const NARROW_MOST = 440;

const HOME = { width: 84, top: 60, windowX: 42, windowY: 58 };
const FIRST = { clock: 8 * 60, check: 20 * 60 + 1 };
const AT = { clock: 6, sites: 8, homes: 8.5, judge: 10.7, light: 12.8, travel: 13.05, arrive: 13.65, site: 16.9 };
const SAYS: [from: number, text: string][] = [
  [0, "You set it up once"],
  [AT.clock, "The bot waits"],
  [AT.sites, "Checking both sites"],
  [AT.judge, "Comparing with your choices"],
  [AT.light, "One home fits"],
];

export function startStory(root: HTMLElement): void {
  const find = (selector: string) => root.querySelector<HTMLElement>(selector)!;
  const [frame, stage, clock, says, day, choices, phone, dot, sheet] = [
    "[data-frame]", "[data-stage]", "[data-clock]", "[data-says]", "[data-day]", "[data-choices]", "[data-phone]", "[data-dot]", "[data-sheet]",
  ].map(find);
  const sites = [...root.querySelectorAll<HTMLElement>("[data-site]")];
  const choiceRows = [...root.querySelectorAll<HTMLElement>("[data-choice]")];
  const homes = [...root.querySelectorAll<HTMLElement>("[data-home]")];
  const drawChat = createChat(phone);
  let layout = WIDE;

  function fitToWidth() {
    const room = frame.clientWidth;
    layout = room >= WIDE_FROM ? WIDE : NARROW;
    stage.classList.toggle("narrow", layout === NARROW);
    const shown = layout === WIDE ? room : Math.min(room, NARROW_MOST);
    const scale = shown / layout.width;
    stage.style.width = `${layout.width}px`;
    stage.style.height = frame.style.height = `${layout.height}px`;
    stage.style.transform = `translateX(${(room - shown) / 2}px) scale(${scale})`;
    frame.style.height = `${layout.height * scale}px`;
  }

  function drawClock(time: number) {
    const turned = slowEnds(progress(time, AT.clock, 2));
    const minutes = Math.round(mix(FIRST.clock, FIRST.check, turned));
    clock.textContent = `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")}`;
    day.style.opacity = String(1 - turned);
    says.textContent = SAYS.findLast(([from]) => time >= from)![1];
    sites.forEach((site, i) => {
      site.style.transform = `scale(${1 + 0.08 * pulse(progress(time, AT.sites + i * 0.25, 0.9))})`;
    });
  }

  function drawChoices(time: number) {
    for (const row of choiceRows) {
      const shown = slowEnd(progress(time, Number(row.dataset.choice), 0.4));
      row.style.opacity = String(shown);
      row.style.transform = `translateX(${(1 - shown) * -16}px)`;
    }
    choices.style.opacity = String(progress(time, 0.8, 0.4) * (1 - progress(time, AT.sites, 0.5)));
  }

  /** The places of the homes that are shown, with an even space between them. */
  function placeOf(index: number) {
    const before = HOMES.slice(0, index).filter((home) => layout === WIDE || home.narrow).length;
    return { x: layout.homesLeft + before * layout.homeStep, y: layout.homesTop };
  }

  function drawHome(element: HTMLElement, index: number, time: number) {
    const home = HOMES[index];
    element.hidden = layout === NARROW && !home.narrow;
    if (element.hidden) return;
    const { x, y } = placeOf(index);
    const flown = progress(time, AT.homes + index * 0.2, 0.8);
    const share = slowEnds(flown);
    const left = mix(layout.sites[home.site], x, share);
    const top = mix(HOME.top, y, share) - pulse(share) * 40;
    const turn = (1 - share) * (index % 2 ? 14 : -14);
    element.style.transform = `translate(${left}px, ${top}px) scale(${mix(0.2, 1, overshoot(flown))}) rotate(${turn}deg)`;
    element.style.opacity = String(Math.min(1, flown * 5));
    element.style.setProperty("--landed", String(progress(time, AT.homes + 0.9 + index * 0.2, 0.3)));
    element.style.setProperty("--dark", home.reason ? String(progress(time, AT.judge + index * 0.28, 0.35)) : "0");
    element.style.setProperty("--lit", home.reason ? "0" : String(progress(time, AT.light, 0.35)));
  }

  function drawLight(time: number) {
    const share = slowEnds(progress(time, AT.travel, 0.65));
    const from = placeOf(HOMES.findIndex((home) => !home.reason));
    const start = { x: from.x + HOME.windowX, y: from.y + HOME.windowY };
    const curve = (a: number, b: number, c: number) => (1 - share) ** 2 * a + 2 * (1 - share) * share * b + share ** 2 * c;
    dot.style.opacity = share > 0 && share < 1 ? "1" : "0";
    dot.style.left = `${curve(start.x, (start.x + layout.phone.x) / 2, layout.phone.x)}px`;
    dot.style.top = `${curve(start.y, layout.curve, layout.phone.y)}px`;
    const buzz = progress(time, AT.arrive, 0.5);
    phone.style.transform = `rotate(${Math.sin(buzz * Math.PI * 5) * (1 - buzz) * 1.6}deg)`;
  }

  attachPlayer(root, (time) => {
    fitToWidth();
    drawClock(time);
    drawChoices(time);
    homes.forEach((home, i) => drawHome(home, i, time));
    drawLight(time);
    drawChat(time);
    sheet.style.transform = `translateY(${(1 - slowEnd(progress(time, AT.site, 0.5))) * 110}%)`;
    const end = Number(root.dataset.seconds);
    stage.style.opacity = String(Math.min(progress(time, 0, 0.3), 1 - progress(time, end - 0.3, 0.3)));
  });
}
