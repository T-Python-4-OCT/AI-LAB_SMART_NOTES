const placeholders = {
  id_title: "Give your note a title",
  id_body: "Start writing here...",
  id_question: "Ask a question...",
};

for (const [id, text] of Object.entries(placeholders)) {
  const field = document.getElementById(id);
  if (field) {
    field.placeholder = text;
    field.dir = "auto";
  }
}

const examples = document.querySelector(".examples");
if (examples) {
  examples.hidden = false;
  const question = document.getElementById("id_question");
  examples.querySelectorAll("button").forEach(button => {
    button.addEventListener("click", () => {
      question.value = button.textContent;
      question.focus();
    });
  });
}

document.querySelectorAll(".tags").forEach(container => {
  const tags = container.textContent.split(",");
  container.replaceChildren();
  for (const tag of tags) {
    const name = tag.trim().replace(/^#+/, "");
    if (!name) continue;
    const badge = document.createElement("bdi");
    badge.textContent = "#" + name;
    container.append(badge);
  }
});

document.querySelectorAll("form[data-ai]").forEach(form => {
  const button = form.querySelector("button");
  const original = Array.from(button.childNodes);
  form.addEventListener("submit", event => {
    if (button.disabled) {
      event.preventDefault();
      return;
    }
    button.disabled = true;
    button.textContent = "Working...";
  });
  window.addEventListener("pageshow", () => {
    button.disabled = false;
    button.replaceChildren(...original);
  });
});
