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
  const o = spawnSync('node', ['node_modules/oxlint/bin/oxlint', 'package.json'], { encoding: 'utf8' }), bad = [...(o.stdout + o.stderr).matchAll(/Invalid configuration for rule `([^`]+)`/g)].map((m) => m[1]);
  const before = plain.size;
  for (const b of bad) for (const x of parts) for (const r of Object.keys(x.rules ?? {})) if (r === b || r.split('/').slice(-1)[0] === b.split('/').slice(-1)[0]) if (Array.isArray(x.rules[r])) { x.rules[r] = x.rules[r][0]; plain.add(b) }
  if (plain.size === before) break;
  save();
}
if (gone.size) console.log(`left out: ${left} rules of its own (${[...gone].join(', ')})`);
if (plain.size) console.log(`changed by hand: the options of ${plain.size} rules it refuses (${[...plain].join(', ')})`);
