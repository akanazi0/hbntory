const loginForm = document.querySelector("#login-form");
const errorBox = document.querySelector("#error-box");
const submitButton = document.querySelector("#login-btn");

function showError(message) {
  errorBox.textContent = message;
  errorBox.hidden = false;
}

function clearError() {
  errorBox.textContent = "";
  errorBox.hidden = true;
}

async function readJsonSafely(response) {
  try {
    return await response.json();
  } catch {
    return {};
  }
}

async function requestToken(username, password) {
  const formBody = new URLSearchParams();
  formBody.append("username", username);
  formBody.append("password", password);

  const response = await fetch("/auth/login", {
    method: "POST",
    body: formBody,
  });

  const data = await readJsonSafely(response);
  if (!response.ok) {
    const detail = Array.isArray(data?.detail) ? data.detail[0]?.msg : data?.detail;
    throw new Error(typeof detail === "string" ? detail : "Invalid username or password");
  }

  return data.access_token;
}

async function getCurrentUser(token) {
  const response = await fetch("/auth/me", {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });

  const data = await readJsonSafely(response);
  if (!response.ok) {
    const detail = Array.isArray(data?.detail) ? data.detail[0]?.msg : data?.detail;
    throw new Error(typeof detail === "string" ? detail : "Could not load user profile");
  }

  return data;
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearError();
  submitButton.disabled = true;

  const username = loginForm.username.value.trim();
  const password = loginForm.password.value;

  try {
    const token = await requestToken(username, password);
    sessionStorage.setItem("hb_token", token);

    const user = await getCurrentUser(token);
    if (user.role === "admin") {
      window.location.href = "../admin/";
    } else {
      window.location.href = "../user/";
    }
  } catch (error) {
    showError(error.message);
    submitButton.disabled = false;
  }
});
