import "./style.css";

const apiBase = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/+$/, "");

async function checkEndpoint(path, targetId) {
  const el = document.getElementById(targetId);
  if (!el) return;

  el.textContent = "Checking...";
  el.className = "status pending";

  try {
    const response = await fetch(`${apiBase}${path}`);
    if (response.ok) {
      const payload = await response.json();
      el.textContent = `Healthy (${payload.status || "ok"})`;
      el.className = "status ok";
    } else {
      el.textContent = `Unavailable (HTTP ${response.status})`;
      el.className = "status warn";
    }
  } catch {
    el.textContent = "Unreachable (start API server)";
    el.className = "status warn";
  }
}

function refreshAll() {
  checkEndpoint("/health", "api-status");
  checkEndpoint("/health/database", "db-status");
}

document.getElementById("refresh-btn")?.addEventListener("click", refreshAll);
refreshAll();
