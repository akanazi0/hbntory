const userBadge = document.querySelector("#user-badge");
const logoutBtn = document.querySelector("#logout-btn");
const branchTitle = document.querySelector("#branch-title");
const errorBox = document.querySelector("#error-box");
const stockList = document.querySelector("#stock-list");

function showError(message) {
  errorBox.textContent = message;
  errorBox.hidden = !message;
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
    throw new Error(data.detail || "Request failed");
  }

  return data;
}

async function loadStock() {
  const stockItems = await api("/stock");
  if (!stockItems) return;

  if (stockItems.length === 0) {
    showEmptyStock();
    return;
  }

  stockItems.sort((a, b) => {
    if (a.product_id < b.product_id) return -1;
    if (a.product_id > b.product_id) return 1;
    return 0;
  });
  stockList.replaceChildren(...stockItems.map(createStockRow));
}

function showEmptyStock() {
  stockList.innerHTML = '<tr><td colspan="3">No products in this branch yet.</td></tr>';
}

function createStockRow(item) {
  const row = document.createElement("tr");
  row.innerHTML = `
    <td></td>
    <td>
      <div class="quantity-control">
        <button type="button" class="small-btn" aria-label="Decrease quantity">−</button>
        <input type="number" min="0" step="1" required inputmode="numeric">
        <button type="button" class="small-btn" aria-label="Increase quantity">+</button>
      </div>
    </td>
    <td class="action-group">
      <button type="button" class="small-btn danger-btn">Remove</button>
    </td>
  `;

  const input = row.querySelector("input");
  const [minusBtn, plusBtn, removeBtn] = row.querySelectorAll("button");
  let savedQuantity = item.quantity;
  let saving = false;

  row.cells[0].textContent = item.product_id;
  input.setAttribute("aria-label", `Quantity for ${item.product_id}`);
  input.value = savedQuantity;

  function updateControls() {
    input.readOnly = saving;
    minusBtn.disabled = saving || input.valueAsNumber === 0;
    plusBtn.disabled = saving;
    removeBtn.disabled = saving;
  }

  async function saveQuantity(adjustment = 0) {
    if (saving) return;

    const quantity = input.valueAsNumber + adjustment;
    if (!input.validity.valid || !Number.isSafeInteger(quantity) || quantity < 0) {
      showError("Enter a whole number of 0 or more.");
      input.value = savedQuantity;
      updateControls();
      return;
    }

    const change = quantity - savedQuantity;
    if (change === 0) {
      input.value = savedQuantity;
      updateControls();
      return;
    }

    showError("");
    saving = true;
    updateControls();
    try {
      const stock = await api(`/stock/${item.id}`, "PATCH", { change });
      if (stock) savedQuantity = stock.quantity;
    } catch (error) {
      showError(error.message);
    } finally {
      input.value = savedQuantity;
      saving = false;
      updateControls();
    }
  }

  input.addEventListener("input", updateControls);
  input.addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    event.preventDefault();
    saveQuantity();
  });
  row.addEventListener("focusout", (event) => {
    if (!row.contains(event.relatedTarget)) saveQuantity();
  });
  row.addEventListener("pointerdown", (event) => {
    // Keep a click on a row button from saving the draft before the click runs.
    if (document.activeElement === input && event.target.closest("button")) {
      event.preventDefault();
    }
  });
  minusBtn.onclick = () => saveQuantity(-1);
  plusBtn.onclick = () => saveQuantity(1);
  removeBtn.onclick = async () => {
    if (saving || !confirm("Remove this product from branch stock?")) return;

    showError("");
    saving = true;
    updateControls();
    try {
      if (await api(`/stock/${item.id}`, "DELETE")) {
        row.remove();
        if (stockList.rows.length === 0) showEmptyStock();
      }
    } catch (error) {
      showError(error.message);
    } finally {
      saving = false;
      updateControls();
    }
  };

  updateControls();
  return row;
}

logoutBtn.addEventListener("click", signOut);

async function init() {
  const user = await api("/auth/me");
  if (!user) return;

  if (user.role === "admin") {
    window.location.replace("../admin/");
    return;
  }

  userBadge.textContent = `${user.username} · branch #${user.branch_id}`;
  if (user.branch_location) {
    branchTitle.textContent = `${user.branch_location} Branch Stock`;
  }

  await loadStock();
}

init();
