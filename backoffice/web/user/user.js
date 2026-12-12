const SUPPLIER_API = "http://localhost:5001/api/v1";

const userBadge = document.querySelector("#user-badge");
const logoutBtn = document.querySelector("#logout-btn");
const branchTitle = document.querySelector("#branch-title");
const errorBox = document.querySelector("#error-box");
const addForm = document.querySelector("#add-form");
const productInput = document.querySelector("#product-input");
const catalogList = document.querySelector("#catalog-list");
const quantityInput = document.querySelector("#quantity-input");
const stockList = document.querySelector("#stock-list");

let currentUser = null;
let stockItems = [];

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

async function loadCatalogSuggestions() {
  try {
    const response = await fetch(`${SUPPLIER_API}/products?limit=100`);
    if (!response.ok) return;

    const data = await response.json();
    const products = Array.isArray(data) ? data : (data.results || []);

    catalogList.innerHTML = "";
    for (const product of products) {
      const option = document.createElement("option");
      option.value = product.sku || String(product.id);
      if (product.name) {
        option.label = product.name;
      }
      catalogList.append(option);
    }
  } catch {
    // Supplier catalog on port 5001 is optional; user can still type any product ID
  }
}

async function loadStock() {
  const data = await api("/stock");
  if (!data) return;

  stockItems = data;
  renderTable();
}

async function updateStock(id, change) {
  showError("");
  try {
    await api(`/stock/${id}`, "PATCH", { change });
    await loadStock();
  } catch (error) {
    showError(error.message);
  }
}

async function removeStock(id) {
  if (!confirm("Remove this product from branch stock?")) return;

  showError("");
  try {
    await api(`/stock/${id}`, "DELETE");
    await loadStock();
  } catch (error) {
    showError(error.message);
  }
}

function renderTable() {
  stockList.innerHTML = "";

  if (stockItems.length === 0) {
    stockList.innerHTML = '<tr><td colspan="3">No products in this branch yet.</td></tr>';
    return;
  }

  for (const item of stockItems) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td></td>
      <td></td>
      <td class="action-group">
        <button type="button" class="small-btn">-1</button>
        <button type="button" class="small-btn">+1</button>
        <button type="button" class="small-btn danger-btn">Remove</button>
      </td>
    `;

    row.cells[0].textContent = item.product_id;
    row.cells[1].textContent = item.quantity;

    const [minusBtn, plusBtn, removeBtn] = row.querySelectorAll("button");
    minusBtn.disabled = item.quantity === 0;
    minusBtn.onclick = () => updateStock(item.id, -1);
    plusBtn.onclick = () => updateStock(item.id, 1);
    removeBtn.onclick = () => removeStock(item.id);

    stockList.append(row);
  }
}

addForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  showError("");

  const productId = productInput.value.trim();
  const quantity = Number(quantityInput.value);
  if (!productId) return;

  try {
    const existing = stockItems.find((item) => item.product_id === productId);
    if (existing) {
      await api(`/stock/${existing.id}`, "PATCH", { change: quantity });
    } else {
      await api("/stock", "POST", {
        branch_id: currentUser.branch_id,
        product_id: productId,
        quantity,
      });
    }

    productInput.value = "";
    quantityInput.value = 1;
    await loadStock();
  } catch (error) {
    showError(error.message);
  }
});

logoutBtn.addEventListener("click", signOut);

async function init() {
  const user = await api("/auth/me");
  if (!user) return;

  if (user.role === "admin") {
    window.location.replace("../admin/");
    return;
  }

  currentUser = user;
  userBadge.textContent = `${user.username} · branch #${user.branch_id}`;
  branchTitle.textContent = `Branch #${user.branch_id} Stock`;

  await loadStock();
  loadCatalogSuggestions();
}

init();
