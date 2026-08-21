/* Notification Center frontend — plain JavaScript, no frameworks.
 *
 * Talks to the backend through nginx (same origin): /api/... is proxied to
 * the FastAPI container, so there are no CORS headaches in production.
 */

const $ = (sel) => document.querySelector(sel);

const state = {
  types: [],
  channels: [],
  user: null,
  refreshTimer: null,
};

// ------------------------------------------------------------------ helpers

async function api(path, options = {}) {
  const res = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

function toast(message, ok = true) {
  const el = $("#toast");
  el.textContent = message;
  el.className = `toast ${ok ? "ok" : "bad"}`;
  clearTimeout(el._timer);
  el._timer = setTimeout(() => el.classList.add("hidden"), 4200);
}

function fmtDate(value) {
  if (!value) return "—";
  const d = new Date(value);
  return d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text ?? "";
  return div.innerHTML;
}

function setApiStatus(ok, text) {
  $("#apiStatus").className = `dot ${ok ? "ok" : "bad"}`;
  $("#apiStatusText").textContent = text;
}

// -------------------------------------------------------------------- boot

async function boot() {
  try {
    const [types, channels, users] = await Promise.all([
      api("/notification-types"),
      api("/channels"),
      api("/users"),
    ]);
    state.types = types;
    state.channels = channels;
    state.user = users[0];
    setApiStatus(true, "API connected");

    fillTypeSelect();
    prefillRecipient();
    renderPreferences();
    await refreshNotifications();
    startAutoRefresh();
  } catch (err) {
    setApiStatus(false, "API unreachable");
    toast(`Could not reach the API: ${err.message}`, false);
  }
}

// ------------------------------------------------------------ send tab

function fillTypeSelect() {
  const select = $("#typeSelect");
  select.innerHTML = "";
  for (const t of state.types) {
    const option = document.createElement("option");
    option.value = t.key;
    option.textContent = t.label;
    select.appendChild(option);
  }
  select.addEventListener("change", onTypeChange);
  onTypeChange();
}

function currentType() {
  return state.types.find((t) => t.key === $("#typeSelect").value);
}

function onTypeChange() {
  const t = currentType();
  if (!t) return;
  $("#typeDescription").textContent = t.description;
  $("#contextInput").value = JSON.stringify(t.default_context, null, 2);
}

function prefillRecipient() {
  if (!state.user) return;
  $("#emailInput").value = state.user.email || "";
  $("#phoneInput").value = state.user.phone || "";
  $("#tokenInput").value = state.user.device_token || "";
}

document.querySelectorAll('input[name="scheduleMode"]').forEach((radio) => {
  radio.addEventListener("change", () => {
    const mode = document.querySelector('input[name="scheduleMode"]:checked').value;
    $("#delayWrap").classList.toggle("hidden", mode !== "delay");
    $("#atWrap").classList.toggle("hidden", mode !== "at");
  });
});

$("#sendForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const btn = $("#sendBtn");
  btn.disabled = true;
  btn.textContent = "Sending…";

  const mode = document.querySelector('input[name="scheduleMode"]:checked').value;
  const schedule = { mode };
  if (mode === "delay") schedule.delay_seconds = Number($("#delaySeconds").value || 0);
  if (mode === "at") {
    if (!$("#atDateTime").value) {
      toast("Please choose a date and time for scheduled delivery.", false);
      btn.disabled = false;
      btn.textContent = "Send notification";
      return;
    }
    schedule.at = new Date($("#atDateTime").value).toISOString();
  }

  let context;
  try {
    context = JSON.parse($("#contextInput").value || "{}");
  } catch {
    toast("Message context is not valid JSON.", false);
    btn.disabled = false;
    btn.textContent = "Send notification";
    return;
  }

  try {
    const result = await api("/notifications", {
      method: "POST",
      body: JSON.stringify({
        user_id: state.user.id,
        notification_type: $("#typeSelect").value,
        context,
        recipient: {
          email: $("#emailInput").value.trim() || null,
          phone: $("#phoneInput").value.trim() || null,
          device_token: $("#tokenInput").value.trim() || null,
        },
        schedule,
      }),
    });
    toast(`✅ ${result.message}`, true);
    await refreshNotifications();
  } catch (err) {
    toast(`❌ ${err.message}`, false);
  } finally {
    btn.disabled = false;
    btn.textContent = "Send notification";
  }
});

// ---------------------------------------------------- preferences tab

async function renderPreferences() {
  if (!state.user) return;
  const data = await api(`/preferences/${state.user.id}`);
  const wrap = $("#preferencesMatrix");
  wrap.innerHTML = "";

  const head = document.createElement("div");
  head.className = "pref-row head";
  head.innerHTML = `<div>Notification type</div>` +
    state.channels.map((c) => `<div class="pref-cell">${c.icon} ${escapeHtml(c.label)}</div>`).join("") +
    `<div></div>`;
  wrap.appendChild(head);

  for (const key of Object.keys(data.preferences)) {
    const pref = data.preferences[key];
    const row = document.createElement("div");
    row.className = "pref-row";
    row.innerHTML =
      `<div class="type-label">${escapeHtml(pref.type_label)}${
        pref.configured ? "" : "<small>using type defaults</small>"
      }</div>` +
      state.channels
        .map(
          (c) => `
        <div class="pref-cell">
          <input type="checkbox" data-type="${key}" data-channel="${c.key}"
                 ${pref.channels[c.key] ? "checked" : ""} />
        </div>`
        )
        .join("") +
      `<div><button class="save-row-btn" data-type="${key}">Save</button></div>`;
    wrap.appendChild(row);
  }

  wrap.querySelectorAll(".save-row-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const typeKey = btn.dataset.type;
      const checked = [...wrap.querySelectorAll(`input[data-type="${typeKey}"]:checked`)].map(
        (i) => i.dataset.channel
      );
      try {
        await api(`/preferences/${state.user.id}/${typeKey}`, {
          method: "PUT",
          body: JSON.stringify({ channels: checked }),
        });
        toast(`✅ Preferences saved for ${typeKey.replace(/_/g, " ")}`, true);
      } catch (err) {
        toast(`❌ ${err.message}`, false);
      }
    });
  });
}

// -------------------------------------------------- notifications tab

async function refreshNotifications() {
  const body = $("#notificationsBody");
  try {
    const items = await api("/notifications");
    $("#notifCount").textContent = items.length ? items.length : "";
    if (!items.length) {
      body.innerHTML = `<tr><td colspan="6" class="muted center">No notifications yet — send one from the first tab.</td></tr>`;
      return;
    }
    body.innerHTML = items
      .map(
        (n) => `
      <tr>
        <td>${escapeHtml(labelForType(n.notification_type))}</td>
        <td><span class="badge ${n.status}">${n.status}</span></td>
        <td>${n.channels.map((c) => `<span class="chip">${channelIcon(c)} ${c}</span>`).join("")}</td>
        <td>${fmtDate(n.scheduled_at)}</td>
        <td>${fmtDate(n.created_at)}</td>
        <td><button class="link-btn" data-id="${n.id}">Details</button></td>
      </tr>`
      )
      .join("");
    body.querySelectorAll(".link-btn").forEach((btn) =>
      btn.addEventListener("click", () => openDetail(btn.dataset.id))
    );
  } catch (err) {
    body.innerHTML = `<tr><td colspan="6" class="error-text center">${escapeHtml(err.message)}</td></tr>`;
  }
}

function labelForType(key) {
  const t = state.types.find((x) => x.key === key);
  return t ? t.label : key;
}

function channelIcon(key) {
  const c = state.channels.find((x) => x.key === key);
  return c ? c.icon : "•";
}

function startAutoRefresh() {
  clearInterval(state.refreshTimer);
  state.refreshTimer = setInterval(() => {
    if ($("#autoRefresh").checked && $("#tab-notifications").classList.contains("active")) {
      refreshNotifications();
    }
  }, 3000);
}

// ------------------------------------------------------------- detail modal

async function openDetail(id) {
  try {
    const n = await api(`/notifications/${id}`);
    $("#detailTitle").innerHTML = `${escapeHtml(labelForType(n.notification_type))}
      <span class="badge ${n.status}">${n.status}</span>`;

    const deliveries = n.deliveries.length
      ? `<table class="table">
          <thead><tr><th>Channel</th><th>Provider</th><th>Status</th><th>Attempts</th><th>Error</th><th>Updated</th></tr></thead>
          <tbody>
            ${n.deliveries
              .map(
                (d) => `
              <tr>
                <td>${channelIcon(d.channel)} ${d.channel}</td>
                <td>${escapeHtml(d.provider || "—")}</td>
                <td><span class="badge ${d.status}">${d.status}</span></td>
                <td>${d.attempts}</td>
                <td class="error-text">${escapeHtml(d.last_error || "")}</td>
                <td>${fmtDate(d.updated_at)}</td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>`
      : `<p class="muted">Delivery results appear here once the worker processes this notification.</p>`;

    $("#detailBody").innerHTML = `
      <dl class="kv">
        <dt>ID</dt><dd>${escapeHtml(n.id)}</dd>
        <dt>Recipient user</dt><dd>${escapeHtml(n.user_id)}</dd>
        <dt>Channels</dt><dd>${n.channels.map((c) => `<span class="chip">${channelIcon(c)} ${c}</span>`).join("")}</dd>
        <dt>Scheduled for</dt><dd>${fmtDate(n.scheduled_at)}</dd>
        <dt>Created</dt><dd>${fmtDate(n.created_at)}</dd>
        <dt>Sent at</dt><dd>${fmtDate(n.sent_at)}</dd>
      </dl>
      <p><strong>Subject:</strong> ${escapeHtml(n.subject)}</p>
      <pre class="body-preview">${escapeHtml(n.body)}</pre>
      <h3>Delivery details</h3>
      ${deliveries}
    `;
    $("#detailModal").classList.remove("hidden");
  } catch (err) {
    toast(`❌ ${err.message}`, false);
  }
}

$("#closeModal").addEventListener("click", () => $("#detailModal").classList.add("hidden"));
$("#detailModal").addEventListener("click", (e) => {
  if (e.target === $("#detailModal")) $("#detailModal").classList.add("hidden");
});

// -------------------------------------------------------------------- tabs

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
    tab.classList.add("active");
    $(`#tab-${tab.dataset.tab}`).classList.add("active");
    if (tab.dataset.tab === "notifications") refreshNotifications();
    if (tab.dataset.tab === "preferences") renderPreferences();
  });
});

boot();
