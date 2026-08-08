// script.js - handles live dashboard updates, scan button, and charts

let latencyChart = null;

function initDashboard() {
  const scanBtn = document.getElementById("scanBtn");
  if (scanBtn) {
    scanBtn.addEventListener("click", async () => {
      scanBtn.disabled = true;
      scanBtn.textContent = "Scanning...";
      try {
        await fetch("/api/scan-now", { method: "POST" });
        await refreshDashboard();
      } catch (e) {
        console.error("Scan failed", e);
      }
      scanBtn.disabled = false;
      scanBtn.textContent = "🔄 Scan Now";
    });
  }

  setupLatencyChart();
  refreshDashboard();
  setInterval(refreshDashboard, 10000); // auto refresh every 10s
}

async function refreshDashboard() {
  try {
    const statusRes = await fetch("/api/status");
    const status = await statusRes.json();

    const netStatusEl = document.getElementById("networkStatus");
    if (netStatusEl) {
      const isUp = status.network_status === "Connected";
      netStatusEl.textContent = `${status.network_status} ${isUp ? "🟢" : "🔴"}`;
      netStatusEl.className = "stat-value " + (isUp ? "text-success" : "text-danger");
    }

    const latencyEl = document.getElementById("latencyValue");
    if (latencyEl) {
      latencyEl.textContent = (status.latency !== null && status.latency !== undefined) ? `${status.latency} ms` : "--";
    }

    const onlineEl = document.getElementById("onlineCount");
    if (onlineEl) {
      onlineEl.textContent = `${status.online_devices} / ${status.total_devices}`;
    }

    if (latencyChart) {
      updateLatencyChart(status.latency);
    }

    const devicesRes = await fetch("/api/devices");
    const devices = await devicesRes.json();
    updateDeviceTable(devices.slice(0, 6));

  } catch (e) {
    console.error("Dashboard refresh failed", e);
  }
}

function updateDeviceTable(devices) {
  const tbody = document.getElementById("deviceTableBody");
  if (!tbody) return;

  if (!devices.length) {
    tbody.innerHTML = `<tr><td colspan="4" class="text-center text-muted py-3">No devices detected yet. Click "Scan Now".</td></tr>`;
    return;
  }

  tbody.innerHTML = devices.map(d => `
    <tr>
      <td>${d.device_name}${d.known ? "" : ' <span class="badge bg-warning text-dark ms-1">unknown</span>'}</td>
      <td>${d.ip_address}</td>
      <td>${d.mac_address}</td>
      <td>${d.status === "Online" ? '<span class="badge bg-success">Online</span>' : '<span class="badge bg-secondary">Offline</span>'}</td>
    </tr>
  `).join("");
}

function setupLatencyChart() {
  const ctx = document.getElementById("latencyChart");
  if (!ctx) return;

  latencyChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: [],
      datasets: [{
        label: "Latency (ms)",
        data: [],
        borderColor: "#2563eb",
        backgroundColor: "rgba(37,99,235,0.1)",
        tension: 0.3,
        fill: true,
      }]
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: { y: { beginAtZero: true } }
    }
  });
}

function updateLatencyChart(latency) {
  if (!latencyChart) return;
  const now = new Date().toLocaleTimeString();
  latencyChart.data.labels.push(now);
  latencyChart.data.datasets[0].data.push(latency || 0);

  if (latencyChart.data.labels.length > 15) {
    latencyChart.data.labels.shift();
    latencyChart.data.datasets[0].data.shift();
  }
  latencyChart.update();
}

function renderHistoryChart(historyData) {
  const ctx = document.getElementById("historyChart");
  if (!ctx) return;

  new Chart(ctx, {
    type: "line",
    data: {
      labels: historyData.map(h => h.timestamp),
      datasets: [{
        label: "Latency (ms)",
        data: historyData.map(h => h.latency),
        borderColor: "#2563eb",
        backgroundColor: "rgba(37,99,235,0.1)",
        tension: 0.3,
        fill: true,
      }]
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: { y: { beginAtZero: true } }
    }
  });
}
