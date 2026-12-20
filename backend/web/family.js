const { api, upload, toast, esc, when } = Saathi;
const SLOT_LABEL = { morning: "Morning", afternoon: "Afternoon", night: "Night" };
let elderId = localStorage.getItem("saathi-elder");
let mode = "mock";
let pollTimer = null;

async function init() {
  mode = await Saathi.showMode();
  const langs = (await api("GET", "/languages")).languages;
  document.getElementById("fLang").innerHTML = langs.map(l => `<option value="${l.code}">${esc(l.label)}</option>`).join("");
  const { elders } = await api("GET", "/elders");
  const pick = document.getElementById("elderPick");
  pick.innerHTML = elders.map(e => `<option value="${e.id}">${esc(e.name)}</option>`).join("") + `<option value="__new">+ Add someone</option>`;
  if (!elders.find(e => e.id === elderId)) elderId = elders[0]?.id;
  pick.onchange = () => { if (pick.value === "__new") showSetup(); else select(pick.value); };
  if (elderId) { pick.value = elderId; select(elderId); } else showSetup();
}

function showSetup() {
  clearInterval(pollTimer);
  document.getElementById("setup").hidden = false;
  document.getElementById("dash").hidden = true;
}

async function select(id) {
  editing = false;
  document.getElementById("rxState").textContent = "";
  elderId = id; localStorage.setItem("saathi-elder", id);
  document.getElementById("setup").hidden = true;
  document.getElementById("dash").hidden = false;
  document.getElementById("phoneLink").href = `/phone?elder=${id}`;
  await refresh();
  clearInterval(pollTimer); pollTimer = setInterval(refresh, 2500);
}

document.getElementById("createBtn").onclick = async () => {
  try {
    const e = await api("POST", "/elders", {
      name: fName.value, call_name: fCall.value, language: fLang.value, family_name: fFamily.value,
    });
    localStorage.setItem("saathi-elder", e.id); location.reload();
  } catch (err) { toast(err.message); }
};

async function refresh() {
  const data = await api("GET", `/elders/${elderId}`);
  renderSchedule(data.schedule);
  renderLive(data.checkins[0]);
  renderAlerts(data.alerts);
  renderHistory(data.checkins);
}

// ---------- prescription ----------
let editing = false;
function renderSchedule(s) {
  if (editing) return;
  const el = document.getElementById("schedule");
  if (!s || !s.medicines) { el.innerHTML = `<p class="muted">No prescription yet.</p>`; return; }
  const src = s.source === "bedrock" ? (s.reader === "bedrock" ? "read by Amazon Bedrock" : "read by Amazon Textract + Bedrock") : "read by the backup rules";
  document.getElementById("rxState").textContent = s.confirmed ? "Schedule confirmed." : `Check this before saving (${src}).`;
  el.innerHTML = `<table><thead><tr><th>Medicine</th><th>When</th><th>Food</th></tr></thead><tbody>` +
    s.medicines.map((m, i) => `<tr data-i="${i}">
      <td><input type="text" class="mName" value="${esc(m.name)}"><input type="text" class="mStrength" value="${esc(m.strength)}" placeholder="strength" style="margin-top:4px">
        ${m.weekly_on ? `<div class="muted" style="font-size:12px">Weekly, ${esc(m.weekly_on)}</div>` : ""}
        ${m.needs_review ? `<span class="badge concern">check this</span>` : ""}</td>
      <td class="slots">${["morning", "afternoon", "night"].map(t => `<label><input type="checkbox" value="${t}" ${m.times.includes(t) ? "checked" : ""}>${SLOT_LABEL[t]}</label>`).join("<br>")}</td>
      <td><select class="mFood"><option value=""></option>${["after food", "before food"].map(f => `<option ${m.food === f ? "selected" : ""}>${f}</option>`).join("")}</select></td>
    </tr>`).join("") + `</tbody></table>
    <div class="row" style="margin-top:12px"><button id="saveRx">${s.confirmed ? "Save changes" : "Confirm schedule"}</button></div>`;
  el.querySelectorAll("input,select").forEach(i => i.addEventListener("focus", () => (editing = true)));
  el.onchange = () => { document.getElementById("rxState").textContent = "Unsaved changes. Check the schedule before saving."; };
  document.getElementById("saveRx").onclick = () => saveSchedule(s);
}

async function saveSchedule(s) {
  const rows = [...document.querySelectorAll("#schedule tbody tr")];
  const medicines = rows.map((r, i) => ({
    ...s.medicines[i],
    name: r.querySelector(".mName").value, strength: r.querySelector(".mStrength").value,
    times: [...r.querySelectorAll(".slots input:checked")].map(c => c.value), food: r.querySelector(".mFood").value,
  }));
  await api("PUT", `/elders/${elderId}/schedule`, { medicines });
  editing = false; toast("Schedule saved"); refresh();
}

async function sendPrescription(blob, type) {
  const st = document.getElementById("rxState");
  try {
    st.textContent = "Uploading photo...";
    const up = await api("POST", `/elders/${elderId}/prescription-upload`, { content_type: type });
    await upload(up.upload_url, blob, type);
    st.textContent = "Reading the prescription and preparing the schedule...";
    editing = false;
    await api("POST", `/elders/${elderId}/prescription`, { key: up.key });
    await refresh();
  } catch (err) { st.textContent = ""; toast(err.message); }
}
document.getElementById("rxFile").onchange = e => { const f = e.target.files[0]; if (f) sendPrescription(f, f.type); };
document.getElementById("sampleBtn").onclick = async () => {
  const blob = await (await fetch("/static/sample-prescription.png")).blob();
  sendPrescription(blob, "image/png");
};

// ---------- live call ----------
document.getElementById("callBtn").onclick = async () => {
  try { await api("POST", `/elders/${elderId}/checkins`, { slot: slot.value || undefined }); toast("Calling now"); refresh(); }
  catch (err) { toast(err.message); }
};

function renderLive(c) {
  const tl = document.getElementById("timeline"), res = document.getElementById("lastResult");
  if (!c) { delete res.dataset.key; tl.innerHTML = `<li>No calls yet.</li>`; res.innerHTML = ""; return; }
  const order = ["starting", "dialing", "ringing", "no_answer", "listening", "assessed", "ok", "family_alerted", "error"];
  const at = order.indexOf(c.status);
  const items = [
    ["Saathi is calling" + (c.attempt > 1 ? ` (try ${c.attempt})` : ""), at >= 1, c.status === "dialing" || c.status === "starting"],
    ["Phone is ringing", at >= 2 && c.status !== "dialing", c.status === "ringing"],
    ["Answered and listening", at >= 4, c.status === "listening"],
    [c.assessment?.source === "audio_review" ? "Voice message saved" : "Understood the reply", at >= 5 && c.assessment, c.status === "assessed"],
  ];
  let html = items.map(([t, done, now]) => `<li class="${now ? "now" : done ? "done" : ""}">${t}</li>`).join("");
  if (c.status === "ok") html += `<li class="done">All well, nothing to do</li>`;
  if (c.status === "family_alerted") html += `<li class="bad done">Family alerted</li>`;
  if (c.status === "no_answer") html += `<li class="now">No answer, calling again</li>`;
  if (c.status === "error") html += `<li class="bad done">Something failed: ${esc(c.error)}</li>`;
  tl.innerHTML = html;
  // Preserve the playhead across dashboard refreshes.
  const key = JSON.stringify([c.id, c.status, c.assessment, !!c.reply_url]);
  if (res.dataset.key !== key) {
    res.dataset.key = key;
    res.innerHTML = c.transcript !== undefined && c.assessment ? resultHtml(c) : "";
  }
}

function resultHtml(c) {
  const a = c.assessment || {};
  if (a.source === "audio_review") return `<div class="review">
    <strong>Voice message to review</strong>
    <p>${esc(a.summary)}</p>
    ${c.reply_url ? `<audio controls src="${esc(c.reply_url)}"></audio>` : ""}
    </div>`;
  const med = { yes: "Medicine taken", no: "Medicine missed", unclear: "medicine unclear", "n/a": "" }[a.took_medicine] || "";
  return `<div style="margin-top:10px"><span class="badge ${a.level}">${esc(a.level)}</span> ${med ? `<span class="badge">${med}</span>` : ""}
    <p class="quote">"${esc(c.transcript || "(silence)")}"</p><p class="muted">${esc(a.summary || a.reason || "")}</p>
    ${c.reply_url ? `<audio controls src="${c.reply_url}"></audio>` : ""}</div>`;
}

function renderAlerts(alerts) {
  const el = document.getElementById("alerts");
  el.innerHTML = alerts.length ? alerts.map(a => `<div class="alert ${a.reason === "concern" ? "concern" : ""}"><strong>${esc(a.headline)}</strong>
    <span class="muted"> · ${when(a.created_at)}${a.delivered ? " · published to SNS" : ""}</span>\n${esc(a.message)}</div>`).join("")
    : `<p class="muted">No alerts.</p>`;
}

function renderHistory(list) {
  const el = document.getElementById("history");
  el.innerHTML = list.length ? list.map(c => `<div class="history-item"><div class="row"><strong>${when(c.created_at)}</strong>
    <span class="badge ${c.assessment?.level || (c.status === "family_alerted" ? "no_answer" : "")}">${esc(c.assessment?.level || c.status)}</span>
    ${c.slot ? `<span class="muted">${SLOT_LABEL[c.slot]} call</span>` : ""}</div>
    ${c.greeting_text ? `<div class="muted" style="margin-top:4px">Saathi said: ${esc(c.greeting_text)}</div>` : ""}
    ${c.reply_url ? `<a href="${esc(c.reply_url)}" target="_blank" rel="noopener">Play voice message</a>` : ""}
    ${c.transcript ? `<div class="quote">They said: "${esc(c.transcript || "(silence)")}"</div>` : ""}</div>`).join("")
    : `<p class="muted">No calls yet.</p>`;
}

init().catch(err => toast(err.message));
