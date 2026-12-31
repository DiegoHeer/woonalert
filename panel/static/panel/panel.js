// The pages work without this file. It only makes things easier.
for (const button of document.querySelectorAll("[data-copy]")) {
  const field = document.getElementById(button.dataset.copy);
  button.hidden = false;
  button.addEventListener("click", () => {
    field.select();
    navigator.clipboard?.writeText(field.value).then(() => { button.textContent = "Copied"; });
  });
}

for (const select of document.querySelectorAll(".filter select")) {
  let byKeyboard = false; // each arrow key can be a change: the Search button is there for the keyboard
  select.addEventListener("keydown", () => { byKeyboard = true; });
  select.addEventListener("pointerdown", () => { byKeyboard = false; });
  select.addEventListener("change", () => { if (!byKeyboard) select.form.requestSubmit(); });
}

for (const form of document.querySelectorAll("[data-warn]")) {
  let changed = form.dataset.warn === "changed";
  form.addEventListener("input", () => { changed = true; });
  form.addEventListener("submit", () => { changed = false; });
  addEventListener("beforeunload", (event) => { if (changed) event.preventDefault(); });
}
