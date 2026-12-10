const REFRESH_INTERVAL_MS = 3000;
const AUTO_SIM_INTERVAL_MS = 5000;

async function sendSensor(type, value) {
  await fetch("/api/sensor", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ type, value }),
  });
  refresh();
}

async function sendActuator(action) {
  await fetch("/api/actuator", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action }),
  });
  refresh();
}

function formatTime(ts) {
  return new Date(ts * 1000).toLocaleTimeString("hu-HU");
}

function renderStatus(status) {
  const container = document.getElementById("statusCards");
  container.innerHTML = "";
  const labels = { door: "Ajtó", temperature: "Hőmérséklet", camera_online: "Kamera", door_lock: "Zár" };
  for (const [key, event] of Object.entries(status)) {
    const card = document.createElement("div");
    card.className = "card";
    card.innerHTML = `<h3>${labels[key] || key}</h3><p>${event.value}</p>`;
    container.appendChild(card);
  }
}

function renderHistory(history) {
  const body = document.getElementById("historyBody");
  body.innerHTML = "";
  for (const event of history) {
    const row = document.createElement("tr");
    row.innerHTML = `<td>${event.type}</td><td>${event.value}</td><td>${event.kind}</td><td>${formatTime(event.timestamp)}</td>`;
    body.appendChild(row);
  }
}

async function refresh() {
  try {
    const [statusRes, historyRes] = await Promise.all([
      fetch("/api/status"),
      fetch("/api/history"),
    ]);
    renderStatus(await statusRes.json());
    renderHistory(await historyRes.json());
    document.getElementById("connStatus").textContent = "✅ Kapcsolódva a backendhez";
  } catch (e) {
    document.getElementById("connStatus").textContent = "❌ Nincs kapcsolat a backenddel";
  }
}

let autoSimTimer = null;
const randomSensorTypes = ["door", "temperature", "camera_online"];
function randomValueFor(type) {
  if (type === "door") return Math.random() > 0.5 ? "open" : "closed";
  if (type === "temperature") return (18 + Math.random() * 10).toFixed(1) + " °C";
  return Math.random() > 0.5 ? "online" : "offline";
}

document.getElementById("autoSimToggle").addEventListener("change", (e) => {
  if (e.target.checked) {
    autoSimTimer = setInterval(() => {
      const type = randomSensorTypes[Math.floor(Math.random() * randomSensorTypes.length)];
      sendSensor(type, randomValueFor(type));
    }, AUTO_SIM_INTERVAL_MS);
  } else {
    clearInterval(autoSimTimer);
  }
});

refresh();
setInterval(refresh, REFRESH_INTERVAL_MS);
