// After `npx @oxlint/migrate`: what keeps Oxlint from starting with the file it wrote is taken out, and counted.
// - a plugin that is only in the project's own ESLint file cannot be loaded: out with its rules
// - options that Oxlint does not know for a rule: the rule stays, with its own defaults
import { readFileSync, writeFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { createRequire } from 'node:module';
const at = '.oxlintrc.json', c = JSON.parse(readFileSync(at, 'utf8')), require = createRequire(process.cwd() + '/x.js');
const parts = [c, ...(c.overrides ?? [])], save = () => writeFileSync(at, JSON.stringify(c, null, 2));
const name = (p) => (typeof p === 'string' ? p : p.specifier), there = (p) => { try { require.resolve(name(p)); return true } catch { return false } };
const own = (p) => (typeof p === 'object' && p.name) || name(p).replace(/^(@[^/]+)\/eslint-plugin$/, '$1').replace(/^(@[^/]+\/)?eslint-plugin-/, '$1');
const gone = new Set(), plain = new Set();
let left = 0;
for (const x of parts) if (x.jsPlugins) { x.jsPlugins.filter((p) => !there(p)).forEach((p) => gone.add(own(p))); x.jsPlugins = x.jsPlugins.filter(there) }
for (const x of parts) for (const r of Object.keys(x.rules ?? {})) if ([...gone].some((g) => r.startsWith(g + '/'))) { delete x.rules[r]; left++ }
save();
for (let n = 0; n < 60; n++) {
  const o = spawnSync('node', ['node_modules/oxlint/bin/oxlint', 'package.json'], { encoding: 'utf8' }), said = o.stdout + o.stderr;
  let again = false;
  for (const [, p] of said.matchAll(/Plugin '([^']+)' not found/g)) {      // a plugin for files that aren't JavaScript: Oxlint has none
    for (const x of parts) {
      for (const k of ['plugins', 'jsPlugins']) if (x[k]) x[k] = x[k].filter((q) => own(q) !== p && name(q) !== p);
      for (const r of Object.keys(x.rules ?? {})) if (r.startsWith(p + '/')) { delete x.rules[r]; left++; again = true }
    }
    gone.add(p);
  }
  for (const [, b] of said.matchAll(/Invalid configuration for rule `([^`]+)`/g)) for (const x of parts) for (const r of Object.keys(x.rules ?? {}))
    if ((r === b || r.split('/').at(-1) === b.split('/').at(-1)) && Array.isArray(x.rules[r])) { x.rules[r] = x.rules[r][0]; plain.add(b); again = true }
  if (!again) break;
  save();
}
if (gone.size) console.log(`left out: ${left} rules of its own (${[...gone].join(', ')})`);
if (plain.size) console.log(`changed by hand: the options of ${plain.size} rules it refuses (${[...plain].join(', ')})`);
