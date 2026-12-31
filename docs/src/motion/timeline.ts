import { progress, slowEnd } from "./time";

/** Shows each part from its `data-in` until its `data-out`. */
export function createTimeline(root: HTMLElement): (time: number) => void {
  const parts = [...root.querySelectorAll<HTMLElement>("[data-in]")];
  return (time) => {
    for (const part of parts) {
      const shown = slowEnd(progress(time, Number(part.dataset.in), 0.4));
      const gone = progress(time, Number(part.dataset.out ?? Infinity), 0.25);
      part.style.opacity = String(Math.min(shown, 1 - gone));
      part.style.transform = `translateY(${(1 - shown) * 8}px)`;
    }
  };
}
