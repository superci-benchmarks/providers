// How many CI jobs can this computer run at once, each about as fast as on GitHub's private 2-CPU Linux machine?
// Run it with Node 18 or newer, on a computer that has nothing else to do:   node how-many.js
// It keeps every processor busy for about half a minute, downloads nothing and sends nothing.
const { Worker, isMainThread, parentPort } = require('worker_threads'), os = require('os'), { performance } = require('perf_hooks')
const GITHUB = 3.66      // pieces a second on GitHub's private 2-CPU machine (AMD EPYC 7763), one look, December 25, 2026
const KEEP = 4, JOB = 4  // GB of memory kept for the computer itself, and for each job
function piece() {       // objects, JSON, sorting, strings: what a JavaScript build is made of
  let x = 123456789, h = 0; const r = () => (x = (x * 1103515245 + 12345) & 0x7fffffff)
  for (let k = 0; k < 6; k++) {
    const a = []; for (let i = 0; i < 40000; i++) a.push({ id: r(), name: 'n' + (r() % 9973), tags: [r() % 7, r() % 11], ok: (r() & 1) === 1 })
    const b = JSON.parse(JSON.stringify(a)); b.sort((p, q) => p.id - q.id || (p.name < q.name ? -1 : 1))
    const m = new Map(); for (const o of b) m.set(o.name, (m.get(o.name) || 0) + o.tags[0]); for (const [n, v] of m) h = (h * 31 + n.length * v) | 0
    let s = ''; for (let i = 0; i < 20000; i++) s += b[i].name; h = (h + s.replace(/n1/g, 'z').length) | 0
  }
  return h
}
if (!isMainThread) parentPort.on('message', n => { for (let i = 0; i < n; i++) piece(); parentPort.postMessage(1) })
else (async () => {
  const cpus = os.availableParallelism ? os.availableParallelism() : os.cpus().length, gb = Math.round(os.totalmem() / 2 ** 30)
  const busy = os.loadavg()[0] / cpus   // read before the work starts; always 0 on Windows
  const counts = [...new Set([1, Math.ceil(cpus / 4), Math.ceil(cpus / 2), Math.ceil(cpus * 3 / 4), cpus])]
  let best = 0, one = 0
  for (const n of counts) {
    const W = Array.from({ length: n }, () => new Worker(__filename)), all = k => Promise.all(W.map(w => new Promise(ok => { w.once('message', ok); w.postMessage(k) })))
    await all(3); const v = []
    for (let i = 0; i < 6; i++) { const t = performance.now(); await all(2); v.push(n * 2000 / (performance.now() - t)) }
    v.sort((a, b) => a - b); const mid = (v[2] + v[3]) / 2; if (n === 1) one = mid; best = Math.max(best, mid)
    await Promise.all(W.map(w => w.terminate()))
  }
  const p = best / GITHUB, m = (gb - KEEP) / JOB, jobs = Math.max(0, Math.min(Math.round(p), Math.floor(m)))
  console.log(`${os.cpus()[0].model.trim()}, ${cpus} CPUs, ${gb} GB`)
  console.log(`processor: enough for ${p.toFixed(1)} jobs (${best.toFixed(1)} pieces a second; GitHub's machine ${GITHUB}; one alone ${one.toFixed(1)})`)
  console.log(`memory:    enough for ${m.toFixed(1)} jobs (${KEEP} GB kept, ${JOB} GB a job)`)
  if (busy > 0.3) console.log(`           (it was busy before this started: ${Math.round(busy * 100)}% of its processors. Try again when it is quiet)`)
  console.log(`=> ${jobs} job${jobs === 1 ? '' : 's'} at once, held back by its ${Math.round(p) > Math.floor(m) ? 'memory' : 'processor'}`)
})()
