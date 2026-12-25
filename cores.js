// How many real cores are behind the processors a machine says it has: a loop that keeps one core's multiplier busy
// every cycle. Two threads of one core must share it (together about 1), two cores do not (about 2).
const { Worker, isMainThread, parentPort } = require('worker_threads'); const os = require('os'), { performance } = require('perf_hooks')
function busy(n) {
  let a = 1, b = 2, c = 3, d = 4, e = 5, f = 6, g = 7, h = 8
  for (let i = 0; i < n; i++) {
    a = (Math.imul(a, 1664525) + i) | 0; b = (Math.imul(b, 22695477) + i) | 0; c = (Math.imul(c, 1103515245) + i) | 0; d = (Math.imul(d, 214013) + i) | 0
    e = (Math.imul(e, 1140671485) + i) | 0; f = (Math.imul(f, 134775813) + i) | 0; g = (Math.imul(g, 69069) + i) | 0; h = (Math.imul(h, 16843009) + i) | 0
  }
  return a ^ b ^ c ^ d ^ e ^ f ^ g ^ h
}
const N = 40e6, run = () => { const t = performance.now(); globalThis.x = busy(N); return performance.now() - t }
if (!isMainThread) parentPort.on('message', n => { for (let i = 0; i < n; i++) run(); parentPort.postMessage(1) })
else (async () => {
  const n = os.availableParallelism(), W = Array.from({ length: n }, () => new Worker(__filename))
  const go = (k, r) => Promise.all(W.slice(0, k).map(w => new Promise(ok => { w.once('message', ok); w.postMessage(r) })))
  await go(n, 3); const med = async k => { const v = []; for (let i = 0; i < 5; i++) { const t = performance.now(); await go(k, 2); v.push((performance.now() - t) / 2) } return v.sort((a, b) => a - b)[2] }
  const one = await med(1); console.log(`LOOK cores_given=${n}`); console.log(`LOOK cores_told=${os.cpus().length}`); console.log(`LOOK mul_one_ms=${one.toFixed(1)}`)
  for (let k = 2; k <= n; k *= 2) console.log(`LOOK real_cores_at_${k}=${(k * one / await med(k)).toFixed(2)}`)
  for (const w of W) w.terminate()
})()
