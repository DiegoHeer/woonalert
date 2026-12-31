export const clamp = (value: number) => Math.min(1, Math.max(0, value));
export const mix = (from: number, to: number, share: number) => from + (to - from) * share;

/** How far a movement is, from 0 to 1, when it starts at `start` and takes `length` seconds. */
export const progress = (time: number, start: number, length: number) => clamp((time - start) / length);

export const slowEnds = (x: number) => (x < 0.5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2);
export const slowEnd = (x: number) => 1 - (1 - x) ** 3;
export const overshoot = (x: number) => 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2;
/** Up and down again. */
export const pulse = (x: number) => Math.sin(clamp(x) * Math.PI);
