const userBadge = document.querySelector("#user-badge");
const logoutBtn = document.querySelector("#logout-btn");
const errorBox = document.querySelector("#error-box");
const successBox = document.querySelector("#success-box");

const addUserDialog = document.querySelector("#add-user-dialog");
const addUserButton = document.querySelector("#add-user-dialog-open");
const createUserForm = document.querySelector("#create-user-form");
const usernameInput = document.querySelector("#username-input");
const passwordInput = document.querySelector("#password-input");
const branchSelect = document.querySelector("#branch-select");
const usersList = document.querySelector("#users-list");

const passwordDialog = document.querySelector("#password-dialog");
const passwordDialogUser = document.querySelector("#password-dialog-user");
const changePasswordForm = document.querySelector("#change-password-form");
const newPasswordInput = document.querySelector("#new-password-input");

const branchDialog = document.querySelector("#branch-dialog");
const addBranchButton = document.querySelector("#branch-dialog-open");
const branchDialogTitle = document.querySelector("#branch-dialog-title");
const branchSubmit = document.querySelector("#branch-submit");
const createBranchForm = document.querySelector("#create-branch-form");
const branchNameInput = document.querySelector("#branch-name-input");
const branchLocationInput = document.querySelector("#branch-location-input");
const branchesList = document.querySelector("#branches-list");

let branches = [];
let users = [];
let editingBranchId = null;
let passwordUserId = null;

function showError(message, target = errorBox) {
  target.textContent = message;
  target.hidden = !message;
}

function signOut() {
  sessionStorage.removeItem("hb_token");
  window.location.replace("../login/");
}

async function api(path, method = "GET", body = null) {
  const token = sessionStorage.getItem("hb_token");
  if (!token) {
    signOut();
    return null;
  }

  const options = {
    method,
    headers: { Authorization: `Bearer ${token}` },
  };

  if (body) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }

  const response = await fetch(path, options);
  if (response.status === 401) {
    signOut();
    return null;
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(data.detail) ? data.detail[0]?.msg : data.detail;
    throw new Error(detail || "Request failed");
  }

  return data;
}

async function loadData() {
  const [branchesData, usersData] = await Promise.all([
    api("/branches"),
    api("/users"),
  ]);

  if (!branchesData || !usersData) return;

  branches = branchesData;
  users = usersData;

  renderBranchDropdown();
  renderUsersTable();
  renderBranchesTable();
}

function renderBranchDropdown() {
  const selectedBranch = branchSelect.value;
  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = branches.length ? "Select a branch" : "Add a branch first";
  placeholder.disabled = true;
  placeholder.defaultSelected = true;
  branchSelect.replaceChildren(placeholder);

  for (const branch of branches) {
    const option = document.createElement("option");
    option.value = branch.id;
    option.textContent = `${branch.name} (${branch.location})`;
    branchSelect.append(option);
  }

  if (branches.some((branch) => String(branch.id) === selectedBranch)) {
    branchSelect.value = selectedBranch;
  }
}

function renderUsersTable() {
  usersList.innerHTML = "";

  for (const user of users) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td></td>
      <td></td>
      <td></td>
      <td class="action-group"></td>
    `;

    row.cells[0].textContent = user.username;
    row.cells[1].textContent = user.role;

    if (user.role === "admin") {
      row.cells[2].textContent = "All branches";
      row.cells[3].textContent = "Protected";
      usersList.append(row);
      continue;
    }

    // Branch selector for moving staff between branches
    const select = document.createElement("select");
    for (const branch of branches) {
      const option = document.createElement("option");
      option.value = branch.id;
      option.textContent = branch.name;
      option.selected = branch.id === user.branch_id;
      select.append(option);
    }
    select.onchange = () => updateUser(user.id, { branch_id: Number(select.value) });
    row.cells[2].append(select);

    // Password reset and delete buttons
    const passBtn = document.createElement("button");
    passBtn.type = "button";
    passBtn.className = "small-btn";
    passBtn.textContent = "Password";
    passBtn.setAttribute("aria-haspopup", "dialog");
    passBtn.setAttribute("aria-controls", "password-dialog");
    passBtn.setAttribute("aria-label", `Change password for ${user.username}`);
    passBtn.onclick = () => openPasswordDialog(user);

    const deleteBtn = document.createElement("button");
    deleteBtn.type = "button";
    deleteBtn.className = "small-btn danger-btn";
    deleteBtn.textContent = "Delete";
    deleteBtn.onclick = () => deleteUser(user.id);

    row.cells[3].append(passBtn, deleteBtn);
    usersList.append(row);
  }
}

function renderBranchesTable() {
  const focusedBranchId = document.activeElement?.dataset.editBranch;
  branchesList.innerHTML = "";

  if (branches.length === 0) {
    branchesList.innerHTML = '<tr><td colspan="4">No branches created yet.</td></tr>';
    return;
  }

  for (const branch of branches) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td></td>
      <td></td>
      <td></td>
      <td class="action-group">
        <button type="button" class="small-btn">Edit</button>
        <button type="button" class="small-btn danger-btn">Delete</button>
      </td>
    `;

    row.cells[0].textContent = branch.id;
    row.cells[1].textContent = branch.name;
    row.cells[2].textContent = branch.location;

    const [editBtn, deleteBtn] = row.querySelectorAll("button");
    editBtn.dataset.editBranch = branch.id;
    editBtn.setAttribute("aria-label", `Edit branch ${branch.name}`);
    editBtn.onclick = () => openBranchDialog(branch);
    deleteBtn.onclick = () => deleteBranch(branch.id);

    branchesList.append(row);
    if (focusedBranchId === String(branch.id)) {
      editBtn.focus();
    }
  }
}

async function updateUser(userId, payload) {
  showError("");
  try {
    await api(`/users/${userId}`, "PATCH", payload);
    await loadData();
  } catch (error) {
    showError(error.message);
    await loadData();
  }
}

function openPasswordDialog(user) {
  passwordUserId = user.id;
  passwordDialogUser.textContent = user.username;
  passwordDialog.showModal();
}

async function deleteUser(userId) {
  if (!confirm("Delete this user?")) return;

  showError("");
  try {
    await api(`/users/${userId}`, "DELETE");
    await loadData();
  } catch (error) {
    showError(error.message);
  }
}

function openBranchDialog(branch = null) {
  editingBranchId = branch?.id ?? null;
  branchDialogTitle.textContent = branch ? "Edit branch" : "Add branch";
  branchSubmit.textContent = branch ? "Save changes" : "Create branch";
  branchNameInput.value = branch?.name ?? "";
  branchLocationInput.value = branch?.location ?? "";
  branchDialog.showModal();
}

async function deleteBranch(branchId) {
  if (!confirm("Delete this branch?")) return;

  showError("");
  try {
    await api(`/branches/${branchId}`, "DELETE");
    await loadData();
  } catch (error) {
    showError(error.message);
  }
}

function bindDialogForm(dialog, form, save, afterSave = loadData) {
  const formError = form.querySelector("[role='alert']");
  const cancel = form.querySelector("[type='button']");
  const submit = form.querySelector("[type='submit']");

  cancel.addEventListener("click", () => dialog.close());

  dialog.addEventListener("cancel", (event) => {
    if (submit.disabled) event.preventDefault();
  });

  dialog.addEventListener("close", () => {
    form.reset();
    showError("", formError);
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submit.disabled) return;

    showError("");
    showError("", formError);
    successBox.hidden = true;
    submit.disabled = true;
    cancel.disabled = true;

    try {
      if (!(await save())) return;
    } catch (error) {
      showError(error.message, formError);
      return;
    } finally {
      submit.disabled = false;
      cancel.disabled = false;
    }

    dialog.close();
    try {
      await afterSave();
    } catch (error) {
      showError(error.message);
    }
  });
}

addUserButton.addEventListener("click", () => addUserDialog.showModal());
addBranchButton.addEventListener("click", () => openBranchDialog());

bindDialogForm(addUserDialog, createUserForm, () =>
  api("/users", "POST", {
    username: usernameInput.value.trim(),
    password: passwordInput.value,
    role: "user",
    branch_id: Number(branchSelect.value),
  })
);

bindDialogForm(
  passwordDialog,
  changePasswordForm,
  () => api(`/users/${passwordUserId}`, "PATCH", { password: newPasswordInput.value }),
  () => {
    successBox.hidden = false;
  }
);

bindDialogForm(branchDialog, createBranchForm, () => {
  const branch = {
    name: branchNameInput.value.trim(),
    location: branchLocationInput.value.trim(),
  };

  if (editingBranchId === null) {
    return api("/branches", "POST", branch);
  }

  return api(`/branches/${editingBranchId}`, "PATCH", branch);
});

logoutBtn.addEventListener("click", signOut);

async function init() {
  const user = await api("/auth/me");
  if (!user) return;

  if (user.role !== "admin") {
    window.location.replace("../user/");
    return;
  }

  userBadge.textContent = `${user.username} · admin`;
  await loadData();
}

init().catch((error) => showError(error.message));
