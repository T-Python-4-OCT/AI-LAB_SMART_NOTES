const root = document.documentElement;
document.querySelector("#copy-prompt")?.addEventListener("click", async () => {
  const field = document.querySelector("#prompt");
  const status = document.querySelector("#copy-status");
  try {
    await navigator.clipboard.writeText(field.value);
    status.textContent = "Copied. Paste the prompt in ChatGPT.";
  } catch {
    field.select();
    status.textContent = "Press Ctrl+C to copy the selected text.";
  }
});
document.querySelector("#theme").addEventListener("click", () => {
  root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
  try {
    localStorage.theme = root.dataset.theme;
  } catch {}
});

document
  .querySelectorAll("input[type=text], textarea")
  .forEach((field) => (field.dir = "auto"));
for (const form of document.querySelectorAll("[data-study]")) {
  form.addEventListener("submit", (event) => {
    if (form.classList.contains("busy")) return event.preventDefault();
    form.classList.add("busy");
    form.setAttribute("aria-busy", "true");
    if (event.submitter) {
      event.submitter.dataset.label = event.submitter.textContent;
      event.submitter.textContent = "Working…";
    }
  });
}
window.addEventListener("pageshow", (event) => {
  if (!event.persisted) return;
  for (const form of document.querySelectorAll(".busy")) {
    form.classList.remove("busy");
    form.removeAttribute("aria-busy");
    const button = form.querySelector("[data-label]");
    if (button) button.textContent = button.dataset.label;
  }
});
