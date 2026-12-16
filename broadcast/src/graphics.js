// Titles, lower thirds, evidence badges, captions. All drawn from the clock so everyone sees them land together.
import { drawPaper, parseRef, PW, PH } from './paper.js'
const $ = id => document.getElementById(id), clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), ss = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x) }, out3 = x => 1 - (1 - clamp(x)) ** 3
export const EVIDENCE = { GREEN: ['VERIFIED FACT', '#58b96a'], BLUE: ['DOCUMENTED REFERENCE', '#6aa5ea'], YELLOW: ['UNVERIFIED ALLEGATION', '#eccb3e'], ORANGE: ['DISPUTED CLAIM', '#f08a35'], GRAY: ['UNKNOWN OR UNRESOLVED', '#a9aaad'], OPINION: ['OPINION', '#ffffff'], THEORY: ['THEORY, NOT EVIDENCE', '#c9a2f2'] }
const NAMES = { W: ['Walter Graves', 'The Investigator'], V: ['Vivian Cross', 'The Skeptic'] }
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))
let last = {}
const set = (k, el, html) => { if (last[k] !== html) { last[k] = html; el.innerHTML = html } }
export function resetGraphics() { last = {} }
export function grainTile() { const c = document.createElement('canvas'); c.width = c.height = 256; const g = c.getContext('2d'), d = g.createImageData(256, 256); for (let i = 0; i < d.data.length; i += 4) { d.data[i] = d.data[i + 1] = d.data[i + 2] = Math.random() * 255; d.data[i + 3] = 255 } g.putImageData(d, 0, 0); $('grain').style.backgroundImage = `url(${c.toDataURL()})` }
export function split(text) { // long lines become two or three caption pages
  if (text.length < 96) return [text]; const n = Math.ceil(text.length / 92), want = text.length / n, parts = []; let rest = text
  while (parts.length < n - 1 && rest.length > want * 1.15) { let best = -1, sc = 1e9; for (let i = 20; i < rest.length - 14; i++) if (rest[i] === ' ') { const s = Math.abs(i - want) - (/[.?!]/.test(rest[i - 1]) ? 34 : /[,;:]/.test(rest[i - 1]) ? 18 : 0); if (s < sc) { sc = s; best = i } } parts.push(rest.slice(0, best)); rest = rest.slice(best + 1) } return [...parts, rest] }
export function overlay(seg, t, ctx) {
  const { claims, docs, stats, shot, captions, repeat, now } = ctx, L = seg.lines, l = L.find(l => t >= l.s - .05 && t < l.e + .28)
  // captions
  let cap = ''; if (l && captions) { const p = split(l.text), tot = l.text.length; let a = l.s, part = p.at(-1); for (const x of p) { a += (l.e - l.s) * x.length / tot; if (t < a) { part = x; break } } cap = `<b class="${l.who}">${NAMES[l.who][0].split(' ')[0].toUpperCase()}</b>${esc(part.replace(/^\.\.\./, ''))}` } set('cap', $('cap'), cap ? `<span>${cap}</span>` : ''); $('cap').className = shot.cam === 'document' ? 'box' : ''
  // names: the first time each host speaks
  let n = 0, nm = null; for (const w of 'WV') { const f = L.find(x => x.who === w && x.e - x.s > 1.6); if (f && t > f.s + .35 && t < f.s + 4.6) { nm = w; n = ss(f.s + .35, f.s + .75, t) * (1 - ss(f.s + 4.1, f.s + 4.6, t)) } }
  const onDoc = shot.cam === 'document'; if (nm) set('l3', $('l3'), `<b>${NAMES[nm][0]}</b><span>${NAMES[nm][1]}</span>`); $('l3').style.opacity = onDoc ? 0 : n; $('l3').style.clipPath = `inset(0 ${100 - 100 * out3(n)}% 0 0)`
  // evidence color, with the page behind it
  const c = L.findLast?.(x => (x.claim || x.badge || x.opinion || x.theory) && t > x.s + .35 && t < Math.max(x.e, x.s + 3.6) + 1.4); let k = 0
  if (c) { const q = c.claim ? claims[c.claim] : null, cls = c.theory ? 'THEORY' : c.opinion ? 'OPINION' : q?.class || c.badge, src = q?.source?.[0], d = src && docs[src.doc], end = Math.max(c.e, c.s + 3.6) + 1.4; k = ss(c.s + .35, c.s + .6, t) * (1 - ss(end - .4, end, t))
    set('ev', $('ev'), `<i></i><div><b>${EVIDENCE[cls][0]}</b>${q ? `<span>${esc(q.text)}</span><em>${esc(src.outside ? src.outside : q.links?.length ? q.links.map(l => l.name).join(', ') : d ? (d.card ? d.source : `${d.id}, page ${src.page}`) + (d.demo ? ' (fictional)' : '') : src.doc)}</em>` : c.theory ? `<span>${NAMES[c.who][0]} is guessing. Nothing here proves it.</span>` : c.opinion ? `<span>${NAMES[c.who][0]}\u2019s view, not a finding.</span>` : ''}</div>`); $('ev').style.setProperty('--c', EVIDENCE[cls][1]) } $('ev').style.opacity = k
  $('ev').style.transform = `translateY(${(1 - out3(k)) * 1.2}cqw)`
  // standing labels
  set('tag', $('tag'), t < seg.pre - .3 && seg.kind !== 'demo' ? '' : seg.status === 'review' ? 'PREVIEW: NOT APPROVED FOR AIR' : seg.kind === 'demo' ? 'PRACTICE FILE: FICTIONAL RECORDS' : seg.kind === 'report' ? 'COMEDY PUPPETS, REAL SOURCES' : 'AI-GENERATED PRESENTERS')
  set('air', $('air'), seg.status === 'review' ? 'PREVIEW' : repeat ? 'REPEAT' : 'ON AIR'); $('air').className = repeat || seg.status === 'review' ? 'rep' : ''
  const st = seg.show.toLowerCase().replace(/(^|\s)\w/g, c => c.toUpperCase()); set('seg', $('seg'), `${esc(st)}<em>${esc(seg.title)}</em>`)
  if (stats) set('pages', $('pages'), `PAGES READ <b>${stats.pages.released.toLocaleString('en-US')}</b> &nbsp; PIZZA <b>${(stats.food?.find(f => f.word === 'pizza')?.n || 0).toLocaleString('en-US')}</b>`)
  set('clock', $('clock'), new Date(now).toLocaleTimeString('en-US', { timeZone: 'America/New_York', hour: 'numeric', minute: '2-digit' }) + ' ET')
  documentCam(seg, t, ctx); fullscreen(seg, t)
}
let shown = ''
function documentCam(seg, t, { docs, stats, shot }) {
  const el = $('doc'), r = shot.cam === 'document' && parseRef(shot.ref), d = r && docs[r.doc]; if (!d) { el.hidden = true; shown = ''; return } el.hidden = false
  const key = shot.ref, look = key + stats?.updated, cv = $('docc'); if (shown !== look) { shown = look; cv._hit = drawPaper(cv, d, r.page, { mark: r.mark, stats, k: 1.5 }); $('docid').innerHTML = `<b>${esc(d.title)}</b>${esc(d.card ? d.source : d.id + ', page ' + r.page)}${d.demo ? '<br>Fictional practice record' : ''}` }
  // a slow, steady move toward the highlighted words
  const W = el.clientWidth, H = el.clientHeight, u = ss(0, 1, (t - shot.s) / Math.max(1, shot.e - shot.s)), h = cv._hit, z0 = H * 1.22 / PH, z = z0 * (1 + .2 * u), fx = h ? h[0] + h[2] / 2 : PW / 2, fy = h ? h[1] + h[3] / 2 : PH * .4, X = PW / 2 + (fx - PW / 2) * .35 * u, Y0 = Math.min(Math.max(fy, PH * .36), PH * .66), Y = Y0 + (fy - Y0) * .3 * u
  cv.style.width = PW + 'px'; cv.style.height = PH + 'px'; cv.style.left = cv.style.top = '0'; cv.style.transform = `translate(${W * .56 - X * z}px,${H * .43 - Y * z}px) rotate(${-.7 + .3 * u}deg) scale(${z})`
}
const bar = (x, w, y = 50, h = 16, c = '#b3121d') => `<div style="position:absolute;left:${x}%;width:${w}%;top:${y}%;height:${h}%;background:${c}"></div>`
function fullscreen(seg, t) {
  const el = $('full'); let h = ''
  if (seg.id === 'open' && t < 12.6) h = title(t); else if (seg.kind === 'ident') h = ident(t, seg.dur)
  else if (t < (seg.pre || 4.5)) h = card(seg, t)
  const e = seg.dur - t; if (e < .7 && seg.kind !== 'ident') h = `<div style="background:#0b0b0c;opacity:${1 - e / .7}"></div>`
  set('full', el, h)
}
const word = (size, letters = 8, slash = 1) => `<span style="position:relative;display:inline-block;font:900 ${size}cqw/1 'Public Sans',sans-serif;letter-spacing:.1em;margin-right:-.1em">${[...'REDACTED'].map((c, i) => `<span style="opacity:${i < letters ? 1 : 0}">${c}</span>`).join('')}<span style="position:absolute;left:-3%;top:42%;height:15%;width:${106 * slash}%;background:#b3121d"></span></span>`
function title(t) {
  const fade = 1 - ss(11.7, 12.5, t), typed = clamp(Math.floor((t - 2.4) / .24) + 1, 0, 8), slam = t > 6.2 ? 1 - Math.exp(-(t - 6.2) * 16) : 0, shake = t > 6.2 ? Math.sin(t * 90) * Math.exp(-(t - 6.2) * 9) * .35 : 0
  const lines = []; for (let i = 0; i < 15; i++) { const w = 30 + (i * 37 % 45), x = 10 + (i % 3) * 2, on = ss(.2 + i * .12, .5 + i * .12, t) * (1 - ss(5.4, 6.2, t)), red = (i * 7) % 5 < 2; lines.push(`<div style="position:absolute;left:${x}%;top:${7 + i * 6}%;height:${red ? 3.4 : .55}%;width:${w * on}%;background:${red ? '#000' : '#ece5d81f'}"></div>`) }
  const tag = (s, a) => `<span style="opacity:${ss(a, a + .35, t)}">${s}</span>`
  return `<div style="background:#101113;opacity:${fade}">${lines.join('')}<div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;transform:translate(${shake}cqw,${shake * .6}cqw) scale(${1 + .012 * t})">${word(11.5, typed, slam)}<div style="margin-top:3.4cqw;font:400 2.5cqw 'Courier Prime',monospace;color:#ece5d8;display:flex;flex-direction:column;align-items:center;gap:.7cqw">${tag('The documents are real.', 7.6)}${tag('The reporters are puppets.', 8.9)}</div></div></div>`
}
function card(seg, t) {
  const e = (seg.pre || 4.5), o = 1 - ss(e - .75, e - .25, t), u = out3((t - .15) / .5), r = out3((t - 1.0) / .55), W = [...seg.show]
  return `<div style="opacity:${o};background:linear-gradient(90deg,#0b0b0cf5 0 46%,#0b0b0c99 70%,#0b0b0c22)"><div style="position:absolute;left:11.6%;top:50%;transform:translateY(-58%);max-width:74%"><div style="position:relative;display:inline-block;font:900 ${seg.show.length > 20 ? 5 : 6.2}cqw/1.02 'Public Sans',sans-serif;color:#ece5d8">${esc(seg.show)}<span style="position:absolute;left:-1.5%;top:-4%;bottom:-4%;width:103%;background:#b3121d;transform-origin:${r > 0 ? '100%' : '0'} 50%;transform:scaleX(${r > 0 ? 1 - r : u})"></span><span style="position:absolute;inset:0;background:#0b0b0c;opacity:${u < .98 && r <= 0 ? 1 - u : 0}"></span></div><div style="margin-top:1.5cqw;font:400 2.7cqw 'Courier Prime',monospace;color:#ece5d8;opacity:${ss(1.35, 1.8, t)}">${esc(seg.title)}</div></div></div>`
}
function ident(t, d) {
  const o = ss(0, .7, t) * (1 - ss(d - .9, d - .1, t)), s = t > 5.2 ? 1 - Math.exp(-(t - 5.2) * 14) : 0
  return `<div style="background:#0b0b0c"></div><div style="display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2.6cqw;background:#0b0b0c;opacity:${o};color:#ece5d8">${word(8.6, 8, s)}<div style="font:400 2.3cqw/1.5 'Courier Prime',monospace;text-align:center">You are watching the Puppet Network.<br>watchredacted.com</div><div style="font:500 1.45cqw 'Public Sans',sans-serif;color:#ece5d8b0">Presenters and narration are made with AI. Every claim carries its source.</div></div>`
}
