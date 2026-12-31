// The chat on the drawn phone: messages come in, and a finger taps the buttons.
import { mix, progress, pulse, slowEnd } from "./time";

const GAP = 9;
const TAP = { before: 0.45, length: 0.8 };

export function createChat(phone: HTMLElement): (time: number) => void {
  const list = phone.querySelector<HTMLElement>("[data-list]")!;
  const finger = phone.querySelector<HTMLElement>("[data-finger]")!;
  const messages = [...phone.querySelectorAll<HTMLElement>("[data-at]")];
  const taps = [...phone.querySelectorAll<HTMLElement>("[data-tap]")];

  function showMessages(time: number) {
    let push = 0;
    for (const message of messages) {
      const at = Number(message.dataset.at);
      message.hidden = time < at;
      if (message.hidden || at === 0) continue;
      const arrived = slowEnd(progress(time, at, 0.45));
      push += (1 - arrived) * (message.offsetHeight + GAP);
      message.style.opacity = String(arrived);
    }
    list.style.transform = `translateY(${push}px)`;
  }

  function tap(button: HTMLElement, pressed: number) {
    const [target, screen] = [button.getBoundingClientRect(), phone.getBoundingClientRect()];
    const scale = screen.width / phone.offsetWidth;
    finger.style.left = `${(target.left + target.width / 2 - screen.left) / scale - phone.clientLeft}px`;
    finger.style.top = `${(target.top + target.height / 2 - screen.top) / scale - phone.clientTop}px`;
    finger.style.transform = `scale(${mix(1.5, 0.8, pressed)})`;
    finger.style.opacity = String(pressed);
  }

  return (time) => {
    showMessages(time);
    finger.style.opacity = "0";
    for (const button of taps) {
      const at = Number(button.dataset.tap);
      button.toggleAttribute("data-chosen", time >= at);
      const share = progress(time, at - TAP.before, TAP.length);
      if (share > 0 && share < 1) tap(button, pulse(share));
    }
  };
}
