const API_URL = "http://localhost:8001/query";

const form = document.querySelector("#composer");
const input = document.querySelector("#question");
const sendBtn = form.elements.send;
const thread = document.querySelector("#thread");
const welcome = document.querySelector(".welcome");
const newChatBtn = document.querySelector("#new-chat");
const confirmDialog = document.querySelector("#confirm");
const allowMotion = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;

let isLoading = false;
let activeRequest = null;

// Auto-grow textarea height (needed for Firefox since CSS field-sizing isn't supported yet)
function resizeInput() {
  input.style.height = "auto";
  input.style.height = `${input.scrollHeight}px`;
}

// Keep New Chat enabled while loading so it doesn't flicker on fast errors
function updateButtons() {
  sendBtn.disabled = isLoading || !input.value.trim();
  newChatBtn.disabled = !thread.childElementCount;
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

input.addEventListener("input", () => {
  resizeInput();
  updateButtons();
});

// Submit on Enter, allow newline with Shift+Enter (ignore IME composition)
input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    if (!sendBtn.disabled) form.requestSubmit();
  }
});

// Sanitize HTML first to prevent XSS, then format bold text, lists, and SKU codes
function formatAnswer(text) {
  const safe = text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\bHB-[A-Z0-9]+-\d+\b/g, "<code>$&</code>");

  const html = [];
  let listItems = [];

  for (const raw of safe.split("\n")) {
    const line = raw.trim();
    if (/^[-*]\s+/.test(line)) {
      listItems.push(`<li>${line.replace(/^[-*]\s+/, "")}</li>`);
    } else {
      if (listItems.length) {
        html.push(`<ul>${listItems.join("")}</ul>`);
        listItems = [];
      }
      if (line) html.push(`<p>${line}</p>`);
    }
  }
  if (listItems.length) html.push(`<ul>${listItems.join("")}</ul>`);
  return html.join("");
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = input.value.trim();
  if (!question || isLoading) return;

  const turn = document.querySelector("#turn").content.firstElementChild.cloneNode(true);
  const answerBox = turn.querySelector(".answer");
  turn.querySelector(".user p").textContent = question;
  thread.append(turn);
  turn.scrollIntoView({ behavior: allowMotion ? "smooth" : "auto", block: "nearest" });

  input.value = "";
  resizeInput();
  isLoading = true;
  updateButtons();
  input.focus();

  // Track the active fetch so we can abort it on timeout or chat reset
  activeRequest = new AbortController();
  const timeout = setTimeout(() => activeRequest.abort("timeout"), 10000);

  try {
    const res = await fetch(API_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
      signal: activeRequest.signal,
    });
    if (!res.ok) throw new Error("Bad response");

    const data = await res.json();
    if (typeof data?.answer !== "string" || !data.answer.trim()) {
      throw new Error("Empty answer");
    }

    answerBox.classList.remove("loading");
    // Switch reply layout to RTL if the response contains Arabic characters
    turn.querySelector(".reply").dir = /[\u0600-\u06FF]/.test(data.answer) ? "rtl" : "ltr";
    answerBox.innerHTML = formatAnswer(data.answer.trim());
    turn.querySelector(".copy").hidden = false;
  } catch (err) {
    if (err === "reset") return;
    answerBox.classList.remove("loading");
    answerBox.dataset.state = "error";
    answerBox.textContent = err === "timeout"
      ? "The inventory service timed out. Please ask again."
      : "Couldn’t reach the inventory service. Check that it’s running.";
  } finally {
    clearTimeout(timeout);
    activeRequest = null;
    isLoading = false;
    updateButtons();
    if (turn.isConnected) {
      turn.scrollIntoView({ behavior: allowMotion ? "smooth" : "auto", block: "nearest" });
    }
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

// Event delegation for suggestion chips, copy buttons, and modal reset
document.addEventListener("click", async (event) => {
  const btn = event.target.closest("button");
  if (!btn) return;

  if (btn.dataset.question) {
    input.value = btn.dataset.question;
    resizeInput();
    updateButtons();
    input.focus();
  } else if (btn.classList.contains("copy")) {
    const text = btn.closest(".reply").querySelector(".answer").innerText;
    await navigator.clipboard.writeText(text);
    btn.textContent = "Copied";
    setTimeout(() => { btn.textContent = "Copy answer"; }, 1500);
  } else if (btn.id === "reset") {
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
});
