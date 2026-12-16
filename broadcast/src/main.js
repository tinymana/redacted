// REDACTED broadcast. Options after ? in the address:
//   obs            no buttons, sound on (for the streaming PC)     segment=ID  preview one segment, approved or not
//   at=SECONDS     start point for a preview                       nocap       captions off
import { buildStage, phone } from './stage.js'; import { loadPuppet } from './puppet.js'; import { makeActor } from './acting.js'
import { direct, shotAt } from './director.js'; import { position, syncClock } from './playout.js'; import { drawPaper, drawIdle, parseRef } from './paper.js'; import { EVIDENCE, overlay, grainTile, resetGraphics } from './graphics.js'
const $ = id => document.getElementById(id), Q = new URLSearchParams(location.search), json = (u, o) => fetch('../data/' + u, o).then(r => { if (!r.ok) throw Error(u + ' ' + r.status); return r.json() })
const audio = $('audio'), OBS = Q.has('obs'), ONE = Q.get('segment'), film = !!window.__film
let S, hosts, docs = {}, claims, stats, rundown, off = 0, seg = null, plan, actors, on = OBS, caps = !Q.has('nocap'), cache = {}, want = '', screenKey = {}, lost = 0
document.body.classList.toggle('obs', OBS || film)
const now = () => Date.now() + off
let t0 = null                                                                  // previews run on their own clock
function where() { if (!ONE) return position(rundown, now()); const d = cache[ONE]?.dur || 60; t0 ??= now() - (+Q.get('at') || 0) * 1000; return { item: { id: ONE }, t: ((now() - t0) / 1000) % d, repeat: false } }
async function getSeg(id) { return cache[id] ??= await json(`segments/${id}.json`, { cache: "no-cache" }) }
function use(s) { seg = s; plan = direct(s); actors = { W: makeActor(s, 'W'), V: makeActor(s, 'V') }; screenKey = {}; resetGraphics(); if (!film) { audio.src = `../media/${s.id}.mp3?v=${s.voice || 0}${s.dur}`; audio.load() } }
const paperCv = { A: document.createElement('canvas'), B: document.createElement('canvas') }
function screens(t) { for (const [K, k] of [['A', 'a'], ['B', 'b']]) { let ref = null; for (const l of seg.lines) { if (l.s - .1 > t) break; if (l[k]) ref = l[k]; if (l.badge) ref = '!' + l.badge } if (screenKey[K] === ref) continue; screenKey[K] = ref; const r = parseRef(ref), d = r && docs[r.doc]; if (!d) { drawIdle(paperCv[K], ref?.[0] === '!' ? EVIDENCE[ref.slice(1)] : null, 1, K === 'B' && !seg.lines.some(l => l.a === 'BOARD-WORDS:1') ? stats : null); S.setScreen(K, paperCv[K]); continue } drawPaper(paperCv[K], d, r.page, { mark: r.mark, sealed: r.sealed, stats }); S.setScreen(K, paperCv[K]) } }
export function draw(t, o = {}) {
  const shot = shotAt(plan, t), hideRoom = shot.cam === 'document' || seg.kind === 'ident' || (seg.id === 'open' && t < 11.4)
  screens(t); if (!hideRoom) { S.dress(t); for (const w of 'WV') hosts[w].pose(actors[w](t, hosts[w])); const c = $('c'); S.render(shot, t, c.width, c.height) }
  overlay(seg, t, { claims, docs, stats, shot, captions: caps, repeat: o.repeat, now: film ? Date.parse('2026-12-16T08:00:00Z') + t * 1000 : now() })
}
let seekAt = -9e9, tries = 0, lead = .05
let dpr = Math.min(devicePixelRatio || 1, phone ? 1.6 : 1.5), slow = 0, lastT = 0
function size() { const w = Math.round($('tv').clientWidth * dpr), h = Math.round($('tv').clientHeight * dpr); if (w > 4) S.R.setSize(Math.min(w, 1920), Math.min(h, 1080), false) }
function tick(ms) {
  requestAnimationFrame(tick); if (!S || document.hidden && !OBS || ms - lastT < 30) return; const p = where()   // 30 frames a second, like television, and easier on a phone
  if (seg?.id !== p.item.id) { if (want !== p.item.id) { want = p.item.id; getSeg(want).then(s => { use(s); lost = 0 }).catch(() => { want = ''; lost++ }) } if (!seg) return }
  const same = seg.id === p.item.id, t = same ? p.t : seg.dur - .01; draw(t, p)
  if (on && same && audio.readyState > 1 && t < seg.dur - .4) {
    if (audio.paused) audio.play().catch(() => { on = OBS; button() })
    const drift = t - audio.currentTime                                         // one patient correction at a time, allowing for how long the last one took
    if (audio.seeking) seekAt = ms; else { if (Math.abs(drift) < .32) tries = 0; if (Math.abs(drift) > .32 && ms - seekAt > 1200 * (1 + tries)) { lead = tries ? Math.min(1.5, Math.max(0, lead + drift * .8)) : lead; audio.currentTime = Math.min(seg.dur - .1, t + lead); seekAt = ms; tries = Math.min(tries + 1, 8) } }
  }
  // if this device can't keep up, draw fewer pixels rather than fewer frames
  const d = ms - lastT; lastT = ms; if (d < 400) { slow += ((d > 52 ? 1 : 0) - slow) * .03; if (slow > .6 && dpr > .7) { dpr = Math.max(.7, dpr * .82); slow = .2; size() } }
}
function button() { const b = $('sound'); b.classList.toggle('on', on); b.textContent = on ? 'Mute' : 'Tap for sound' }
$('sound').onclick = () => { on = !on; if (on) { try { if (navigator.audioSession) navigator.audioSession.type = 'playback' } catch {} const p = where(); if (seg?.id === p.item.id) { try { audio.currentTime = p.t } catch {} } audio.muted = false; audio.play().catch(() => {}) } else audio.pause(); button() }
$('cc').onclick = e => { caps = !caps; e.target.setAttribute('aria-pressed', caps) }
$('fs').onclick = () => { const d = document, e = d.documentElement; if (d.fullscreenElement || d.webkitFullscreenElement) return (d.exitFullscreen || d.webkitExitFullscreen).call(d); const f = e.requestFullscreen || e.webkitRequestFullscreen; if (f) f.call(e); else if (window.top !== window) window.open(location.href, '_blank') }
if (!(document.documentElement.requestFullscreen || document.documentElement.webkitRequestFullscreen) && window.top === window) $('fs').hidden = true
let idle; const wake = () => { $('ui').classList.remove('idle'); clearTimeout(idle); idle = setTimeout(() => on && $('ui').classList.add('idle'), 3200) }; for (const e of ['pointermove', 'pointerdown', 'keydown']) addEventListener(e, wake); wake()
async function news() { try { const [f, c, s, r] = await Promise.all([json('files.json', { cache: 'no-cache' }), json('claims.json', { cache: 'no-cache' }), json('stats.json', { cache: 'no-cache' }), json('rundown.json', { cache: 'no-cache' })]); docs = Object.fromEntries(f.map(d => [d.id, d])); claims = c; if (stats && stats.updated !== s.updated) screenKey = {}; stats = s
  if (rundown && JSON.stringify(r.items) !== JSON.stringify(rundown.items)) cache = {}; rundown = r } catch (e) { if (!rundown) throw e } }  // a bad connection keeps the last good rundown on air
async function boot() {
  await news(); const [st, W, V, o] = await Promise.all([buildStage($('c'), './'), loadPuppet('./', 'W'), loadPuppet('./', 'V'), film ? 0 : syncClock(), document.fonts.load('700 30px "Courier Prime"'), document.fonts.load('400 30px "Courier Prime"'), document.fonts.load('900 30px "Public Sans"'), document.fonts.load('700 30px "Public Sans"')])
  S = st; hosts = { W, V }; off = o; S.scene.add(W.root, V.root); grainTile(); if (ONE) await getSeg(ONE)
  if (film) { window.__redacted = { use: async id => use(await getSeg(id)), draw, S, hosts, size: (w, h) => S.R.setSize(w, h, false), plan: () => plan, seg: () => seg }; $('load').hidden = true; return }
  addEventListener('resize', size); size(); $('load').hidden = true; setInterval(news, 60000); button()
  if (OBS) { audio.autoplay = true; try { const L = await navigator.wakeLock?.request('screen'); L } catch {} }
  requestAnimationFrame(tick)
  parent !== window && parent.postMessage({ redacted: 'ready' }, '*')
}
boot().catch(e => { $('load').textContent = 'The broadcast could not load. Reload to try again.'; console.error(e); if (OBS) setTimeout(() => location.reload(), 15000) })
