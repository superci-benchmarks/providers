// How many real cores are behind the processors a machine gives: a loop that keeps one core's multiplier busy every
// cycle, one process a processor, all in the same second. Two threads of one core share it (together about 1), two cores do not (about 2).
const { spawn, execSync } = require('child_process'); const os = require('os')
function busy(n) {
  let a = 1, b = 2, c = 3, d = 4, e = 5, f = 6, g = 7, h = 8
  for (let i = 0; i < n; i++) {
    a = (Math.imul(a, 1664525) + i) | 0; b = (Math.imul(b, 22695477) + i) | 0; c = (Math.imul(c, 1103515245) + i) | 0; d = (Math.imul(d, 214013) + i) | 0
    e = (Math.imul(e, 1140671485) + i) | 0; f = (Math.imul(f, 134775813) + i) | 0; g = (Math.imul(g, 69069) + i) | 0; h = (Math.imul(h, 16843009) + i) | 0
  }
  return a ^ b ^ c ^ d ^ e ^ f ^ g ^ h
}
if (process.argv[2] === 'work') {                          // counts blocks done between two moments
  const [from, to] = process.argv.slice(3).map(Number); let x = 0, n = 0; while (Date.now() < from) x ^= busy(1e5); while (Date.now() < to) { x ^= busy(1e6); n++ }
  console.log(n + (x === 42 ? ' ' : ''))
} else (async () => {
  const given = os.availableParallelism(); let cpus = []
  try { for (const r of execSync("grep Cpus_allowed_list /proc/self/status").toString().split(':')[1].trim().split(',')) { const [a, b] = r.split('-').map(Number); for (let i = a; i <= (b ?? a); i++) cpus.push(i) } } catch {}
  const pin = cpus.length === given && (() => { try { execSync('taskset -V'); return true } catch { return false } })()
  const round = list => { const from = Date.now() + 700, to = from + 1500; return Promise.all(list.map(c => new Promise(ok => { const a = [process.execPath, __filename, 'work', from, to].map(String), p = pin ? spawn('taskset', ['-c', String(c), ...a]) : spawn(a[0], a.slice(1)); let o = ''; p.stdout.on('data', d => o += d); p.on('close', () => ok(parseInt(o))) }))) }
  const sum = a => a.reduce((x, y) => x + y, 0), med = a => a.sort((x, y) => x - y)[a.length >> 1]
  const all = pin ? cpus : Array.from({ length: given }, (_, i) => i), one = [], full = []
  for (let i = 0; i < 3; i++) { one.push(sum(await round(all.slice(0, 1)))); full.push(sum(await round(all))) }
  console.log(`LOOK cores_given=${given}`); console.log(`LOOK cores_told=${os.cpus().length}`); console.log(`LOOK pinned=${pin}`); console.log(`LOOK mul_one=${(med(one) / 1.5).toFixed(0)}`)
  console.log(`LOOK real_cores=${(med(full) / med(one)).toFixed(2)}`); console.log(`LOOK real_cores_each=${full.map(f => (f / med(one)).toFixed(2)).join(' ')}`)
})()
