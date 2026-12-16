import { drawPaper, parseRef } from './broadcast/src/paper.js'
import { position, upcoming, syncClock } from './broadcast/src/playout.js'
const $ = id => document.getElementById(id), esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])), J = u => fetch('data/' + u, { cache: 'no-cache' }).then(r => r.json())
const COL = { GREEN: ['Verified fact', '#58b96a', 'We can show the page, and something independent backs it up.'], BLUE: ['Documented reference', '#6aa5ea', 'It is in the document. Somebody wrote it down. That is all it means.'], YELLOW: ['Unverified allegation', '#eccb3e', 'Nobody has proved it. Tips stay yellow, whoever they came from.'], ORANGE: ['Disputed claim', '#f08a35', 'People disagree, and we say who.'], GRAY: ['Unknown or unresolved', '#a9aaad', 'We don’t know.'] }
let docs = {}, stats, off = 0, rd
const title = s => s.toLowerCase().replace(/(^|\s)\w/g, c => c.toUpperCase())
const kind = d => d.board ? 'Station board' : d.card ? 'Source card' : d.demo ? 'Practice record, fictional' : 'Released record'
const textOf = p => p.rows.map(r => [r.t, r.k?.join(' '), r.c?.join(' '), r.bar && r.bar[0] + '[redacted]' + r.bar[2], r.hand].filter(Boolean).join(' ')).filter(Boolean)
const dateText = d => !d ? '' : /^\d{4}$/.test(d) ? d : new Date(d + 'T12:00Z').toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' })
function paper(d, page = 1, o = {}) { const c = document.createElement('canvas'); drawPaper(c, d, page, { stats, k: .6, ...o }); c.setAttribute('role', 'img'); c.setAttribute('aria-label', `${d.title}, page ${page}`); return c }
export function openDoc(id, page = 1, mark = null) {
  const d = docs[id]; if (!d) return; const b = $('dbody'); b.innerHTML = `<h3 id="dt">${esc(d.title)}</h3><p>${esc(kind(d))}. ${esc(d.source)}${d.date ? ', ' + dateText(d.date) : ''}. ${d.card ? '' : esc(d.id)}</p>${d.url ? `<p><a href="${esc(d.url)}" target="_blank" rel="noopener">View original source</a></p>` : d.demo ? '<p>There is no original. This record was invented to test the newsroom.</p>' : ''}<div class="pg"><button id="pp">Previous page</button><span>Page ${page} of ${d.pages.length}</span><button id="pn">Next page</button></div>`
  b.append(paper(d, page, { mark, k: 1.5 })); $('pp').disabled = page < 2; $('pn').disabled = page >= d.pages.length; $('pp').onclick = () => openDoc(id, page - 1); $('pn').onclick = () => openDoc(id, page + 1); if (!$('dlg').open) $('dlg').showModal() }
$('dlg').addEventListener('click', e => e.target === $('dlg') && $('dlg').close())
// ---- live
let cur = '', segs = {}
async function live() {
  const t = Date.now() + off, p = position(rd, t), s = p.item, id = s.kind === 'ident' ? cur || s.id : s.id
  const f = new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' }); $('next').innerHTML = upcoming(rd, t, 4).map(u => `<li><time>${f.format(u.at)}</time><span>${esc(u.title)}</span></li>`).join('')
  if (cur === id) return; cur = id; $('now-title').textContent = s.title; $('now-show').textContent = title(s.show)
  $('now-note').textContent = s.kind === 'demo' ? 'Practice file. The county, the people and the records in this segment are fictional.' : 'AI-generated presenters. Scripts approved by a person.'
  const seg = segs[id] ??= await J(`segments/${id}.json`), box = $('now-docs'); if (cur !== id) return; box.replaceChildren(); const D = (seg.documents || []).filter(x => docs[x]); if (!D.length) box.textContent = 'No documents in this segment.'
  for (const x of D) { const b = document.createElement('button'); b.className = 'docbtn'; b.append(paper(docs[x], 1, { k: .2 })); b.insertAdjacentHTML('beforeend', `<div><b>${esc(docs[x].title)}</b><span>${esc(kind(docs[x]))}</span></div>`); b.onclick = () => openDoc(x); box.append(b) }
}
// ---- files
function files() {
  const all = Object.values(docs).filter(d => !d.board && !d.held), T = [...new Set(all.map(d => d.type))].sort(); $('type').insertAdjacentHTML('beforeend', T.map(t => `<option>${esc(t)}</option>`).join(''))
  const run = () => { const q = $('q').value.trim().toLowerCase(), ty = $('type').value, co = $('coll').value, L = $('filelist'); L.replaceChildren(); let n = 0
    for (const d of all) { if (ty && d.type !== ty) continue; if (co && co !== (d.card ? 'card' : d.demo ? 'demo' : 'real')) continue; let hit = null; if (q) { d.pages.some((p, i) => { const r = textOf(p).find(x => x.toLowerCase().includes(q)); if (r) hit = [i + 1, r]; return r }); if (!hit && !(d.title + d.id).toLowerCase().includes(q)) continue }
      n++; const b = document.createElement('button'); b.className = 'file'; b.append(paper(d, hit?.[0] || 1)); let ex = ''; if (hit) { const i = hit[1].toLowerCase().indexOf(q); ex = `<em>p. ${hit[0]}: ${esc(hit[1].slice(0, i))}<mark>${esc(hit[1].slice(i, i + q.length))}</mark>${esc(hit[1].slice(i + q.length))}</em>` }
      b.insertAdjacentHTML('beforeend', `<b>${esc(d.title)}</b><span>${esc(kind(d))}</span><span>${d.date ? dateText(d.date) : ''}</span>${ex}`); b.onclick = () => openDoc(d.id, hit?.[0] || 1); L.append(b) }
    const real = all.filter(d => !d.demo && !d.card).length; $('found').textContent = co === 'real' && !real ? 'No released records have been approved yet.' : `${n} of ${all.length} records. Released government records approved so far: ${real}.` }
  for (const e of ['q', 'type', 'coll']) $(e).addEventListener('input', run); run() }
function timeline(T) { $('tl').innerHTML = T.map((e, i) => `<li style="--c:${COL[e.class][1]}"><time>${dateText(e.date)}<small>${e.kind === 'event' ? 'date it happened' : 'date on the document'}</small></time><div><b>${esc(e.title)}</b>${e.text ? `<p>${esc(e.text)}</p>` : ''}<button class="linkish" data-i="${i}">${esc(e.doc)}, page ${e.page}${e.demo ? ' (fictional)' : ''}</button></div></li>`).join(''); $('tl').onclick = e => { const b = e.target.closest('[data-i]'); if (b) { const x = T[b.dataset.i]; openDoc(x.doc, x.page) } } }
function evidence(B) {
  const P = Object.fromEntries(B.nodes.map(n => [n.id, { ...n, X: n.x * 10, Y: n.y * 6.2, w: Math.max(150, n.label.length * 10.6 + 28) }])), S = $('svg')
  S.innerHTML = B.links.map((l, i) => { const a = P[l.from], b = P[l.to]; return `<g class="l" tabindex="0" role="button" data-l="${i}" style="--c:${COL[l.class][1]}" aria-label="${esc(`${a.label} ${l.relation} ${b.label}`)}"><line x1="${a.X}" y1="${a.Y}" x2="${b.X}" y2="${b.Y}"/><line class="hit" x1="${a.X}" y1="${a.Y}" x2="${b.X}" y2="${b.Y}"/><text x="${(a.X + b.X) / 2}" y="${(a.Y + b.Y) / 2 + 5}">${esc(l.relation)}</text></g>` }).join('') + Object.values(P).map(n => `<g class="n" tabindex="0" role="button" data-n="${n.id}" aria-label="${esc(n.label)}"><rect x="${n.X - n.w / 2}" y="${n.Y - 32}" width="${n.w}" height="64"/><text x="${n.X}" y="${n.Y - 2}">${esc(n.label)}</text><text class="ty" x="${n.X}" y="${n.Y + 20}">${esc(n.type)}</text></g>`).join('')
  const line = l => `<p><b>${esc(P[l.from].label)} ${esc(l.relation)} ${esc(P[l.to].label)}</b><br><q>${esc(l.passage)}</q><br>${COL[l.class][0]}, ${dateText(l.date)}. <button class="linkish" data-d="${l.doc}:${l.page}">${l.doc}, page ${l.page}${l.demo ? ' (fictional)' : ''}</button></p>`
  const pick = g => { S.querySelectorAll('.sel').forEach(x => x.classList.remove('sel')); g.classList.add('sel'); $('blink').innerHTML = g.dataset.l ? line(B.links[g.dataset.l]) : B.links.filter(l => l.from === g.dataset.n || l.to === g.dataset.n).map(line).join('') }
  S.onclick = e => { const g = e.target.closest('g[tabindex]'); g && pick(g) }; S.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(e.target) } }; $('blink').onclick = e => { const r = e.target.dataset.d && parseRef(e.target.dataset.d); r && openDoc(r.doc, r.page) }; $('blink').textContent = 'Nothing selected yet.' }
function counts() { $('pg-rel').textContent = stats.pages.released.toLocaleString(); $('pg-prac').textContent = stats.pages.practice; $('naughty').innerHTML = stats.naughty.map(n => `<tr class="${n.released + n.practice ? '' : 'zero'}"><td>${esc(n.label)}</td><td>${n.released.toLocaleString()}</td><td>${n.practice}</td></tr>`).join('') }
function fixes(F) { $('fix').innerHTML = !F.corrections.length && !F.withdrawn.length ? '<p>No corrections yet.</p>' : '<ul>' + [...F.withdrawn.map(w => `<li>${dateText(w.date)}: ${esc(w.title || w.doc)} was withdrawn. ${esc(w.reason)}</li>`), ...F.corrections.map(c => `<li>${dateText(c.date)}: ${esc(c.text)}</li>`)].join('') + '</ul>' }
$('colors').innerHTML = Object.values(COL).map(c => `<dt style="--c:${c[1]}">${c[0]}</dt><dd>${c[2]}</dd>`).join('')
const nav = [...document.querySelectorAll('nav a')]; { const io = new IntersectionObserver(E => E.forEach(e => e.isIntersecting && nav.forEach(a => a.classList.toggle('on', a.hash === '#' + e.target.id))), { rootMargin: '-35% 0px -60%' }); document.querySelectorAll('main>section').forEach(s => io.observe(s)) }
async function boot() {
  $('player').src = 'broadcast/'; const [f, s, r, t, b, c] = await Promise.all(['files.json', 'stats.json', 'rundown.json', 'timeline.json', 'board.json', 'corrections.json'].map(J)); docs = Object.fromEntries(f.map(d => [d.id, d])); stats = s; rd = r
  await Promise.all([document.fonts.load('400 20px "Courier Prime"'), document.fonts.load('700 20px "Courier Prime"'), document.fonts.load('900 20px "Public Sans"'), document.fonts.load('700 20px "Public Sans"')]); counts(); files(); timeline(t); evidence(b); fixes(c); off = await syncClock(); live(); setInterval(live, 2000)
  setInterval(async () => { try { [rd, stats] = await Promise.all([J('rundown.json'), J('stats.json')]); counts() } catch {} }, 60000) }
boot()
