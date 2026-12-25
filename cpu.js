// The same fixed work on one core, then on as many as the machine says it has. Prints LOOK lines.
const { Worker, isMainThread, parentPort } = require('worker_threads'); const os = require('os'), { performance } = require('perf_hooks')
const A = new Int32Array(1 << 15); for (let i = 0; i < A.length; i++) A[i] = Math.imul(i + 1, 2654435761)
function sum() {                        // numbers only, in the core's own cache: what a core can do by itself
  let h = 0x811c9dc5 | 0; for (let k = 0; k < 1500; k++) for (let i = 0; i < A.length; i++) { h = Math.imul(h ^ A[i], 16777619); h ^= h >>> 13 } return h
}
function app() {                        // objects, JSON, sorting, strings: what a JavaScript build is made of
  let x = 123456789, h = 0; const r = () => (x = (x * 1103515245 + 12345) & 0x7fffffff)
  for (let k = 0; k < 6; k++) {
    const a = []; for (let i = 0; i < 40000; i++) a.push({ id: r(), name: 'n' + (r() % 9973), tags: [r() % 7, r() % 11], ok: (r() & 1) === 1 })
    const b = JSON.parse(JSON.stringify(a)); b.sort((p, q) => p.id - q.id || (p.name < q.name ? -1 : 1))
    const m = new Map(); for (const o of b) m.set(o.name, (m.get(o.name) || 0) + o.tags[0]); for (const [n, v] of m) h = (h * 31 + n.length * v) | 0
    let s = ''; for (let i = 0; i < 20000; i++) s += b[i].name; h = (h + s.replace(/n1/g, 'z').length) | 0
  }
  return h
}
const F = { sum, app }, run = f => { const t = performance.now(); F[f](); return performance.now() - t }
if (!isMainThread) { parentPort.on('message', ([f, n]) => { for (let i = 0; i < n; i++) run(f); parentPort.postMessage(1) }) }
else (async () => {
  const n = os.availableParallelism ? os.availableParallelism() : os.cpus().length, W = Array.from({ length: n }, () => new Worker(__filename))
  const all = (f, k) => Promise.all(W.map(w => new Promise(ok => { w.once('message', ok); w.postMessage([f, k]) })))
  console.log('LOOK js_cores=' + n)
  for (const f of ['sum', 'app']) {
    for (let i = 0; i < 4; i++) run(f)
    const one = []; for (let i = 0; i < 9; i++) one.push(run(f)); one.sort((a, b) => a - b)
    console.log(`LOOK ${f}_one_ms=${one[4].toFixed(1)}`); console.log(`LOOK ${f}_one_spread=${(one[8] / one[0]).toFixed(3)}`)
    await all(f, 4); const t = performance.now(); await all(f, 12); const each = (performance.now() - t) / 12
    console.log(`LOOK ${f}_all_ms=${each.toFixed(1)}`); console.log(`LOOK ${f}_worth_cores=${(n * one[4] / each).toFixed(2)}`)
  }
  const b = Buffer.alloc(256 << 20, 1), c = Buffer.alloc(256 << 20); b.copy(c); const q = performance.now(); for (let i = 0; i < 6; i++) b.copy(c); console.log('LOOK mem_gbs=' + (6 * 0.25 / ((performance.now() - q) / 1000)).toFixed(1))
  for (const w of W) w.terminate()
})()
