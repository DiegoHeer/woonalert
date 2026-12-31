// Films a page picture by picture, so a clip plays at the same speed when a slow computer made it.
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const FRAME = 80; // milliseconds
const slowEnds = (x) => (x < 0.5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2);

export class Film {
  #folder = mkdtempSync(join(tmpdir(), "woonalert-film-"));
  #pictures = [];
  #pointer = { x: 700, y: 420 };

  constructor(page, target = page) {
    this.page = page;
    this.target = target;
  }

  async picture(milliseconds = FRAME) {
    const path = join(this.#folder, `${this.#pictures.length}.png`);
    await this.target.screenshot({ path });
    this.#pictures.push({ path, milliseconds });
  }

  async hold(seconds) {
    await this.#drawPointer();
    await this.picture(seconds * 1000);
  }

  async moveTo(locator) {
    const box = await locator.boundingBox();
    const from = this.#pointer;
    const to = { x: box.x + Math.min(box.width / 2, 90), y: box.y + box.height / 2 };
    const steps = Math.max(5, Math.round(Math.hypot(to.x - from.x, to.y - from.y) / 60));
    for (let step = 1; step <= steps; step++) {
      const share = slowEnds(step / steps);
      this.#pointer = { x: from.x + (to.x - from.x) * share, y: from.y + (to.y - from.y) * share };
      await this.page.mouse.move(this.#pointer.x, this.#pointer.y);
      await this.#drawPointer();
      await this.picture();
    }
  }

  async click(locator) {
    await this.moveTo(locator);
    await this.#drawPointer(0.8);
    await this.picture(160);
    await locator.click();
    await this.page.waitForLoadState("networkidle");
    await this.hold(0.5);
  }

  async type(locator, text) {
    await this.click(locator);
    for (const letter of text) {
      await this.page.keyboard.type(letter);
      await this.picture(130);
    }
  }

  async scrollTo(top) {
    const from = await this.page.evaluate(() => scrollY);
    const steps = 12;
    for (let step = 1; step <= steps; step++) {
      await this.page.evaluate((y) => scrollTo(0, y), from + (top - from) * slowEnds(step / steps));
      await this.picture();
    }
  }

  /** Writes `<path>.webp`, and `<path>-still.webp` with the picture that was made last. */
  save(path, quality) {
    const options = ["-lossy", "-q", String(quality), "-m", "6"];
    const frames = this.#pictures.flatMap((one) => ["-d", String(Math.round(one.milliseconds)), ...options, one.path]);
    execFileSync("img2webp", ["-loop", "0", "-kmin", "3", "-kmax", "15", ...frames, "-o", `${path}.webp`], { stdio: "pipe" });
    execFileSync("cwebp", ["-quiet", "-q", "85", this.#pictures.at(-1).path, "-o", `${path}-still.webp`]);
    rmSync(this.#folder, { recursive: true });
  }

  #drawPointer(size = 1) {
    return this.page.evaluate(
      ({ x, y, size }) => {
        let pointer = document.getElementById("film-pointer");
        if (!pointer) {
          pointer = document.createElement("div");
          pointer.id = "film-pointer";
          pointer.innerHTML =
            '<svg width="26" height="30" viewBox="0 0 26 30"><path d="M3 2v22l6-5 4 9 4-2-4-9h8z" fill="#10231c" stroke="#fff" stroke-width="2"/></svg>';
          pointer.style.cssText = "position:fixed;z-index:9999;pointer-events:none;margin:-2px 0 0 -3px;transform-origin:3px 2px";
          document.documentElement.append(pointer);
        }
        Object.assign(pointer.style, { left: `${x}px`, top: `${y}px`, transform: `scale(${size})` });
      },
      { ...this.#pointer, size },
    );
  }
}
