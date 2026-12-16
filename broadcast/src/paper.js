// Draws a record on paper: used for the two screens in the bunker, the full-screen document camera and the website.
export const PW = 900, PH = 1200
const M = 74, LH = 37
export const parseRef = s => { if (!s) return null; const m = /^([\w-]+):(\d+)(?:#(\w+))?(\?)?$/.exec(s); return m && { doc: m[1], page: +m[2], mark: m[3] || null, sealed: !!m[4] } }
let grain
function texture(c, w, h, seed) {
  if (!grain) { grain = document.createElement('canvas'); grain.width = grain.height = 256; const g = grain.getContext('2d'), d = g.createImageData(256, 256); let r = 9301
    for (let i = 0; i < d.data.length; i += 4) { r = (r * 49297 + 233280) % 2147483647; const v = r % 256; d.data[i] = d.data[i + 1] = d.data[i + 2] = v; d.data[i + 3] = 15 } g.putImageData(d, 0, 0) }
  c.save(); c.globalCompositeOperation = 'multiply'; c.fillStyle = c.createPattern(grain, 'repeat'); c.translate(seed * 31 % 200, seed * 17 % 200); c.fillRect(-200, -200, w + 400, h + 400); c.restore()
}
export function drawPaper(cv, doc, page, { mark = null, sealed = false, stats = null, k = 1 } = {}) {
  cv.width = PW * k; cv.height = PH * k; const c = cv.getContext('2d'); c.setTransform(k, 0, 0, k, 0, 0)
  const card = !!doc?.card, seed = [...(doc?.id || 'x')].reduce((a, b) => a + b.charCodeAt(0), page)
  if (sealed) return folder(c)
  if (doc.id === 'BOARD-WORDS') { tally(cv, stats || { pages: { released: 0 }, food: [] }, k); return null }
  if (doc.board) return board(c, doc, mark, stats)
  c.fillStyle = card ? '#e6e1d6' : '#e9e0c9'; c.fillRect(0, 0, PW, PH)
  const g = c.createRadialGradient(PW * .45, PH * .4, 200, PW / 2, PH / 2, 820); g.addColorStop(0, '#fff6'); g.addColorStop(1, '#7a5a2a2e'); c.fillStyle = g; c.fillRect(0, 0, PW, PH); texture(c, PW, PH, seed)
  const P = doc.pages[page - 1], ink = '#1d1b19', marks = {}; let y = 96
  const font = (px, b) => c.font = `${b ? 700 : 400} ${px}px "Courier Prime", "Courier New", monospace`
  c.textBaseline = 'alphabetic'; c.fillStyle = ink
  if (card) { c.fillStyle = '#141416'; c.fillRect(0, 0, PW, 150); c.fillStyle = '#b3121d'; c.fillRect(0, 150, PW, 7); c.fillStyle = '#ece5d8'; c.font = '900 34px "Public Sans", sans-serif'; c.fillText(P.head[0], M, 66); c.font = '500 27px "Public Sans", sans-serif'; c.fillText(P.head[1], M, 110); y = 236 }
  else { c.textAlign = 'center'; c.font = '900 33px "Public Sans", sans-serif'; c.fillText(P.head[0], PW / 2, y); c.font = '700 22px "Public Sans", sans-serif'; c.fillText(P.head[1], PW / 2, y + 34); c.fillRect(M, y + 56, PW - 2 * M, 3); c.textAlign = 'left'; y += 122 }
  const put = [], W = PW - 2 * M, spans = []
  for (const r of P.rows) {
    const top = y; let h = LH * 1.24
    if (r.g) { y += LH * r.g; continue }
    if (r.rule) { put.push(() => {}); const yy = y - 14; put.push(() => { c.fillStyle = ink; c.fillRect(M, yy, W, 2) }); y += 18; continue }
    const yy = y, jit = ((seed * 7 + put.length * 13) % 5 - 2) * .18
    if (r.t) { const px = r.big ? 39 : r.small ? 24 : 30; if (r.big) h = LH * 1.5; put.push(() => { c.fillStyle = ink; card && r.big ? c.font = '900 41px "Public Sans", sans-serif' : font(px, r.big); fit(c, r.t, M, yy + jit, W) }) }
    if (r.k) put.push(() => { const kx = card ? 235 : 200; font(card ? 25 : 28, 1); c.fillStyle = card ? '#8f0f18' : ink; c.fillText(r.k[0], M, yy); c.fillStyle = ink; font(card ? 31 : 30); fit(c, r.k[1], M + kx, yy, W - kx) })
    if (r.c) put.push(() => { let x = M; font(r.h ? 23 : 28, r.h); c.fillStyle = ink; r.c.forEach((s, i) => { fit(c, s, x, yy, r.w[i] * W - 8); x += r.w[i] * W }); if (r.h) c.fillRect(M, yy + 12, W, 2) })
    if (r.hand) put.push(() => { c.save(); c.translate(M + 10, yy + 22); c.rotate(-.035); c.font = 'italic 500 41px "Snell Roundhand", "Segoe Script", "Brush Script MT", cursive'; c.fillStyle = '#24346e'; c.fillText(r.hand, 0, 0); c.restore() })
    if (r.bar) put.push(() => { font(30); c.fillStyle = ink; c.fillText(r.bar[0], M, yy); const a = c.measureText(r.bar[0]).width; c.fillStyle = '#050505'; c.fillRect(M + a, yy - 29, W * r.bar[1], 39); c.fillStyle = ink; c.fillText(r.bar[2], M + a + W * r.bar[1] + 4, yy) })
    const box = [M - 16, top - 37, W + 32, h]; if (r.id) { marks[r.id] = box; if (r.span) spans.push([r.id, r.span]) }
    if (r.idc) for (const n in r.idc) { const x = M + r.w.slice(0, r.idc[n]).reduce((a, b) => a + b, 0) * W; marks[n] = [x - 12, top - 37, r.w[r.idc[n]] * W + 8, h] }
    for (const s of spans) if (s[0] !== r.id && s[1] > 1) { marks[s[0]][3] = top - 37 + h - marks[s[0]][1]; s[1]-- }
    y += h
  }
  const mk = marks[mark]
  if (mk) { c.save(); c.globalCompositeOperation = 'multiply'; c.fillStyle = '#ffdc4ad0'; const [x, yy, w, h] = mk; c.beginPath(); c.moveTo(x - 4, yy + 3); c.lineTo(x + w + 3, yy - 1); c.lineTo(x + w - 2, yy + h - 2); c.lineTo(x - 1, yy + h + 2); c.fill(); c.restore() }
  put.forEach(f => f())
  if (doc.demo) {
    c.save(); c.translate(PW / 2, PH * .63); c.rotate(-.42); c.textAlign = 'center'; c.font = '900 92px "Public Sans", sans-serif'; c.fillStyle = '#b3121d26'; c.fillText('PRACTICE FILE', 0, 0); c.restore()
    c.fillStyle = '#b3121d'; c.fillRect(0, PH - 62, PW, 62); c.fillStyle = '#f5ecdc'; c.textAlign = 'center'; c.font = '700 27px "Public Sans", sans-serif'; c.fillText('FICTIONAL RECORD, MADE FOR PRACTICE', PW / 2, PH - 21); c.textAlign = 'left'
  }
  return mk || null
}
function fit(c, s, x, y, w) { const m = c.measureText(s).width; if (m > w) { c.save(); c.translate(x, y); c.scale(w / m, 1); c.fillText(s, 0, 0); c.restore() } else c.fillText(s, x, y) }
function folder(c) {
  c.fillStyle = '#c99b59'; c.fillRect(0, 0, PW, PH); const g = c.createLinearGradient(0, 0, PW, PH); g.addColorStop(0, '#fff3'); g.addColorStop(1, '#5a34103a'); c.fillStyle = g; c.fillRect(0, 0, PW, PH); texture(c, PW, PH, 5)
  c.fillStyle = '#8a5f2c'; c.fillRect(0, 118, PW, 5); c.fillStyle = '#1d1b19'; c.font = '700 40px "Courier Prime", monospace'; c.fillText('VISITOR LOG', 80, 82)
  c.save(); c.translate(PW / 2, PH * .52); c.rotate(-.16); c.strokeStyle = c.fillStyle = '#a5121c'; c.lineWidth = 9; c.strokeRect(-310, -88, 620, 160); c.textAlign = 'center'; c.font = '900 92px "Public Sans", sans-serif'; c.fillText('NOT YET', 0, 28); c.restore(); return null
}
function board(c, doc, mark, stats) {
  c.fillStyle = '#131416'; c.fillRect(0, 0, PW, PH); c.fillStyle = '#b3121d'; c.fillRect(0, 0, PW, 168); c.fillStyle = '#f2eadb'; c.font = '900 66px "Public Sans", sans-serif'; c.fillText('THE NAUGHTY LIST', 62, 92); c.font = '500 30px "Public Sans", sans-serif'; c.fillText('Paperwork only. Never people.', 62, 138)
  const L = stats?.naughty || []; let y = 262, hit = null
  for (const r of L.slice(0, 7)) { const n = r.practice + r.released, on = r.id === mark
    if (on) { hit = [30, y - 62, PW - 60, 104]; c.fillStyle = '#b3121d40'; c.fillRect(...hit); c.fillStyle = '#b3121d'; c.fillRect(30, y - 62, 8, 104) }
    c.fillStyle = n ? '#f2eadb' : '#f2eadb66'; c.font = '700 33px "Public Sans", sans-serif'; fit(c, r.label, 62, y, 610); c.font = '500 24px "Public Sans", sans-serif'; c.fillStyle = '#f2eadb99'; c.fillText(r.practice ? `${r.practice} practice, ${r.released} released` : 'in pages read so far', 62, y + 33)
    c.textAlign = 'right'; c.font = '700 70px "Courier Prime", monospace'; c.fillStyle = n ? '#f2eadb' : '#f2eadb55'; c.fillText(n, PW - 62, y + 22); c.textAlign = 'left'; y += 122 }
  const p = stats?.pages || { practice: 0, released: 0 }; c.fillStyle = '#ece5d8'; c.fillRect(0, PH - 128, PW, 128); c.fillStyle = '#131416'; c.font = '900 34px "Public Sans", sans-serif'; c.fillText('PAGES READ', 62, PH - 54); c.textAlign = 'right'; c.font = '700 34px "Courier Prime", monospace'; c.fillText(p.released.toLocaleString('en-US') + (p.practice ? `  +${p.practice} practice` : ''), PW - 62, PH - 54); c.textAlign = 'left'; return hit
}
/** What a screen shows when no record is up: the station card, or the evidence color being explained. */
export function drawIdle(cv, badge, k = 1, stats = null) {
  if (!badge && stats?.food) return tally(cv, stats, k)
  cv.width = PW * k; cv.height = PH * k; const c = cv.getContext('2d'); c.setTransform(k, 0, 0, k, 0, 0); c.fillStyle = '#0d1013'; c.fillRect(0, 0, PW, PH); c.textAlign = 'center'
  if (badge) { c.fillStyle = badge[1]; c.fillRect(90, 300, PW - 180, 420); c.fillStyle = '#0d1013'; c.font = '900 76px "Public Sans", sans-serif'; const w = badge[0].split(' '), L = w.length > 2 ? [w[0] + ' ' + w[1], w.slice(2).join(' ')] : w; L.forEach((s, i) => fitMid(c, s, PW / 2, 500 + i * 92, PW - 240)) }
  else { c.strokeStyle = '#2b3036'; c.lineWidth = 3; for (let i = 0; i < 9; i++) { const y = 150 + i * 46, w = 300 + i * 137 % 340; if (i % 4 === 1) { c.fillStyle = '#23272c'; c.fillRect(110, y - 12, w, 24) } else { c.beginPath(); c.moveTo(110, y); c.lineTo(110 + w, y); c.stroke() } } c.fillStyle = '#ece5d8'; c.font = '900 98px "Public Sans", sans-serif'; c.fillText('REDACTED', PW / 2, 760); c.fillStyle = '#b3121d'; c.fillRect(120, 712, PW - 240, 20); c.fillStyle = '#8f8b83'; c.font = '400 34px "Courier Prime", monospace'; c.fillText('NO RECORD ON SCREEN', PW / 2, 850) }
  c.textAlign = 'left'
}
function fitMid(c, s, x, y, w) { const m = c.measureText(s).width; c.save(); c.translate(x, y); if (m > w) c.scale(w / m, 1); c.fillText(s, 0, 0); c.restore() }
/** The running counters: pages read, and food words found on them. A count, not a code. */
function tally(cv, st, k) {
  cv.width = PW * k; cv.height = PH * k; const c = cv.getContext('2d'); c.setTransform(k, 0, 0, k, 0, 0); c.fillStyle = '#0d1013'; c.fillRect(0, 0, PW, PH)
  const F = [...st.food], pz = F.find(f => f.word === 'pizza')?.n || 0, rest = F.filter(f => f.word !== 'pizza').sort((a, b) => b.n - a.n).slice(0, 6), f = n => n.toLocaleString('en-US')
  c.fillStyle = '#b3121d'; c.fillRect(0, 0, PW, 128); c.fillStyle = '#f2eadb'; c.font = '900 56px "Public Sans", sans-serif'; c.fillText('THE WORD COUNT', 60, 84)
  c.textAlign = 'center'; c.font = '700 270px "Courier Prime", monospace'; c.save(); const w = c.measureText(f(pz)).width; c.translate(PW / 2, 420); if (w > PW - 100) c.scale((PW - 100) / w, 1); c.fillText(f(pz), 0, 0); c.restore(); c.font = '900 66px "Public Sans", sans-serif'; c.fillText('PIZZA', PW / 2, 510)
  let y = 618; for (const r of rest) { c.textAlign = 'left'; c.fillStyle = '#f2eadbcc'; c.font = '700 38px "Public Sans", sans-serif'; c.fillText(r.word[0].toUpperCase() + r.word.slice(1), 90, y); c.textAlign = 'right'; c.font = '700 44px "Courier Prime", monospace'; c.fillText(f(r.n), PW - 90, y); y += 64 }
  c.fillStyle = '#ece5d8'; c.fillRect(0, PH - 176, PW, 176); c.fillStyle = '#131416'; c.textAlign = 'left'; c.font = '900 38px "Public Sans", sans-serif'; c.fillText('PAGES READ', 60, PH - 104); c.textAlign = 'right'; c.font = '700 50px "Courier Prime", monospace'; c.fillText(f(st.pages.released), PW - 60, PH - 102); c.textAlign = 'left'; c.font = '500 30px "Public Sans", sans-serif'; c.fillText('A count of words on the page. Not a code.', 60, PH - 46)
}
