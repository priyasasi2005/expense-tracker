const API_BASE = "https://expense-tracker-5b6k.onrender.com";
const PALETTE = ["#10b981", "#3b82f6", "#ef4444", "#f59e0b", "#8b5cf6", "#06b6d4", "#6b7280"];

let selectedType = "expense";
let chartInstance = null;

const form = document.getElementById("tx-form");
const typeExpenseBtn = document.getElementById("type-expense");
const typeIncomeBtn = document.getElementById("type-income");
const dateInput = document.getElementById("date");
const filterCategory = document.getElementById("filter-category");
const searchInput = document.getElementById("search-input");
const startDateInput = document.getElementById("start-date");
const endDateInput = document.getElementById("end-date");
const txBody = document.getElementById("tx-body");

dateInput.value = new Date().toISOString().split("T")[0];

const formatINR = (val) =>
  `₹${Number(val).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function formatDisplayDate(iso) {
  const [y, m, d] = iso.split("-");
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `${months[Number(m) - 1]} ${Number(d)}, ${y}`;
}

typeExpenseBtn.addEventListener("click", () => {
  selectedType = "expense";
  typeExpenseBtn.classList.add("active");
  typeIncomeBtn.classList.remove("active");
});

typeIncomeBtn.addEventListener("click", () => {
  selectedType = "income";
  typeIncomeBtn.classList.add("active");
  typeExpenseBtn.classList.remove("active");
});

function renderChart(categories) {
  const ctx = document.getElementById("breakdown-chart").getContext("2d");
  const list = document.getElementById("breakdown-list");
  if (chartInstance) chartInstance.destroy();

  if (!categories.length) {
    list.innerHTML = `<li style="color:#6b7280">No expenses</li>`;
    chartInstance = new Chart(ctx, {
      type: "doughnut",
      data: { labels: ["None"], datasets: [{ data: [1], backgroundColor: ["#e5e7eb"], borderWidth: 0 }] },
      options: { cutout: "66%", plugins: { legend: { display: false }, tooltip: { enabled: false } } },
    });
    return;
  }

  const labels = categories.map((c) => c.category);
  const values = categories.map((c) => c.total);
  const colors = categories.map((_, i) => PALETTE[i % PALETTE.length]);

  chartInstance = new Chart(ctx, {
    type: "doughnut",
    data: { labels, datasets: [{ data: values, backgroundColor: colors, borderWidth: 0 }] },
    options: { cutout: "66%", plugins: { legend: { display: false } } },
  });

  list.innerHTML = categories
    .map((c, i) => `<li><span class="swatch" style="background:${colors[i]}"></span>${escapeHtml(c.category)}</li>`)
    .join("");
}

async function loadSummary() {
  const res = await fetch(`${API_BASE}/api/summary`);
  const data = await res.json();

  document.getElementById("balance").textContent = formatINR(data.balance);
  document.getElementById("total-income").textContent = formatINR(data.total_income);
  document.getElementById("total-expense").textContent = formatINR(data.total_expense);
  document.getElementById("savings-rate").textContent = `${data.savings_rate}%`;

  const clamped = Math.max(0, Math.min(100, data.savings_rate));
  document.getElementById("savings-bar").style.width = `${clamped}%`;

  renderChart(data.categories);
}

async function loadTransactions() {
  const params = new URLSearchParams();
  if (filterCategory.value !== "All") params.append("category", filterCategory.value);
  if (searchInput.value.trim()) params.append("search", searchInput.value.trim());
  if (startDateInput.value) params.append("start_date", startDateInput.value);
  if (endDateInput.value) params.append("end_date", endDateInput.value);

  const res = await fetch(`${API_BASE}/api/transactions?${params.toString()}`);
  const rows = await res.json();

  if (!rows.length) {
    txBody.innerHTML = `<tr><td colspan="6" class="center" style="color:#6b7280;padding:1.5rem">No transactions found</td></tr>`;
    return;
  }

  txBody.innerHTML = rows
    .map(
      (tx) => `
      <tr>
        <td>${formatDisplayDate(tx.date)}</td>
        <td>${escapeHtml(tx.title)}</td>
        <td>${escapeHtml(tx.category)}</td>
        <td><span class="type-pill ${tx.type === "income" ? "type-income" : "type-expense"}">${tx.type}</span></td>
        <td class="right ${tx.type === "income" ? "amt-income" : "amt-expense"}">
          ${tx.type === "income" ? "+" : "-"}${formatINR(tx.amount)}
        </td>
        <td class="center">
          <button class="delete-btn" onclick="deleteTransaction(${tx.id})" title="Delete">🗑</button>
        </td>
      </tr>`
    )
    .join("");
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    title: document.getElementById("title").value.trim(),
    amount: parseFloat(document.getElementById("amount").value),
    category: document.getElementById("category").value,
    type: selectedType,
    date: dateInput.value,
  };

  const res = await fetch(`${API_BASE}/api/transactions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (res.ok) {
    form.reset();
    dateInput.value = new Date().toISOString().split("T")[0];
    selectedType = "expense";
    typeExpenseBtn.classList.add("active");
    typeIncomeBtn.classList.remove("active");
    await Promise.all([loadSummary(), loadTransactions()]);
  }
});

async function deleteTransaction(id) {
  const res = await fetch(`${API_BASE}/api/transactions/${id}`, { method: "DELETE" });
  if (res.ok) {
    await Promise.all([loadSummary(), loadTransactions()]);
  }
}

filterCategory.addEventListener("change", loadTransactions);
searchInput.addEventListener("input", loadTransactions);
startDateInput.addEventListener("change", loadTransactions);
endDateInput.addEventListener("change", loadTransactions);

loadSummary();
loadTransactions();