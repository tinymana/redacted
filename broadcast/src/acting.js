// The performance. Every pose is worked out from the script and the clock, so it can be replayed, rewound or filmed and is the same for everyone.
import * as THREE from 'three'
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), ss = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x) }, lerp = (a, b, t) => a + (b - a) * t
const hash = n => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x) }
const w = (t, f, p = 0) => Math.sin(t * f + p), noise = (t, s) => .5 * w(t, .71, s) + .3 * w(t, 1.33, s * 2.1) + .2 * w(t, 2.17, s * 3.7)
const V = (x, y, z) => new THREE.Vector3(x, y, z), E = (x, y, z) => new THREE.Quaternion().setFromEuler(new THREE.Euler(x, y, z, 'YXZ'))
export const mouthAt = (str, t) => { if (!str) return 0; const x = t * 50, i = Math.floor(x), c = j => parseInt(str[Math.min(str.length - 1, Math.max(0, j))], 36) / 35 || 0; return lerp(c(i), c(i + 1), x - i) }
// where each thing is, as head turn and nod, from each chair. yaw: plus is toward screen right
const LOOK = { W: { cam: [.16, .0], partner: [.86, .02], a: [-1.0, -.06], b: [.82, -.07], desk: [.06, .42] }, V: { cam: [-.16, .0], partner: [-.86, .02], a: [-.82, -.07], b: [1.0, -.06], desk: [-.06, .42] } }
const MOOD = { excited: { brow: .75, lean: .05, amp: 1.5 }, alarm: { brow: 1.15, lean: -.035, amp: 1.5, wide: 1 }, grave: { brow: -.4, tilt: -.5, lean: .06, amp: .55, squint: .35 }, deflate: { brow: .1, tilt: .8, lean: .02, amp: .5, nod: .13, squint: .3 }, sheepish: { brow: .4, tilt: .7, nod: .06, amp: .7 }, proud: { brow: .4, nod: -.06, lean: -.03, amp: 1 }, dry: { brow: -.1, squint: .5, amp: .45 }, firm: { brow: -.35, tilt: -.4, amp: .8, lean: .03 }, soft: { brow: .2, tilt: .55, amp: .5, nod: .04 } }
const DUR = { lean: 3, back: 3.4, pencil: 2.6, forehead: 2.6, glasses: 2, startle: 1.4, turn: 2.2, brow: 1.8, write: 3, reach: 1.9, gesture: 9, point_a: 2.8, point_b: 2.8 }
export function makeActor(seg, who) {
  const L = seg.lines, look = LOOK[who], me = L.filter(l => l.who === who), sg = who === 'W' ? 1 : -1, seed = who === 'W' ? 3.1 : 8.7, other = who === 'W' ? 'V' : 'W'
  // attention: where to look, and when it changes
  const G = [[0, 'desk']]; let last = 0
  for (const l of L) {
    if (l.who === who) { G.push([l.s - .28, l.look || 'cam']); const d = l.e - l.s; if (d > 5 && (l.look || 'cam') === 'cam') { G.push([l.s + d * .55, 'partner']); G.push([l.s + d * .55 + 1.1, 'cam']) } if (l.look === 'a' || l.look === 'b') { if (d > 3) G.push([l.e - d * .3, 'cam']) } }
    else { const tgt = l.a && l.full !== 'b' && l.look === 'a' ? 'a' : l.b && l.look === 'b' ? 'b' : 'partner'; if (l.s - last > .5) G.push([l.s + .18 + hash(l.s + seed) * .3, tgt]); if (l.e - l.s > 6) { G.push([l.s + 3.4, hash(l.s * 3 + seed) < .5 ? 'desk' : 'cam']); G.push([l.s + 5, 'partner']) } }
    last = l.e
  }
  if (L.length) G.push([L.at(-1).e + .9, 'desk']); G.sort((a, b) => a[0] - b[0])
  const acts = me.filter(l => l.act).map(l => ({ s: l.s - (l.act === 'startle' ? .55 : .25), d: Math.min(DUR[l.act] || 2.5, Math.max(1.5, l.e - l.s + 1)), k: l.act })); acts.forEach((a, i) => { if (a.k === 'gesture') a.d = me.find(l => l.act === 'gesture' && Math.abs(l.s - .25 - a.s) < .01).e - a.s + .25; const n = acts[i + 1]; if (n) a.d = Math.min(a.d, Math.max(.7, n.s - a.s)) })
  // business while listening, so nobody freezes
  let p = seg.pre || 0; for (const l of [...me, { s: seg.dur, e: seg.dur }]) { const gap = l.s - p; if (gap > 4.5) acts.push({ s: p + gap * .35, d: Math.min(3, gap * .45), k: who === 'W' ? ['pencil', 'back', 'pencil'][Math.floor(hash(p) * 3)] : ['write', 'glasses', 'write'][Math.floor(hash(p) * 3)] }); p = l.e }
  const gaze = t => { let i = 0; while (i < G.length - 1 && G[i + 1][0] <= t) i++; const a = look[G[Math.max(0, i - 1)][1]], b = look[G[i][1]], dt = t - G[i][0], k = ss(0, .42, dt), e = ss(0, .13, dt); return { y: lerp(a[0], b[0], k), n: lerp(a[1], b[1], k), ey: lerp(a[0], b[0], e), en: lerp(a[1], b[1], e), moving: dt < .3 && i ? 1 : 0, at: G[i][1], since: dt } }
  const env = (a, t, i = .38, o = .45) => ss(a.s, a.s + i, t) * (1 - ss(a.s + a.d - o, a.s + a.d, t))
  const blinks = []; { let x = .6 + hash(seed); while (x < seg.dur) { blinks.push(x); x += 1.9 + hash(x * 3.3 + seed) * 3.3 } for (const [s] of G) if (hash(s * 7 + seed) < .5) blinks.push(s + .05) }
  return (t, face) => {
    const now = me.find(l => t > l.s - .2 && t < l.e + .35), M = MOOD[now?.mood] || {}, on = now ? ss(now.s - .2, now.s + .2, t) * (1 - ss(now.e, now.e + .35, t)) : 0
    const m = mouthAt(seg.mouth[who], t), pm = mouthAt(seg.mouth[who], t - .1), g = gaze(t), amp = lerp(.35, M.amp || .85, on), heard = L.find(l => l.who !== who && t > l.s && t < l.e + .3)
    const P = { jaw: Math.min(1, m * (who === 'W' ? 1 : .86)), yaw: g.y * .62 + .035 * noise(t, seed) * amp + m * .03 * w(t, 3.1, seed), nod: g.n * .82 + .022 * noise(t * 1.2, seed + 4) - (m - pm) * .06 * amp + m * .035 * amp + (M.nod || 0) * on, roll: .03 * noise(t * .8, seed + 9) + sg * (heard ? .045 : 0) * ss(0, 1, 1), bob: m * .012, lean: (M.lean || 0) * on + .006 * w(t, 1.55, seed), sway: .007 * noise(t * .6, seed + 2), twist: g.y * .07, lid: 0, squint: (M.squint || 0) * on + (who === 'V' ? .04 : 0), browL: (M.brow || 0) * on + m * .12 * amp, browR: (M.brow || 0) * on + m * .12 * amp, browTilt: (M.tilt || 0) * on, hands: { L: { w: 0 }, R: { w: 0 } } }
    // eyes arrive first, then the head
    P.gx = clamp((g.ey - P.yaw) * 1.0 + .05 * Math.sign(w(t, 1.9, seed)) * hash(Math.floor(t * 1.1) + seed), -1, 1); P.gy = clamp(-(g.en - P.nod) * 1.5 - (g.at === 'desk' ? .45 : 0), -1, 1)
    for (const b of blinks) { const x = Math.abs(t - b - .08); if (x < .13) P.lid = Math.max(P.lid, clamp(1.35 - x / .085)) } if (M.wide) P.lid *= 1 - on
    // breathing, and a nod when the other one lands a point
    P.lean += .004 * w(t, 1.2, seed); if (heard && heard.e - heard.s > 2.5) P.nod += .05 * ss(0, 1, 1) * Math.max(0, w(t - heard.e, 5.2)) * (t > heard.e - .9 ? 1 : 0)
    for (const a of acts) { const k = env(a, t); if (k <= 0) continue; const near = who === 'W' ? 'R' : 'L', far = near === 'R' ? 'L' : 'R', x = s => s === 'L' ? -1 : 1
      const set = (s, tx, ty, tz, q, out = .3, kk = k) => { P.hands[s] = { t: V(tx, ty, tz), q, w: kk, out } }
      if (a.k === 'lean') { P.lean += .085 * k; P.browL += .3 * k; P.browR += .3 * k }
      if (a.k === 'back') { P.lean -= .07 * k; P.nod += .05 * k }
      if (a.k === 'brow') { const s = who === 'V' ? 'browR' : 'browL'; P[s] += 1.15 * k; P.squint += .25 * k; P.roll += .05 * k }
      if (a.k === 'turn') { const r = ss(a.s, a.s + 1.1, t) * k; P.squint = Math.max(P.squint, .75 * r); P.nod += .07 * r; P.roll -= sg * .06 * r }
      if (a.k === 'startle') { const r = ss(a.s, a.s + .12, t) * (1 - ss(a.s + .7, a.s + 1.4, t)); P.lean -= .09 * r; P.browL += 1.2 * r; P.browR += 1.2 * r; P.bob += .035 * r; P.lid *= 1 - r }
      if (a.k === 'gesture') for (const s of ['L', 'R']) { const b = s === near ? 1 : .8, e = w(t, 4.6, s === 'L' ? 1.3 : 0), f = .35 + m * .65; set(s, x(s) * (.60 + .07 * w(t, 2.3, x(s))), 3.12 + .1 * e * f + .1 * b, 1.02 + .06 * w(t, 3.4, x(s)), E(-1.0, x(s) * .55, x(s) * (.35 + .18 * e * f)), .55, k * b) }
      if (a.k === 'point_a' || a.k === 'point_b') { const dir = a.k === 'point_a' ? -1 : 1, s = dir < 0 ? 'L' : 'R', across = (who === 'W') === (dir > 0), j = .015 * w(t, 6.2); across ? set(s, dir * .72, 3.3 + j, 1.0, E(-.9, dir * .9, dir * .9), .5) : set(s, dir * 1.12, 3.62 + j, .62, E(-.5, 0, dir * 1.62), .7); P.twist += dir * .05 * k }
      if (a.k === 'reach') set(who === 'V' ? 'L' : 'R', who === 'V' ? -.82 : .82, 2.98, 1.28, E(-.55, who === 'V' ? -.9 : .9, 0), .5)
      if (a.k === 'forehead') { const r = w(t, 5.5) * .07; set('R', .30 + r, 4.02, 1.12, E(-2.6, 0, .25), .75); P.nod += .24 * k; P.lid = Math.max(P.lid, .95 * k); P.browTilt += .7 * k }
      if (a.k === 'glasses') { const u = ss(a.s + .5, a.s + .95, t) * .035; set('R', .66, 3.98 + u, .78, E(-2.75, 0, .42), .75); P.nod -= u * 1.2 }
      if (a.k === 'write') { const s = who === 'W' ? 'L' : 'R', r = face.arm[s].w0, q = t * 9; P.hands[s] = { t: V(r.x + .035 * Math.sin(q) + .05 * w(t, 1.4), r.y + .012 + .012 * Math.sin(q * 1.7), r.z + .03 * Math.cos(q * .9)), q: E(.1, .12 * Math.sin(q), 0), w: k, out: 0 } }
      if (a.k === 'pencil') { const s = 'L', r = face.arm[s].w0, q = Math.max(0, w(t, 13)) * (w(t, 1.9) > -.2 ? 1 : 0); P.hands[s] = { t: V(r.x, r.y + .035 + .03 * q, r.z), q: E(-.28 * q, 0, 0), w: k, out: 0 } } }
    if (now && !P.hands.R.w && !P.hands.L.w && amp > .7) { const s = who === 'W' ? 'R' : 'L', r = face.arm[s].w0, k = on * clamp(.2 + noise(t * .9, seed + 6)) * .8; P.hands[s] = { t: V(r.x, r.y + .16 + .05 * m, r.z + .02), q: E(-.35 - .2 * m, 0, 0), w: k, out: .2 } }
    return P
  }
}
