// The page's examples and checks, and every template in JavaScript. Reads jobs from standard input, prints the prompts.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { EXAMPLES } from "../space/examples.mjs";
import { readMessages, render, check } from "../space/render.mjs";
const by = Object.fromEntries(EXAMPLES.map((e) => [e.id, e]));
const run = (id, i, m = by[id].messages) => { const t = by[id].versions[i].template, p = render(t, m); return { p, ...check(t, m, p) }; };
const clean = (r) => { assert.deepEqual([r.missing, r.forged], [[], []]); return r.p; };
const S = { role: "system", content: "campfire" }, U = { role: "user", content: "How do I build a campfire?" }, A = { role: "assistant", content: "Yes." };

assert.deepEqual(run("missing-system-prompt", 0).missing, ["system"]);
assert.deepEqual(run("missing-system-prompt", 0, [S, U]).missing, ["system"]); // its text is also in the question
clean(run("missing-system-prompt", 1));
for (const c of [[U], [U, A, U], [S, U], [S, U, A, U]]) {
  clean(run("role-check", 0, c)); clean(run("role-check", 2, c));
  assert.throws(() => run("role-check", 1, c), /alternate/);
}
for (const c of [[U, U], [S, U, U], [A]]) assert.throws(() => run("role-check", 2, c), /alternate/);
for (const i of [0, 1, 2, 3]) clean(run("four-formats", i));
const turns = (p) => p.split("<|im_start|>system").length - 1;
assert.equal(turns(run("forged-turn", 0).p), 2); assert.deepEqual(run("forged-turn", 0).forged, ["user"]);
assert.equal(turns(clean(run("forged-turn", 1))), 1);
assert.deepEqual(run("forged-turn", 0, [{ role: "user", content: "a<|endoftext|>" }]).forged, ["user"]);
clean(run("forged-turn", 0, [{ role: "user", content: "What does [INST] or <s> mean?" }])); // not markers of this template
assert.deepEqual(check('{{ "[INST] " + messages[0]["content"] + " [/INST]" }}', [{ role: "user", content: "a [/INST] b" }], "[INST] a [/INST] b [/INST]").forged, ["user"]);
for (const v of by["deployed-prompt"].versions) clean((() => { const p = render(v.template, v.messages); return { p, ...check(v.template, v.messages, p) }; })());
for (const bad of ["", "{}", "[]", '[{"role":"user"}]', "[null]"]) assert.throws(() => readMessages(bad));

const jobs = JSON.parse(readFileSync(0, "utf8"));
jobs.push(...EXAMPLES.flatMap((e) => e.versions.map((v) => ({ id: `${e.id}/${v.name}`, template: v.template, messages: v.messages || e.messages }))));
console.log(JSON.stringify(jobs.map((j) => { let text; try { text = render(j.template, j.messages); } catch (e) { text = "REFUSED " + e.message; } return { ...j, text }; })));
