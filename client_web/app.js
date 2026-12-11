const API_URL = "http://localhost:8001/query";

const form = document.querySelector("#composer");
const input = document.querySelector("#question");
const sendBtn = form.elements.send;
const thread = document.querySelector("#thread");
const welcome = document.querySelector(".welcome");
const newChatBtn = document.querySelector("#new-chat");
const confirmDialog = document.querySelector("#confirm");
const turnTemplate = document.querySelector("#turn");
const allowMotion = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;

let isLoading = false;
let activeRequest = null;

function resizeInput() {
  input.style.height = "auto";
  input.style.height = `${input.scrollHeight}px`;
}

function updateButtons() {
  sendBtn.disabled = isLoading || !input.value.trim();
  newChatBtn.disabled = thread.childElementCount === 0;
}

function scrollToBottom(element) {
  if (!element.isConnected) return;
  element.scrollIntoView({
    behavior: allowMotion ? "smooth" : "auto",
    block: "nearest",
  });
}

function animateDialog(opening) {
  const frames = [
    { opacity: 0, transform: "scale(0.95) translateY(8px)" },
    { opacity: 1, transform: "scale(1) translateY(0)" },
  ];

  return confirmDialog.animate(opening ? frames : frames.reverse(), {
    duration: allowMotion ? (opening ? 200 : 150) : 0,
    easing: "cubic-bezier(0.16, 1, 0.3, 1)",
  }).finished;
}

function formatAnswer(text) {
  const safe = text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\bProduct\s+\d+\b/gi, "<code>$&</code>");

  const blocks = [];
  let listItems = [];

  for (const rawLine of safe.split("\n")) {
    const line = rawLine.trim();
    if (/^[-*]\s+/.test(line)) {
      listItems.push(`<li>${line.replace(/^[-*]\s+/, "")}</li>`);
      continue;
    }

    if (listItems.length > 0) {
      blocks.push(`<ul>${listItems.join("")}</ul>`);
      listItems = [];
    }

    if (line) {
      blocks.push(`<p>${line}</p>`);
    }
  }

  if (listItems.length > 0) {
    blocks.push(`<ul>${listItems.join("")}</ul>`);
  }

  return blocks.join("");
}

function createTurn(question) {
  const turn = turnTemplate.content.firstElementChild.cloneNode(true);
  turn.querySelector(".user p").textContent = question;
  thread.append(turn);
  scrollToBottom(turn);
  return turn;
}

async function fetchAnswer(question) {
  activeRequest = new AbortController();
  const timeoutId = setTimeout(() => activeRequest.abort("timeout"), 10000);

  try {
    const response = await fetch(API_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
      signal: activeRequest.signal,
    });

    if (!response.ok) {
      throw new Error("Bad response");
    }

    const data = await response.json();
    if (typeof data?.answer !== "string" || !data.answer.trim()) {
      throw new Error("Empty answer");
    }

    return data.answer.trim();
  } finally {
    clearTimeout(timeoutId);
    activeRequest = null;
  }
}

async function handleSubmit(event) {
  event.preventDefault();
  const question = input.value.trim();
  if (!question || isLoading) return;

  const turn = createTurn(question);
  const replyBox = turn.querySelector(".reply");
  const answerBox = turn.querySelector(".answer");
  const copyBtn = turn.querySelector(".copy");

  input.value = "";
  resizeInput();
  isLoading = true;
  updateButtons();
  input.focus();

  try {
    const answer = await fetchAnswer(question);
    answerBox.classList.remove("loading");
    replyBox.dir = /[\u0600-\u06FF]/.test(answer) ? "rtl" : "ltr";
    answerBox.innerHTML = formatAnswer(answer);
    copyBtn.hidden = false;
  } catch (error) {
    if (error === "reset") return;
    answerBox.classList.remove("loading");
    answerBox.dataset.state = "error";
    answerBox.textContent = error === "timeout"
      ? "The inventory service timed out. Please ask again."
      : "Couldn’t reach the inventory service. Check that it’s running.";
  } finally {
    isLoading = false;
    updateButtons();
    scrollToBottom(turn);
  }
}

async function resetChat() {
  activeRequest?.abort("reset");
  await animateDialog(false);
  confirmDialog.close();

  await thread.animate(
    [
      { opacity: 1, transform: "translateY(0)" },
      { opacity: 0, transform: "translateY(10px)" },
    ],
    { duration: allowMotion ? 200 : 0, easing: "ease-out" }
  ).finished;

  thread.replaceChildren();
  updateButtons();

  welcome.animate(
    [
      { opacity: 0, transform: "translateY(12px)" },
      { opacity: 1, transform: "translateY(0)" },
    ],
    { duration: allowMotion ? 280 : 0, easing: "cubic-bezier(0.16, 1, 0.3, 1)" }
  );

  input.focus();
}

async function copyAnswer(copyBtn) {
  const answerText = copyBtn.closest(".reply").querySelector(".answer").innerText;
  await navigator.clipboard.writeText(answerText);
  copyBtn.textContent = "Copied";
  setTimeout(() => {
    copyBtn.textContent = "Copy answer";
  }, 1500);
}

form.addEventListener("submit", handleSubmit);

input.addEventListener("input", () => {
  resizeInput();
  updateButtons();
});

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    if (!sendBtn.disabled) form.requestSubmit();
  }
});

newChatBtn.addEventListener("click", () => {
  confirmDialog.showModal();
  animateDialog(true);
});

confirmDialog.querySelector("form").addEventListener("submit", async (event) => {
  event.preventDefault();
  await animateDialog(false);
  confirmDialog.close();
});

document.addEventListener("click", async (event) => {
  const button = event.target.closest("button");
  if (!button) return;

  if (button.dataset.question) {
    input.value = button.dataset.question;
    resizeInput();
    updateButtons();
    input.focus();
  } else if (button.classList.contains("copy")) {
    await copyAnswer(button);
  } else if (button.id === "reset") {
    await resetChat();
  }
});
