// The elder's "phone": rings when Saathi calls, speaks the greeting, records the reply.
const { api, upload, toast } = Saathi;
const params = new URLSearchParams(location.search);
let elderId = params.get("elder") || localStorage.getItem("saathi-elder");
let mode = "mock", current = null, lang = "hi-IN", audioCtx = null, ringTimer = null, busy = false;
const $ = id => document.getElementById(id);

function tick() {
  const d = new Date();
  $("clock").textContent = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  $("date").textContent = d.toLocaleDateString("hi-IN", { weekday: "long", day: "numeric", month: "long" });
}
setInterval(tick, 1000); tick();

function show(which) { for (const id of ["idle", "incoming", "incall"]) $(id).hidden = id !== which; }

function beep(freq = 880, ms = 250) {
  if (!audioCtx) return Promise.resolve();
  return new Promise(res => {
    const o = audioCtx.createOscillator(), g = audioCtx.createGain();
    o.frequency.value = freq; o.connect(g); g.connect(audioCtx.destination); g.gain.value = 0.2;
    o.start(); setTimeout(() => { o.stop(); res(); }, ms);
  });
}
function startRinging() { stopRinging(); ringTimer = setInterval(() => { beep(660, 300).then(() => setTimeout(() => beep(880, 300), 100)); }, 1600); }
function stopRinging() { clearInterval(ringTimer); ringTimer = null; }

$("startBtn").onclick = async () => {
  audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  $("startOverlay").hidden = true;
  mode = await Saathi.showMode();
  if (!elderId) {
    const { elders } = await api("GET", "/elders");
    elderId = elders[0]?.id;
    if (!elderId) { $("idleText").textContent = "Ask your family to set up Saathi first."; return; }
  }
  const { elder } = await api("GET", `/elders/${elderId}`);
  lang = elder.language || "hi-IN";
  poll(); setInterval(poll, 2000);
};

async function poll() {
  if (busy) return;
  try {
    const { checkin } = await api("GET", `/elders/${elderId}/ringing`);
    if (checkin && (!current || current.id !== checkin.id || current.attempt !== checkin.attempt)) {
      current = checkin; show("incoming"); startRinging();
    } else if (!checkin && current && !$("incoming").hidden) {
      current = null; stopRinging(); show("idle"); // stopped ringing (timed out)
    }
  } catch (e) { /* keep polling */ }
}

$("answerBtn").onclick = async () => {
  busy = true; stopRinging(); show("incall");
  $("greeting").textContent = current.greeting_text;
  $("callState").textContent = "Saathi बोल रही है · Saathi is speaking";
  await speak(current);
  await beep(1000, 400);
  startReply();
};

function speak(c) {
  return new Promise(resolve => {
    if (c.greeting_url) {             // Amazon Polly audio
      const p = $("player"); p.src = c.greeting_url; p.onended = resolve; p.onerror = resolve;
      p.play().catch(resolve);
    } else if ("speechSynthesis" in window) {   // local demo mode: the browser's own voice
      const u = new SpeechSynthesisUtterance(c.greeting_text); u.lang = lang; u.rate = 0.9;
      u.onend = resolve; u.onerror = resolve; speechSynthesis.speak(u);
    } else resolve();
  });
}

// ---------- reply ----------
let recorder = null, chunks = [], recStart = 0, recTimer = null, recognizer = null, heard = "";

async function startReply() {
  $("callState").textContent = "";
  $("typeInstead").hidden = false;
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const type = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"].find(t => MediaRecorder.isTypeSupported(t)) || "";
    recorder = new MediaRecorder(stream, type ? { mimeType: type } : {});
    chunks = []; recorder.ondataavailable = e => chunks.push(e.data);
    recorder.onstop = () => stream.getTracks().forEach(t => t.stop());
    recorder.start();
    if (mode === "mock") startBrowserRecognition();
    $("recUi").hidden = false; recStart = Date.now();
    recTimer = setInterval(() => {
      const s = Math.floor((Date.now() - recStart) / 1000); $("recSecs").textContent = `${s}s`;
      if (s >= 25) finishRecording();
    }, 500);
  } catch (e) {
    toast("No microphone, type the reply instead"); showTyping();
  }
}

function startBrowserRecognition() {
  // Mock mode has no Amazon Transcribe, so use the browser's speech recognition where it exists.
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) return;
  recognizer = new SR(); recognizer.lang = lang; recognizer.continuous = true; recognizer.interimResults = false;
  heard = ""; recognizer.onresult = e => { for (let i = e.resultIndex; i < e.results.length; i++) heard += e.results[i][0].transcript + " "; };
  try { recognizer.start(); } catch { recognizer = null; }
}

$("doneBtn").onclick = () => finishRecording();

async function finishRecording() {
  if (!recorder || recorder.state === "inactive") return;
  clearInterval(recTimer);
  const stopped = new Promise(r => (recorder.onstop = (ev) => { recorder.stream.getTracks().forEach(t => t.stop()); r(); }));
  recorder.stop(); if (recognizer) recognizer.stop();
  await stopped;
  $("recUi").hidden = true;
  if (mode === "mock") {
    await new Promise(r => setTimeout(r, 600));  // let the last recognition result arrive
    if (heard.trim()) return sendReply({ text: heard.trim() });
    toast("Couldn't hear that in demo mode, please type it"); return showTyping();
  }
  const type = (recorder.mimeType || "audio/webm").split(";")[0];
  const blob = new Blob(chunks, { type });
  try {
    $("callState").textContent = "भेज रहे हैं... · Sending";
    const up = await api("POST", `/checkins/${current.id}/reply-upload`, { content_type: type });
    await upload(up.upload_url, blob, type);
    await sendReply({ audio_key: up.key });
  } catch (e) { toast(e.message); showTyping(); }
}

function showTyping() { $("recUi").hidden = true; $("typeUi").hidden = false; $("typeInstead").hidden = true; }
$("typeInstead").onclick = () => { if (recorder && recorder.state !== "inactive") { clearInterval(recTimer); recorder.stop(); if (recognizer) recognizer.stop(); } showTyping(); };
$("sendTyped").onclick = () => sendReply({ text: $("typed").value });

async function sendReply(payload) {
  try {
    await api("POST", `/checkins/${current.id}/reply`, payload);
    $("typeUi").hidden = true; $("typeInstead").hidden = true;
    $("greeting").textContent = lang === "hi-IN" ? "धन्यवाद! अपना ध्यान रखिए। 🙏" : "Thank you! Take care.";
    $("callState").textContent = "कॉल खत्म · Call ended";
    setTimeout(() => { busy = false; current = null; show("idle"); }, 5000);
  } catch (e) { toast(e.message); busy = false; show("idle"); }
}
