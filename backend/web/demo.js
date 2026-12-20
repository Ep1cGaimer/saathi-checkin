// Standalone simulation. No API client, auth, forms, uploads or persistent state.
const el = id => document.getElementById(id);
const audio = el("audio");
const start = el("start");

function dashboard(title, text, warning = false) {
  const heading = document.createElement("strong");
  heading.textContent = title;
  const body = document.createElement("p");
  body.textContent = text;
  el("outcome").classList.toggle("warn", warning);
  el("outcome").replaceChildren(heading, body);
}

function phone(title, caption, actions = [], clip = "") {
  audio.pause();
  audio.removeAttribute("src");
  audio.hidden = !clip;
  el("phone").classList.toggle("ring", title.startsWith("Incoming"));
  el("state").textContent = title;
  el("caption").textContent = caption;
  el("actions").replaceChildren();
  for (const [label, handler] of actions) {
    const button = document.createElement("button");
    button.textContent = label;
    button.onclick = handler;
    if (el("actions").childElementCount) button.className = "ghost";
    el("actions").append(button);
  }
  if (clip) {
    audio.src = "/static/" + clip;
    audio.play().catch(() => {}); // Native controls remain available if autoplay is blocked.
  }
}

function focusPanel(id) {
  if (matchMedia("(max-width:800px)").matches) el(id).scrollIntoView({block:"nearest"});
}

function reset() {
  start.hidden = false;
  start.textContent = "Call Mum now";
  document.querySelector("details").open = false;
  dashboard("Ready to check in", "Start a call, then answer as Kamala or see what happens if she misses it.");
  phone("Waiting for a call", "You can try both sides of this conversation.");
}

function ring(attempt) {
  start.hidden = true;
  dashboard(attempt === 1 ? "Calling Kamala…" : "Trying again", attempt === 1
    ? "Kamala’s phone is ringing." : "Nobody answered the first call. Saathi retries once before alerting Asha.");
  phone("Incoming call · " + attempt + " of 2", "साथी का फ़ोन आ रहा है", [
    ["Answer · उठाइए", answer],
    ["Miss this call", () => attempt === 1 ? ring(2) : finish("missed")]
  ]);
  focusPanel("phone");
}

function answer() {
  dashboard("Kamala answered", "Saathi is speaking in Hindi. Choose a sample response on the phone.");
  phone("Namaste, Kamala ji", "“It’s cold today. How are you feeling? Have you taken your morning medicines?”", [
    ["I feel dizzy", () => finish("review")],
    ["I’m fine, I took them", () => finish("well")]
  ], "greeting.mp3");
  focusPanel("phone");
}

function finish(result) {
  if (result === "review") {
    dashboard("Family alert · Listen and call back", "Asha receives Kamala’s original voice message for review, even when transcription is unavailable.", true);
    phone("Kamala’s voice message", "“I’m feeling a little dizzy today, beta. I haven’t taken my medicine yet.”", [], "kamala.mp3");
  } else if (result === "missed") {
    dashboard("Family alert · Two missed calls", "Saathi flags the missed check-in so Asha can reach out to Mum or ask someone nearby to check on her.", true);
    phone("2 missed calls", "Saathi has stopped ringing.");
  } else {
    dashboard("All well · Medicine taken", "Kamala reports feeling well. Asha sees the check-in in her dashboard without an alert.");
    phone("Thank you, Kamala ji", "“I’m fine. I took my medicine.”");
  }
  start.hidden = false;
  start.textContent = "Try another call";
  focusPanel("family");
}

el("reset").onclick = reset;
start.onclick = () => ring(1);
reset();
