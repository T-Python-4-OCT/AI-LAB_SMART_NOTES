// 1. The light and dark button.
document.querySelector(".theme").addEventListener("click", function () {
  const root = document.documentElement;
  root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
  try { localStorage.setItem("theme", root.dataset.theme); } catch (error) { /* storage is off */ }
});

// 2. The AI forms work without loading the whole page again.
//    Django still sends a full page. We take only the part that changed.
function showError(text) {
  const message = document.createElement("p");
  message.className = "message";
  message.textContent = text;
  document.querySelector("#messages").replaceChildren(message);
}

document.addEventListener("submit", async function (event) {
  const form = event.target;
  if (!form.matches("form[data-ai]")) return;
  event.preventDefault();

  const data = new FormData(form);
  const button = form.querySelector("button");
  const label = button.querySelector("span");
  const text = label.textContent;
  button.disabled = true;                 // stops a second click
  button.classList.add("loading");
  label.textContent = "Thinking…";

  try {
    const response = await fetch(form.action, { method: "POST", body: data });
    if (!response.ok) throw new Error("The server sent " + response.status);
    const page = new DOMParser().parseFromString(await response.text(), "text/html");

    const messages = page.querySelector("#messages");
    document.querySelector("#messages").replaceWith(messages);

    // After an error, keep the old part, so the question is not lost.
    if (!messages.children.length) {
      const oldPart = form.closest("[data-part]");
      const newPart = page.getElementById(oldPart.id);
      oldPart.replaceWith(newPart);
      newPart.querySelector("button").focus({ preventScroll: true });
      return;
    }
  } catch (error) {
    showError("Something went wrong. Check the server and try again.");
  }
  button.disabled = false;
  button.classList.remove("loading");
  label.textContent = text;
});
