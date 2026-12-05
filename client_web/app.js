const form = document.querySelector("#question-form");
const input = document.querySelector("#question");
const submit = document.querySelector("#submit-question");
const feed = document.querySelector("#feed");
const emptyState = document.querySelector("#empty-state");
const suggestions = document.querySelector(".suggestions");
const thread = document.querySelector("#thread");
const template = document.querySelector("#turn-template");
let isSending = false;

function updateSubmitButton() {
  submit.disabled = isSending || !input.value.trim();
}

input.addEventListener("input", updateSubmitButton);
window.addEventListener("pageshow", updateSubmitButton);
updateSubmitButton();

for (const suggestion of suggestions.querySelectorAll(".suggestion-chip")) {
  suggestion.addEventListener("click", () => {
    input.value = suggestion.textContent.trim();
    updateSubmitButton();
    input.focus({ preventScroll: true });
  });
}

async function hideWelcome() {
  if (emptyState.hidden) {
    return;
  }

  suggestions.inert = true;
  if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    await emptyState.animate(
      [
        { opacity: 1, transform: "translateY(0)" },
        { opacity: 0, transform: "translateY(-8px)" },
      ],
      { duration: 250, easing: "ease", fill: "forwards" },
    ).finished;
  }
  emptyState.hidden = true;
  suggestions.hidden = true;
}

async function requestAnswer(question) {
  let errorMessage = "Unable to reach the inventory assistant service. Please try again later.";

  try {
    const response = await fetch("http://localhost:8001/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
      signal: AbortSignal.timeout(10000),
    });

    errorMessage = "The inventory assistant service could not return an answer. Please try again later.";
    if (!response.ok) {
      throw new Error("Inventory query failed");
    }

    const data = await response.json();
    if (typeof data?.answer !== "string" || !data.answer.trim()) {
      throw new Error("The response contained no answer");
    }

    return { message: data.answer.trim(), failed: false };
  } catch {
    return { message: errorMessage, failed: true };
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const question = input.value.trim();
  if (isSending || !question) {
    return;
  }

  input.value = "";
  isSending = true;
  updateSubmitButton();
  input.focus({ preventScroll: true });

  const pendingAnswer = requestAnswer(question);
  await hideWelcome();

  const turn = template.content.firstElementChild.cloneNode(true);
  turn.querySelector(".question-bubble").textContent = question;
  thread.append(turn);
  feed.scrollTop = feed.scrollHeight;

  const { message, failed } = await pendingAnswer;
  const nearBottom = feed.scrollHeight - feed.clientHeight - feed.scrollTop < 24;
  const reply = turn.querySelector(".response-card");
  const replyText = turn.querySelector(".reply-text");
  if (failed) {
    reply.classList.add("reply-error");
    replyText.setAttribute("role", "alert");
  }
  replyText.textContent = message;
  turn.querySelector(".loading-card").remove();
  reply.hidden = false;

  if (nearBottom) {
    feed.scrollTop = Math.min(reply.offsetTop, feed.scrollHeight - feed.clientHeight);
  }
  isSending = false;
  updateSubmitButton();
});
