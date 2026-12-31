// Drives one animation. `render(time)` draws the whole picture for a moment, so every jump is possible.
const LONGEST_FRAME = 0.1; // a tab that was in the background goes on where it stopped

export function attachPlayer(root: HTMLElement, render: (time: number) => void): void {
  const seconds = Number(root.dataset.seconds);
  const toggle = root.querySelector<HTMLButtonElement>("[data-play]")!;
  const steps = [...root.querySelectorAll<HTMLButtonElement>("[data-from]")];
  let time = 0;
  let before: number | undefined;
  let playing = false;
  let visible = false;

  function draw() {
    render(time);
    const current = steps.findLast((step) => Number(step.dataset.from) <= time);
    for (const step of steps) {
      if (step === current) step.setAttribute("aria-current", "step");
      else step.removeAttribute("aria-current");
    }
  }

  function frame(now: number) {
    if (!playing || !visible) return;
    time = (time + Math.min((now - (before ?? now)) / 1000, LONGEST_FRAME)) % seconds;
    before = now;
    draw();
    requestAnimationFrame(frame);
  }

  function start() {
    before = undefined;
    requestAnimationFrame(frame);
  }

  function setPlaying(next: boolean) {
    const starts = next && !playing;
    playing = next;
    toggle.textContent = (playing ? toggle.dataset.pause : toggle.dataset.play)!;
    if (starts && visible) start();
  }

  function show(moment: number) {
    setPlaying(false);
    time = moment;
    draw();
  }

  toggle.addEventListener("click", () => setPlaying(!playing));
  for (const step of steps) step.addEventListener("click", () => show(Number(step.dataset.show)));
  root.addEventListener("motion:show", (event) => show((event as CustomEvent<number>).detail));

  new IntersectionObserver((entries) => {
    const entry = entries.at(-1)!;
    const appears = entry.isIntersecting && !visible;
    visible = entry.isIntersecting;
    if (appears && playing) start();
  }).observe(root);
  new ResizeObserver(draw).observe(root);
  document.fonts.ready.then(draw);

  if (matchMedia("(prefers-reduced-motion: reduce)").matches) show(Number(root.dataset.still));
  else {
    draw();
    setPlaying(true);
  }
  root.dataset.ready = "";
}
