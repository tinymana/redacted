import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'
import { position, upcoming } from '../broadcast/src/playout.js'; import { direct, CAMERAS, shotAt } from '../broadcast/src/director.js'
const R = { epoch: '2026-01-01T00:00:00Z', items: [{ id: 'a', dur: 10 }, { id: 'b', dur: 20.5 }, { id: 'i', dur: 5, kind: 'ident' }] }, E = Date.parse(R.epoch)
test('two viewers at the same instant see the same moment', () => { const a = position(R, E + 123456), b = position(R, E + 123456); assert.deepEqual(a, b) })
test('segments follow each other with no gap, and the day never runs out', () => { let prev = null; for (let ms = 0; ms < 86400e3; ms += 977) { const p = position(R, E + ms); assert.ok(p.t >= 0 && p.t < p.item.dur + 1e-6); if (prev && prev.index !== p.index) assert.equal(p.index, (prev.index + 1) % 3); prev = p } })
test('second time round is marked as a repeat', () => { assert.equal(position(R, E + 5e3).repeat, false); assert.equal(position(R, E + 36e3).repeat, true) })
test('works before the start date too', () => { const p = position(R, E - 3000); assert.equal(p.item.id, 'i'); assert.ok(p.t > 0) })
test('up next skips station idents', () => assert.deepEqual(upcoming(R, E + 1e3, 3).map(x => x.id), ['b', 'a', 'b']))
for (const f of fs.readdirSync('data/segments')) test('camera plan for ' + f, () => {
  const s = JSON.parse(fs.readFileSync('data/segments/' + f)), P = direct(s); assert.deepEqual(P, direct(s)); assert.equal(P[0].s, 0); assert.equal(P.at(-1).e, s.dur)
  P.forEach((p, i) => { assert.ok(CAMERAS.includes(p.cam), p.cam); assert.ok(p.e - p.s > .8, `${p.cam} flashes by at ${p.s}`); assert.ok(p.e - p.s < 16 || s.kind === 'ident', `${p.cam} sits ${p.e - p.s}s`); if (i) assert.equal(P[i - 1].e, p.s) })
  for (const l of s.lines.filter(l => l.full)) assert.ok(P.some(p => p.cam === 'document' && p.s < l.e && p.e > l.s), 'document shown at ' + l.s)
})
test('every claim on air has a color and a page behind it', () => { const C = JSON.parse(fs.readFileSync('content/claims.json')); for (const f of fs.readdirSync('content/segments')) { const s = JSON.parse(fs.readFileSync('content/segments/' + f)); for (const l of s.lines) { if (!l.claim) continue; const c = C[l.claim]; assert.ok(c, l.claim); assert.match(c.class, /^(GREEN|BLUE|YELLOW|ORANGE|GRAY)$/); for (const x of c.source) assert.ok(x.page && fs.existsSync(`content/documents/${x.doc}.json`)) } } })
test('only approved segments are in the rundown', () => { const r = JSON.parse(fs.readFileSync('data/rundown.json')); for (const i of r.items) assert.equal(JSON.parse(fs.readFileSync(`data/segments/${i.id}.json`)).status, 'approved') })
