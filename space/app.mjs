import { EXAMPLES } from "./examples.mjs";
import { MARKERS, readMessages, render, check } from "./render.mjs";

const $ = (id) => document.getElementById(id);
let example, version;

function line(ok, text) {
  const li = document.createElement("li"); li.className = ok ? "ok" : "no"; li.textContent = text; $("checks").append(li);
}
function show() {
  const out = $("prompt"); out.textContent = $("checks").textContent = "";
  try {
    const messages = readMessages($("messages").value), template = $("template").value, prompt = render(template, messages);
    let at = 0;
    for (const m of prompt.matchAll(MARKERS)) {
      const mark = document.createElement("mark"); mark.textContent = m[0];
      out.append(prompt.slice(at, m.index), mark); at = m.index + m[0].length;
    }
    out.append(prompt.slice(at));
    const found = check(template, messages, prompt);
    if (!found) return line(false, "This template depends on the text of the messages, so the page cannot check it");
    const { missing, forged } = found;
    line(!missing.length, missing.length ? `Missing from the prompt: ${missing.join(", ")} message` : "Every message is in the prompt");
    line(!forged.length, forged.length ? `Markers typed in a message reached the prompt: ${forged.join(", ")} message` : "No message added markers of its own");
  } catch (e) { line(false, "No prompt. " + e.message); }
}
function pickVersion(v) {
  version = v; $("template").value = v.template; $("see").textContent = v.see; $("see").hidden = false;
  if (v.messages) $("messages").value = JSON.stringify(v.messages, null, 2);
  [...$("versions").children].forEach((b) => b.setAttribute("aria-pressed", b.textContent === v.name));
  show();
}
function pick(e) {
  example = e; $("title").textContent = e.title; $("about").textContent = e.about;
  if (e.messages) $("messages").value = JSON.stringify(e.messages, null, 2);
  $("versions").replaceChildren(...e.versions.map((v) => { const b = document.createElement("button"); b.type = "button"; b.textContent = v.name; b.onclick = () => pickVersion(v); return b; }));
  for (const a of $("examples").children) a.hash === "#" + e.id ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current");
  pickVersion(e.versions[0]);
}
function fromLink() {
  pick(EXAMPLES.find((e) => "#" + e.id === location.hash) || EXAMPLES[0]);
  // On Hugging Face the page is in a frame. This keeps the address bar on the chosen example.
  if (parent !== window && location.hash) parent.postMessage({ queryString: "", hash: location.hash.slice(1) }, "https://huggingface.co");
}

$("examples").replaceChildren(...EXAMPLES.map((e, i) => {
  const a = document.createElement("a"); a.className = "card"; a.href = "#" + e.id;
  const n = document.createElement("span"); n.className = "n"; n.setAttribute("aria-hidden", "true"); n.textContent = String(i + 1).padStart(2, "0");
  const b = document.createElement("b"); b.textContent = e.title; a.append(n, b); return a;
}));
$("messages").oninput = $("template").oninput = () => { $("see").hidden = true; show(); };
$("reset").onclick = () => { const v = version; pick(example); pickVersion(v); };
addEventListener("hashchange", fromLink);
fromLink();
