// 1. The light and dark button.
document.querySelector(".theme").addEventListener("click", function () {
  const root = document.documentElement;
  root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
  try { localStorage.setItem("theme", root.dataset.theme); } catch (error) { /* storage is off */ }
});

// 2. The AI needs a few seconds. Show that, and stop a second click.
document.querySelectorAll("form[data-ai]").forEach(function (form) {
  const button = form.querySelector("button");
  const label = button.querySelector("span");
  const text = label.textContent;

  function setLoading(loading) {
    button.disabled = loading;
    button.classList.toggle("loading", loading);
    label.textContent = loading ? "Thinking…" : text;
  }

  form.addEventListener("submit", function () { setLoading(true); });
  // When the user comes back with the Back button, the button works again.
  window.addEventListener("pageshow", function () { setLoading(false); });
});
