/* Smart Canteen frontend: all displayed values come from Flask APIs. */
const $ = (selector) => document.querySelector(selector);
const charts = {};
let foods = [];
let me = {};

function arrayFrom(payload) {
  return Array.isArray(payload) ? payload : [];
}

async function api(url, options = {}) {
  const response = await fetch(url, {
    credentials: 'same-origin',
    ...options,
    headers: { Accept: 'application/json', ...(options.headers || {}) },
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

function notice(message, type = 'success') {
  $('#notice').innerHTML = `<div class="alert alert-${type} m-3 mb-0" role="alert">${message}</div>`;
}

function badge(status) {
  const style = status === 'Sufficient' ? 'badge-sufficient' : status === 'Low' ? 'badge-low' : 'badge-reorder';
  return `<span class="badge ${style}">${status}</span>`;
}

function noData(canvasId, message = 'No data available.') {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return;
  charts[canvasId]?.destroy();
  delete charts[canvasId];
  canvas.style.display = 'none';
  const panel = canvas.parentElement;
  panel.querySelector('.chart-empty')?.remove();
  const empty = document.createElement('p');
  empty.className = 'chart-empty text-muted text-center py-5 mb-0';
  empty.textContent = message;
  panel.append(empty);
}

function drawChart(canvasId, type, chartData, options = {}) {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return;
  const values = chartData.datasets.flatMap((set) => set.data || []);
  if (!chartData.labels.length || !values.length) return noData(canvasId);
  if (typeof window.Chart !== 'function') return noData(canvasId, 'Charts are unavailable. Refresh after Chart.js has loaded.');

  canvas.parentElement.querySelector('.chart-empty')?.remove();
  canvas.style.display = '';
  charts[canvasId]?.destroy();
  charts[canvasId] = new window.Chart(canvas, {
    type,
    data: chartData,
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: true } },
      ...options,
    },
  });
}

function renderKpis(kpis) {
  const target = $('#kpis');
  if (!kpis || typeof kpis !== 'object') {
    target.innerHTML = '<div class="col-12"><div class="panel text-muted">No dashboard data available.</div></div>';
    return;
  }
  const cards = [
    ['bi-cart', 'Today’s sales', kpis.today_sales],
    ['bi-currency-rupee', 'Revenue', `₹${Number(kpis.revenue || 0).toLocaleString('en-IN')}`],
    ['bi-trash3', 'Food wastage', kpis.waste],
    ['bi-exclamation-triangle', 'Low stock items', kpis.low_stock],
    ['bi-box', 'Food items', kpis.food_items],
    ['bi-star', 'Top item', kpis.top_item || '—'],
  ];
  target.innerHTML = cards.map(([icon, label, value]) => `
    <div class="col-sm-6 col-xl-4"><div class="panel kpi">
      <i class="bi ${icon}"></i><small>${label}</small><strong>${value ?? 0}</strong>
    </div></div>`).join('');
}

async function loadDashboard() {
  try {
    const payload = await api('/api/dashboard');
    // Actual Flask response: { kpis: {...}, trend: [...], food: [...] }.
    // Keep each field isolated so an unexpected field can never turn an API
    // object into the array rendered by the tables/charts.
    const dashboard = payload && typeof payload === 'object' ? payload : {};
    const kpis = dashboard.kpis && typeof dashboard.kpis === 'object' ? dashboard.kpis : null;
    const trend = arrayFrom(dashboard.trend);
    const food = arrayFrom(dashboard.food);
    renderKpis(kpis);
    drawChart('salesChart', 'line', {
      labels: trend.map((row) => row.date),
      datasets: [{ label: 'Portions sold', data: trend.map((row) => Number(row.sales) || 0), borderColor: '#087e70', backgroundColor: '#087e7033', fill: true, tension: 0.3 }],
    });
    drawChart('foodChart', 'bar', {
      labels: food.map((row) => row.name),
      datasets: [{ label: 'Total demand', data: food.map((row) => Number(row.demand) || 0), backgroundColor: '#43a897' }],
    });
    drawChart('wasteChart', 'line', {
      labels: trend.map((row) => row.date),
      datasets: [{ label: 'Waste portions', data: trend.map((row) => Number(row.waste) || 0), borderColor: '#e0704c', backgroundColor: '#e0704c33', fill: true, tension: 0.3 }],
    });
    drawChart('analyticsChart', 'bar', {
      labels: food.map((row) => row.name),
      datasets: [{ label: 'Demand', data: food.map((row) => Number(row.demand) || 0), backgroundColor: '#087e70' }],
    });
    try {
      await loadMetrics();
    } catch (error) {
      console.error('Metrics load failed:', error);
      $('#metrics').innerHTML = '<span class="text-muted">No model metrics available. Train a model first.</span>';
    }
  } catch (error) {
    console.error('Dashboard load failed:', error);
    renderKpis(null);
    ['salesChart', 'foodChart', 'wasteChart', 'analyticsChart'].forEach((id) => noData(id, error.message));
    notice(`Could not load dashboard: ${error.message}`, 'danger');
  }
}

async function loadMetrics() {
  // Actual Flask response: [{ model_name, mae, rmse, r2, trained_at }, ...]
  const metrics = arrayFrom(await api('/api/metrics'));
  $('#metrics').innerHTML = metrics.length ? `<table class="table mb-0"><thead><tr><th>Model</th><th>MAE</th><th>RMSE</th><th>R²</th></tr></thead><tbody>${metrics.map((metric) => `<tr><td>${metric.model_name}</td><td>${Number(metric.mae).toFixed(2)}</td><td>${Number(metric.rmse).toFixed(2)}</td><td>${Number(metric.r2).toFixed(3)}</td></tr>`).join('')}</tbody></table>` : '<span class="text-muted">No model metrics available. Train a model first.</span>';
}

async function loadFoods() {
  try {
    // Actual Flask response: [{ id, name, category, price, ... }, ...].
    // `foods` remains an array even if a request ever returns malformed JSON.
    foods = arrayFrom(await api('/api/foods'));
    const query = $('#foodSearch').value.toLowerCase();
    const filtered = foods.filter((food) => food.name.toLowerCase().includes(query));
    $('#foodTable').innerHTML = filtered.length ? filtered.map((food) => `<tr><td>${food.name}</td><td>${food.category}</td><td>₹${food.price}</td><td>${food.current_quantity}</td><td>${food.minimum_stock}–${food.maximum_stock}</td><td>${me.role === 'admin' ? `<button class="btn btn-sm btn-outline-danger" onclick="removeFood(${food.id})">Delete</button>` : ''}</td></tr>`).join('') : '<tr><td colspan="6" class="text-center text-muted py-4">No food items available.</td></tr>';
    const options = foods.map((food) => `<option value="${food.id}">${food.name}</option>`).join('');
    $('#predictFood').innerHTML = options;
    $('#saleFood').innerHTML = options;
  } catch (error) { notice(`Could not load food items: ${error.message}`, 'danger'); }
}

async function loadSales() {
  try {
    const sales = arrayFrom(await api('/api/sales'));
    $('#salesTable').innerHTML = sales.length ? sales.map((sale) => `<tr><td>${sale.date}</td><td>${sale.food}</td><td>${sale.quantity_sold}</td><td>₹${sale.revenue}</td><td>${sale.prepared_quantity}</td><td>${sale.weather}</td><td>${me.role === 'admin' ? `<button class="btn btn-sm btn-outline-danger" onclick="removeSale(${sale.id})"><i class="bi bi-trash"></i></button>` : ''}</td></tr>`).join('') : '<tr><td colspan="7" class="text-center text-muted py-4">No sales records available.</td></tr>';
  } catch (error) { notice(`Could not load sales: ${error.message}`, 'danger'); }
}

async function loadInventory() {
  try {
    const inventory = arrayFrom(await api('/api/inventory'));
    $('#inventoryTable').innerHTML = inventory.length ? inventory.map((item) => `<tr><td>${item.food}</td><td>${item.current_stock}</td><td>${item.predicted_demand}</td><td>${item.required}</td><td>${badge(item.status)}</td></tr>`).join('') : '<tr><td colspan="5" class="text-center text-muted py-4">No inventory data available.</td></tr>';
  } catch (error) { notice(`Could not load inventory: ${error.message}`, 'danger'); }
}

async function loadWaste() {
  try {
    // Actual Flask response: { prepared, sold, wasted, waste_rate, by_item }.
    const response = await api('/api/waste');
    const waste = response && typeof response === 'object' && !Array.isArray(response) ? response : {};
    const values = [['Total prepared', waste.prepared], ['Total sold', waste.sold], ['Total wasted', waste.wasted], ['Waste percentage', `${Number(waste.waste_rate || 0).toFixed(1)}%`]];
    $('#wasteKpis').innerHTML = values.map(([label, value]) => `<div class="col-md-3"><div class="panel kpi"><small>${label}</small><strong>${value ?? 0}</strong></div></div>`).join('');
  } catch (error) { $('#wasteKpis').innerHTML = '<div class="col-12"><div class="panel text-muted">No waste data available.</div></div>'; notice(`Could not load waste data: ${error.message}`, 'danger'); }
}

async function loadAnalytics() {
  try {
    // /api/analytics returns { items: [...], daily: [...] }; use its item
    // totals rather than any browser-side demo values.
    const response = await api('/api/analytics');
    const analytics = response && typeof response === 'object' && !Array.isArray(response) ? response : {};
    const items = arrayFrom(analytics.items);
    drawChart('analyticsChart', 'bar', {
      labels: items.map((item) => item.food),
      datasets: [{ label: 'Portions sold', data: items.map((item) => Number(item.sales) || 0), backgroundColor: '#087e70' }],
    });
  } catch (error) {
    noData('analyticsChart', error.message);
    notice(`Could not load analytics: ${error.message}`, 'danger');
  }
}

async function boot() {
  try {
    me = await api('/api/me');
  } catch (_) {
    return; // Login screen remains visible when no session exists.
  }
  $('#loginView').classList.add('d-none');
  $('#appView').classList.remove('d-none');
  $('#userName').textContent = me.name;
  document.querySelectorAll('.admin-only').forEach((element) => element.classList.toggle('d-none', me.role !== 'admin'));
  $('#predictDate').value = new Date().toISOString().slice(0, 10);
  $('#saleDate').value = new Date().toISOString().slice(0, 10);
  await Promise.allSettled([loadDashboard(), loadFoods(), loadSales(), loadInventory(), loadWaste(), loadAnalytics()]);
}

let initialized = false;

function bindEvents() {
  $('#loginForm').addEventListener('submit', async (event) => {
    event.preventDefault();
    try {
      await api('/api/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email: $('#email').value, password: $('#password').value }) });
      await boot();
    } catch (error) { $('#loginError').textContent = error.message; }
  });
  $('#logout').addEventListener('click', async () => { await api('/api/logout', { method: 'POST' }); window.location.reload(); });
  $('#navLinks').addEventListener('click', (event) => { const button = event.target.closest('button'); if (!button) return; document.querySelectorAll('.page').forEach((page) => page.classList.add('d-none')); $(`#${button.dataset.page}`).classList.remove('d-none'); document.querySelectorAll('#navLinks button').forEach((link) => link.classList.remove('active')); button.classList.add('active'); $('#pageTitle').textContent = button.textContent.trim(); });
  $('#foodSearch').addEventListener('input', loadFoods);
  $('#trainBtn').addEventListener('click', async () => { try { $('#trainBtn').disabled = true; $('#trainBtn').textContent = 'Training…'; const result = await api('/api/train', { method: 'POST' }); notice(`Best model: ${result.best.model_name}; MAE ${result.best.mae.toFixed(2)}, RMSE ${result.best.rmse.toFixed(2)}.`); await loadDashboard(); } catch (error) { notice(error.message, 'danger'); } finally { $('#trainBtn').disabled = false; $('#trainBtn').innerHTML = '<i class="bi bi-cpu"></i> Train Model'; } });
  $('#predictForm').addEventListener('submit', async (event) => { event.preventDefault(); try { const result = await api('/api/predict', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ food_item_id: Number($('#predictFood').value), prediction_date: $('#predictDate').value, weather: $('#weather').value, temperature: Number($('#temperature').value), holiday: $('#holiday').checked, exam_day: $('#exam').checked, special_event: $('#event').checked, safety_buffer: Number($('#buffer').value) }) }); $('#predictionResult').innerHTML = `<h4>${result.food} forecast</h4><p class="text-muted">Model: ${result.model}</p><div class="result-grid">${[['Predicted demand', result.predicted_demand], ['Safety buffer', result.safety_buffer], ['Recommended preparation', result.recommended_preparation], ['Current stock', result.current_stock], ['Additional requirement', result.additional_requirement], ['Demand status', badge(result.status)]].map(([label, value]) => `<div><small>${label}</small><strong>${value}</strong></div>`).join('')}</div>`; } catch (error) { notice(error.message, 'danger'); } });
  $('#uploadForm').addEventListener('submit', async (event) => { event.preventDefault(); try { const form = new FormData(); form.append('file', $('#csvFile').files[0]); const result = await api('/api/sales/upload', { method: 'POST', body: form }); notice(`${result.message} Imported ${result.imported}; skipped ${result.skipped}.`); await Promise.all([loadSales(), loadDashboard(), loadWaste()]); } catch (error) { notice(error.message, 'danger'); } });
  $('#foodForm').addEventListener('submit', async (event) => { event.preventDefault(); try { const payload = Object.fromEntries(new FormData(event.target)); await api('/api/foods', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }); bootstrap.Modal.getInstance($('#foodModal')).hide(); event.target.reset(); await loadFoods(); notice('Food item added.'); } catch (error) { notice(error.message, 'danger'); } });
  $('#saleForm').addEventListener('submit', async (event) => { event.preventDefault(); try { const sold = Number($('#saleQuantity').value); await api('/api/sales', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ food_item_id: Number($('#saleFood').value), date: $('#saleDate').value, quantity_sold: sold, prepared_quantity: Number($('#salePrepared').value || sold) }) }); event.target.reset(); $('#saleDate').value = new Date().toISOString().slice(0, 10); notice('Sale saved to SQLite.'); await Promise.all([loadSales(), loadDashboard(), loadWaste()]); } catch (error) { notice(error.message, 'danger'); } });
  $('#menu').addEventListener('click', () => $('.sidebar').classList.toggle('open'));
}

async function removeFood(id) { if (window.confirm('Delete this food item?')) { try { await api(`/api/foods/${id}`, { method: 'DELETE' }); await loadFoods(); } catch (error) { notice(error.message, 'danger'); } } }
async function removeSale(id) { if (window.confirm('Delete this sale?')) { try { await api(`/api/sales/${id}`, { method: 'DELETE' }); await Promise.all([loadSales(), loadDashboard(), loadWaste()]); } catch (error) { notice(error.message, 'danger'); } } }

async function initializeApp() {
  if (initialized) return;
  initialized = true;
  bindEvents();
  await boot();
}

// app.js is normally parsed at the end of <body>, but this also handles a
// cached or dynamically-inserted script that arrives after DOMContentLoaded.
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initializeApp, { once: true });
} else {
  initializeApp();
}
