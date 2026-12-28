// Runs before the page is drawn, so the page does not flash white in dark mode.
(function () {
  let saved = null;
  try { saved = localStorage.getItem("theme"); } catch (error) { /* storage is off */ }
  const system = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  document.documentElement.dataset.theme = saved || system;
})();
