const logoutBtn = document.querySelector("#logout-btn");
const branchTitle = document.querySelector("#branch-title");
const errorBox = document.querySelector("#error-box");
const stockList = document.querySelector("#stock-list");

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

function setupProductDialog(branchId) {
  const openButton = document.querySelector("#add-product");
  const dialog = document.querySelector("#product-dialog");
  const form = document.querySelector("#product-form");
  const formError = form.querySelector("[role='alert']");
  const { product_id: select, quantity, cancel, save } = form.elements;

  openButton.disabled = false;
  openButton.onclick = async () => {
    form.reset();
    showError("", formError);
    openButton.disabled = true;
    select.disabled = true;
    save.disabled = true;
    select.replaceChildren(new Option("Loading products…", ""));
    dialog.showModal();

    try {
      const products = await api("/products");
      if (!products || !dialog.open) return;
      if (!products.length) {
        select.replaceChildren(new Option("No products available", ""));
        return;
      }

      select.replaceChildren(new Option("Select a product", ""));
      for (const { sku, name } of products) {
        select.add(new Option(`${sku} – ${name}`, sku));
      }
      select.disabled = false;
      save.disabled = false;
      select.focus();
    } catch (error) {
      select.replaceChildren(new Option("Catalog unavailable", ""));
      showError(error.message, formError);
    } finally {
      openButton.disabled = false;
    }
  };

  cancel.onclick = () => dialog.close();
  dialog.addEventListener("cancel", (event) => {
    if (cancel.disabled) event.preventDefault();
  });

  form.onsubmit = async (event) => {
    event.preventDefault();
    if (save.disabled) return;
    showError("", formError);
    for (const control of form.elements) control.disabled = true;
    try {
      const stock = await api("/stock", "POST", {
        branch_id: branchId,
        product_id: select.value,
        quantity: quantity.valueAsNumber,
      });
      if (!stock) return;
    } catch (error) {
      showError(error.message, formError);
      return;
    } finally {
      for (const control of form.elements) control.disabled = false;
    }

    dialog.close();
    showError("");
    await loadStock().catch((error) => showError(error.message));
  };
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

  row.cells[0].textContent = item.product?.name
    ? `${item.product_id} – ${item.product.name}`
    : item.product_id;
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

  if (user.branch_location) {
    branchTitle.textContent = `${user.branch_location} Branch Stock`;
  }

  setupProductDialog(user.branch_id);
  await loadStock();
}

init().catch((error) => showError(error.message));
