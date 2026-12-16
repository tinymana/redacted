// The television director. Reads a segment and returns a list of shots. No randomness: the same segment always cuts the same way for every viewer.
const hash = s => { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return (h >>> 0) / 4294967296 }
export const CAMERAS = ['wide', 'two', 'walter', 'vivian', 'walterReact', 'vivianReact', 'screenA', 'screenB', 'document', 'archive', 'wall', 'pushW', 'pushV', 'table', 'tape', 'split', 'ots']
const MIN = 2.6, MAX = 11
const FACE = { walter: 'W', walterReact: 'W', pushW: 'W', ots: 'W', vivian: 'V', vivianReact: 'V', pushV: 'V' }
export function direct(seg) {
  const L = seg.lines, shots = []; if (!L.length) return [{ s: 0, e: seg.dur, cam: 'wide' }]
  const last = () => shots.at(-1), rnd = (i, k) => hash(seg.id + i + k)
  const cut = (s, cam, o = {}) => { const p = last(); if (p && p.cam === cam && !o.ref) return; if (p && s - p.s < .9) { shots.pop(); const q = last(); if (q && q.cam === cam && !o.ref) return } shots.push({ s: Math.max(0, +s.toFixed(2)), cam, ...o }) }
  const solo = w => w === 'W' ? 'walter' : 'vivian', react = w => w === 'W' ? 'walterReact' : 'vivianReact', push = w => w === 'W' ? 'pushW' : 'pushV', other = w => w === 'W' ? 'V' : 'W'
  cut(0, hash(seg.id) < .4 ? 'archive' : 'wide'); if (last().cam === 'archive') cut(seg.pre - .5, 'wide')
  let wide = seg.pre, hot = 0, cutSplit = -99
  L.forEach((l, i) => {
    const d = l.e - l.s, held = l.s - last().s, p = L[i - 1], n = L[i + 1], at = l.s - .14, r = rnd(i, 'a')
    hot = (d < 2 && p && p.who !== l.who) ? hot + 1 : 0
    if (l.full) { const ref = l[l.full]; if (d < 2.6) { cut(at, 'document', { ref }); } else { if (held > MIN) cut(at, solo(l.who)); cut(l.s + Math.min(1.1, d * .25), 'document', { ref }); if (d > 11) cut(l.s + 9.6, solo(l.who)) } return }
    if (last().cam === 'document') return cut(at, l.cam === 'push' ? push(l.who) : r < .3 ? 'two' : solo(l.who))
    if (l.cam === 'push') return cut(at, push(l.who))
    if (l.act?.startsWith('point_') || (i && (l.a || l.b) && !seg.lines[i].claim && r < .6)) { const k = l.b && !l.a ? 'screenB' : l.a ? 'screenA' : l.act === 'point_b' ? 'screenB' : 'screenA'; if (held > 1.6) { cut(at, r < .35 ? 'two' : solo(l.who)); if (d > 3.4) cut(l.s + d * .42, k) } return }
    const off = FACE[last().cam] && FACE[last().cam] !== l.who                          // the camera is on the one who isn't talking
    if (off && l.act !== 'startle' && held > 1) return cut(at, d < 1.5 && hot >= 2 && !(l.gap > .45) && n && n.who !== l.who ? 'two' : solo(l.who))
    if (hot >= 3 && held > 5) { const sp = r < .3 && at - cutSplit > 45; if (sp) cutSplit = at; return cut(at, sp ? 'split' : 'two') }                 // quick back-and-forth: stay out and let it play
    if (i === 1 && held < 6) return
    if (l.act === 'startle') return cut(l.s - .5, react(l.who))
    if (l.act === 'write' && d < 2.2 && r < .25) return cut(at, 'table')
    if (d < 1.5 && held < MAX && !(l.gap > .55)) return                                  // too short to be worth a cut
    if (held < MIN) return
    if (at - wide > 34) { wide = at; return cut(at, r < .5 ? 'wide' : 'wall') }
    cut(at, r < .16 ? 'two' : r < .3 && d > 3 && l.who === 'W' ? 'ots' : solo(l.who), { who: l.who })
    if (d > 8.5) { cut(l.s + d * .55, r < .5 ? react(other(l.who)) : 'two'); if (d > 11.5) cut(l.s + d * .55 + 2.8, push(l.who)) }
  })
  const end = L.at(-1).e; if (end + .5 - last().s > MIN) cut(end + .45, rnd(0, 'z') < .5 ? 'tape' : 'two')
  // nothing may sit too long, and nothing may flash by
  const out = []; shots.forEach((s, i) => { const e = shots[i + 1]?.s ?? seg.dur; if (e - s.s > MAX + 3 && s.cam !== 'document' && s.s >= seg.pre - 1) { const l = L.find(l => l.s > s.s + 5 && l.s < e - 3); const mid = l ? l.s - .14 : s.s + (e - s.s) / 2; out.push({ ...s, e: mid }, { s: mid, e, cam: s.cam === 'two' ? 'wall' : 'two' }) } else out.push({ ...s, e }) })
  return out
}
export const shotAt = (shots, t) => { let a = 0, b = shots.length - 1; while (a < b) { const m = (a + b + 1) >> 1; shots[m].s <= t ? a = m : b = m - 1 } return shots[a] }
