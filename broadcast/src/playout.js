// What is on air right now. Everyone works it out from the same clock and the same rundown, so every viewer sees the same moment.
export const mod = (a, n) => ((a % n) + n) % n
export function position(rundown, nowMs) {
  const total = rundown.items.reduce((a, i) => a + i.dur, 0), since = (nowMs - Date.parse(rundown.epoch)) / 1000, loop = Math.floor(since / total)
  let t = mod(since, total), i = 0
  while (i < rundown.items.length - 1 && t >= rundown.items[i].dur) t -= rundown.items[i++].dur
  return { index: i, item: rundown.items[i], t, loop, total, repeat: loop > 0, startsAt: nowMs - t * 1000 }
}
export function upcoming(rundown, nowMs, n = 5) {
  const p = position(rundown, nowMs), out = []; let at = p.startsAt + p.item.dur * 1000, i = p.index
  while (out.length < n) { i = (i + 1) % rundown.items.length; const it = rundown.items[i]; if (it.kind !== 'ident') out.push({ ...it, at }); at += it.dur * 1000; if (out.length === 0 && i === p.index) break }
  return out
}
// The web server's clock, so a phone with the wrong time still joins at the right place.
export async function syncClock(url = location.href) {
  try { const a = Date.now(), r = await fetch(url, { method: 'HEAD', cache: 'no-store' }), b = Date.now(), d = Date.parse(r.headers.get('date')); if (!d) return 0
    const off = d + 500 - (a + b) / 2; return Math.abs(off) > 1500 ? off : 0 } catch { return 0 }
}
