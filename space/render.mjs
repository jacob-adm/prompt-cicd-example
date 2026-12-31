import { Template } from "./vendor/jinja.mjs";

export const MARKERS = /<\|[^|<>\n]{1,40}\|>|<\/?s>|\[\/?[A-Z_]{2,}\]|<<\/?SYS>>/g;

export function readMessages(text) {
  let m;
  try { m = JSON.parse(text); } catch (e) { throw new Error("The messages are not valid JSON. " + e.message); }
  if (!Array.isArray(m) || !m.length) throw new Error("The messages must be a list with at least one message.");
  m.forEach((x, i) => { if (typeof x?.role !== "string" || typeof x?.content !== "string") throw new Error(`Message ${i + 1} needs a role and a content, both as text.`); });
  return m;
}
export const render = (template, messages) => new Template(template).render({ messages, add_generation_prompt: true });

const count = (text, part) => text.split(part).length - 1;
// Renders once more with a number in place of each message. A number that does not come out was
// dropped, and a marker that comes out more often with the real text was typed in a message.
export function check(template, messages, prompt) {
  const ids = messages.map((_, i) => String(7310000 + i));
  let quiet;
  try { quiet = render(template, messages.map((m, i) => ({ ...m, content: ids[i] }))); } catch { return null; }
  const own = new Set(template.match(MARKERS) || []);
  return {
    missing: messages.filter((_, i) => !quiet.includes(ids[i])).map((m) => m.role),
    forged: messages.filter((m) => (m.content.match(MARKERS) || []).some((x) => (own.has(x) || (x.startsWith("<|") && template.includes("<|"))) && count(prompt, x) > count(quiet, x))).map((m) => m.role),
  };
}
