const form = document.querySelector("#question-form");
const input = document.querySelector("#question");
const submit = document.querySelector("#submit-question");
const responsePanel = document.querySelector("#response-panel");
const answer = document.querySelector("#answer");
const queryError = document.querySelector("#query-error");

for (const button of document.querySelectorAll(".example-prompts button")) {
  button.addEventListener("click", () => {
    input.value = button.textContent.trim();
    input.focus();
  });
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  if (submit.disabled) {
    return;
  }

  const question = input.value.trim();
  if (!question) {
    input.value = "";
    input.reportValidity();
    return;
  }

  responsePanel.hidden = false;
  answer.textContent = "Looking up inventory…";
  queryError.textContent = "";
  submit.disabled = true;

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
      throw new Error("The query failed");
    }

    const data = await response.json();
    if (typeof data?.answer !== "string" || !data.answer.trim()) {
      throw new Error("The response contained no answer");
    }

    answer.textContent = data.answer.trim();
  } catch {
    answer.textContent = "";
    queryError.textContent = errorMessage;
  } finally {
    submit.disabled = false;
  }
});
