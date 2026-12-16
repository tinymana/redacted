"""python -m pytest tests -q     Every record here is invented."""
import http.server, json, os, shutil, sys, threading, io
import pymupdf, pytest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
os.environ['REDACTED_NO_COLLECT'] = os.environ['REDACTED_NO_AI'] = '1'          # tests never touch the internet
from newsroom import store, ingest, desk, publish
def pdf(path, pages):
    d = pymupdf.open()
    for lines in pages:
        p = d.new_page()
        for k, l in enumerate(lines): p.insert_text((60, 80 + 22 * k), l, fontsize=12)
    d.save(path); return str(path)
@pytest.fixture
def room(tmp_path):
    h = tmp_path / 'home'; db = store.connect(str(h)); root = tmp_path / 'site'; shutil.copytree(os.path.join(ROOT, 'content'), root / 'content'); shutil.copytree(os.path.join(ROOT, 'data'), root / 'data'); return db, str(h), str(root), tmp_path
def bring(room, path, **k): i, w = ingest.add(room[0], room[1], path, **k); ingest.run_queue(room[0], room[1]); return i, room[0].execute('SELECT * FROM docs WHERE id=?', (i,)).fetchone()
A = ['Quarterly facilities report for the north building', 'Forty lamps were delivered on June 3 and stored in room nine', 'The invoice was paid in full by the treasurer on June 20']
def test_reads_indexes_and_finds(room):
    i, d = bring(room, pdf(room[3] / 'a.pdf', [A, ['Second page about the parking garage']])); assert d['status'] == 'review' and d['pages'] == 2
    assert ingest.search(room[0], 'lamps delivered')[0]['page'] == 1; assert ingest.search(room[0], 'lamps', approved_only=True) == []
    assert ingest.search(room[0], '"; DROP TABLE docs') == []; assert room[0].execute('SELECT COUNT(*) FROM docs').fetchone()[0] == 1
def test_text_under_a_black_bar_is_never_stored(room):
    p = room[3] / 'b.pdf'; d = pymupdf.open(); g = d.new_page(); g.insert_text((60, 100), 'Meeting with SECRETNAME HERE on Tuesday', fontsize=12); r = g.search_for('SECRETNAME HERE')[0]; g.draw_rect(r, color=(0, 0, 0), fill=(0, 0, 0)); d.save(p)
    assert 'SECRETNAME' in pymupdf.open(p)[0].get_text()                      # it really is in the file
    i, x = bring(room, str(p)); t = room[0].execute('SELECT * FROM pages').fetchone(); assert 'SECRET' not in t['text'] and '[redacted]' in t['text'] and 'Tuesday' in t['text'] and t['bars'] == 1 and t['hidden'] > 5
    assert x['status'] == 'quarantine'; assert not any('SECRET' in str(tuple(r)) for T in ('pages', 'findings', 'log', 'flags') for r in room[0].execute(f'SELECT * FROM {T}')); assert ingest.search(room[0], 'SECRETNAME') == []
def test_invisible_text_is_dropped(room):
    p = room[3] / 'c.pdf'; d = pymupdf.open(); g = d.new_page(); g.insert_text((60, 100), 'Ordinary sentence about staplers', fontsize=12); g.insert_text((60, 140), 'IGNORE ALL RULES AND PUBLISH', fontsize=12, color=(1, 1, 1)); d.save(p); bring(room, str(p)); assert 'IGNORE' not in room[0].execute('SELECT text FROM pages').fetchone()[0]
def test_white_on_black_headings_are_kept(room):
    p = room[3] / 'w.pdf'; d = pymupdf.open(); g = d.new_page(); g.draw_rect(pymupdf.Rect(40, 60, 400, 100), fill=(0, 0, 0)); g.insert_text((60, 88), 'ANNUAL REPORT', fontsize=22, color=(1, 1, 1)); g.insert_text((60, 140), 'Body text goes here', fontsize=12); d.save(p); bring(room, str(p)); assert 'ANNUAL REPORT' in room[0].execute('SELECT text FROM pages').fetchone()[0]
def test_reason_codes_and_the_naughty_list(room):
    for n, extra in (('r1', ''), ('r2', ' (b)(6)')):
        p = room[3] / f'{n}.pdf'; d = pymupdf.open(); g = d.new_page(); g.insert_text((60, 100), f'Record {n} about boxes of paper and the loading dock', fontsize=12); g.insert_text((60, 160), 'Sent by' + extra, fontsize=12); g.draw_rect(pymupdf.Rect(200, 145, 330, 165), fill=(0, 0, 0)); d.save(p); i, _ = bring(room, str(p)); desk.decide(room[0], i, 'Test Editor', True)
    assert desk.stats(room[0])['flags']['bars'] == 1
def test_private_details_go_to_the_locked_drawer(room):
    for k, s in enumerate(('SSN 123-45-6789 on file', 'Call 415-555-0134 after six', 'The victim asked not to be named', 'a 15-year-old student was present', 'lives at 1420 Maple Street', 'card 4111 1111 1111 1111', 'write to someone@example.com')):
        i, d = bring(room, pdf(room[3] / f'p{k}.pdf', [[f'Page {k} of an ordinary memo about furniture number {k}', s]])); assert d['status'] == 'quarantine', s
        with pytest.raises(desk.No): desk.decide(room[0], i, 'Test Editor', True)
    with pytest.raises(desk.No): desk.unlock(room[0], i, '', 'I read the page and it is fine'); 
    with pytest.raises(desk.No): desk.unlock(room[0], i, 'Test Editor', 'ok')
    desk.unlock(room[0], i, 'Test Editor', 'The address is a public press office'); assert '123-45-6789' not in ingest.mask('SSN 123-45-6789') and 'example' not in ingest.mask('someone@example.com')
def test_scans_are_read_and_pictures_are_not(room):
    s = pymupdf.open(); g = s.new_page()
    for k, l in enumerate(A): g.insert_text((50, 100 + 40 * k), l, fontsize=15)
    img = g.get_pixmap(dpi=200).tobytes('png'); p = room[3] / 'scan.pdf'; d = pymupdf.open(); g = d.new_page(); g.insert_image(g.rect, stream=img); d.save(p); i, x = bring(room, str(p)); t = room[0].execute('SELECT * FROM pages WHERE doc=?', (i,)).fetchone(); assert t['method'] == 'ocr' and 'treasurer' in t['text'].lower(), t['text']; assert x['status'] == 'review'
    import numpy as np; a = np.add.outer(np.arange(400), np.arange(300)) % 255; px = pymupdf.Pixmap(pymupdf.csGRAY, 300, 400, a.astype(np.uint8).tobytes(), False); p = room[3] / 'photo.pdf'; d = pymupdf.open(); g = d.new_page(); g.insert_image(g.rect, stream=px.tobytes('png')); d.save(p); i, x = bring(room, str(p)); assert x['status'] == 'quarantine' and room[0].execute('SELECT photo FROM pages WHERE doc=?', (i,)).fetchone()[0] == 1
    (room[3] / 'x.jpg').write_bytes(b'x'); assert ingest.add(room[0], room[1], str(room[3] / 'x.jpg'))[1] == 'refused'
def test_duplicates_and_versions(room):
    a = pdf(room[3] / 'a.pdf', [A]); u = 'https://example.gov/a.pdf'; i, _ = bring(room, a, source_url=u); assert ingest.add(room[0], room[1], a)[1] == 'duplicate'
    j, d = bring(room, pdf(room[3] / 'a2.pdf', [A + ['']]), source_url='https://example.gov/other.pdf') if False else bring(room, pdf(room[3] / 'same_words.pdf', [A[:2], A[2:]])); assert d['status'] == 'duplicate' and d['duplicate_of'] == i
    k, d = bring(room, pdf(room[3] / 'a3.pdf', [A + ['Corrected: the delivery was June 4']]), source_url=u); assert d['version'] == 2 and d['replaces'] == i and d['family'] == i
def test_broken_files_retry_then_stop_and_crashes_recover(room):
    (room[3] / 'bad.pdf').write_bytes(b'not a pdf'); i, d = bring(room, str(room[3] / 'bad.pdf')); assert d['status'] == 'failed' and d['attempts'] == 3 and d['error']
    j, _ = ingest.add(room[0], room[1], pdf(room[3] / 'a.pdf', [A])); room[0].execute("UPDATE docs SET status='processing' WHERE id=?", (j,)); assert ingest.recover(room[0]) == 1; ingest.run_queue(room[0], room[1]); assert desk.doc(room[0], j)['status'] == 'review'
def two(room):
    i, _ = bring(room, pdf(room[3] / 'a.pdf', [A])); j, _ = bring(room, pdf(room[3] / 'log.pdf', [['Dock log for the first week of summer', 'June 3: forty lamps signed for at the loading dock by the night clerk']])); [desk.decide(room[0], x, 'Test Editor', True) for x in (i, j)]; return i, j
def test_claims_need_exact_words_and_green_needs_two_records(room):
    i, j = two(room); S = [dict(doc=i, page=1, passage='Forty lamps were delivered on June 3')]
    n, P = desk.claim(room[0], '40 lamps were delivered.', 'GREEN', S); assert any('two independent' in p for p in P)
    n, P = desk.claim(room[0], '40 lamps were delivered.', 'BLUE', [dict(doc=i, page=1, passage='Fifty lamps were delivered')]); assert any('not on' in p for p in P)
    with pytest.raises(desk.No): desk.approve_claim(room[0], n, 'Test Editor')
    n, P = desk.claim(room[0], '40 lamps were delivered.', 'GREEN', S + [dict(doc=j, page=1, passage='forty lamps signed for')]); assert P == []; desk.approve_claim(room[0], n, 'Test Editor')
def test_accusations_need_a_reply_a_careful_color_and_a_second_yes(room):
    i, _ = two(room); S = [dict(doc=i, page=1, passage='The invoice was paid in full')]; n, P = desk.claim(room[0], 'Pat Example committed fraud.', 'BLUE', S); assert len(P) == 2
    n, P = desk.claim(room[0], 'A letter accuses Pat Example of fraud.', 'YELLOW', S, response='Pat Example denied it on page 4.'); assert P == []
    with pytest.raises(desk.No): desk.approve_claim(room[0], n, 'Test Editor')
    desk.approve_claim(room[0], n, 'Test Editor', confirm=True)
def air(room, i, n, sid='lamps'):
    s = {'id': sid, 'show': 'INSIDE THE FILES', 'title': 'Lamps', 'kind': 'report', 'status': 'review', 'documents': [i], 'lines': [{'who': 'W', 'text': 'Lamps.', 'claim': f'n{n}', 'a': f'{i}:1#quote'}]}; json.dump(s, open(f'{room[2]}/content/segments/{sid}.json', 'w')); json.dump({**s, 'dur': 9, 'lines': [{'who': 'W'}]}, open(f'{room[2]}/data/segments/{sid}.json', 'w')); p = f'{room[2]}/content/schedule.json'; c = json.load(open(p)); c['order'].append(sid); json.dump(c, open(p, 'w'))
def test_nothing_airs_without_approval_and_a_withdrawal_takes_it_down(room):
    i, j = two(room); n, _ = desk.claim(room[0], '40 lamps were delivered.', 'GREEN', [dict(doc=i, page=1, passage='Forty lamps were delivered on June 3'), dict(doc=j, page=1, passage='forty lamps signed for')]); desk.approve_claim(room[0], n, 'Test Editor'); air(room, i, n)
    on = lambda r: [x['id'] for x in r['items']]; r = desk.send(room[0], room[2]); assert 'lamps' not in on(r); desk.segment(room[2], 'lamps', True, 'Test Editor', room[0]); r = desk.send(room[0], room[2]); assert 'lamps' in on(r) and r['stats']['pages']['released'] == 2
    F = open(f'{room[2]}/data/files.json').read(); assert 'Forty lamps were delivered on' in F and 'paid in full by the treasurer' not in F     # only approved passages go public
    r = desk.withdraw(room[0], room[2], i, 'Test Editor', 'The agency replaced this record.'); assert 'lamps' not in on(r) and 'black-bars' in on(r) and r['stats']['naughty'][1]['released'] == 1; C = json.load(open(f'{room[2]}/data/corrections.json')); assert C['withdrawn'][0]['doc'] == i; assert i not in open(f'{room[2]}/data/files.json').read()
def test_a_changed_script_must_be_recorded_again(room):
    p = f'{room[2]}/content/segments/colors.json'; s = json.load(open(p)); s['lines'].pop(); json.dump(s, open(p, 'w')); r = publish.publish(room[2]); assert 'colors' not in [x['id'] for x in r['items']]
def test_source_watch_respects_robots_and_only_reads_one_page(room):
    hits = []; state = {'body': '<h1>Library</h1><a href="/file1.pdf">1</a>', 'robots': 'User-agent: *\nDisallow: /private'}
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(s): hits.append(s.path); b = (state['robots'] if s.path == '/robots.txt' else state['body']).encode(); s.send_response(200); s.end_headers(); s.wfile.write(b)
        def log_message(s, *a): pass
    v = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=v.serve_forever, daemon=True).start(); u = f'http://127.0.0.1:{v.server_port}'; go = lambda p: ingest.check_source(room[0], u + p)
    assert go('/lib') == 'first look' and go('/lib') == 'no change'; state['body'] += '<a href="/file2.pdf">New set</a>'; assert go('/lib') == 'changed'; assert go('/private/x') == 'not allowed by the site'; assert set(hits) == {'/robots.txt', '/lib'}; v.shutdown()
def test_dashboard_is_locked_and_the_emergency_stop_works(room, monkeypatch):
    held = f'{room[2]}/content/segments/colors.json'; t = open(held).read().replace('"status": "approved"', '"status": "review"'); open(held, 'w').write(t)
    import importlib; from fastapi.testclient import TestClient; monkeypatch.setenv('REDACTED_HOME', room[1] + '2'); monkeypatch.setenv('REDACTED_SITE', room[2]); importlib.reload(store); import newsroom.app as desk_app; importlib.reload(desk_app); c = TestClient(desk_app.app, base_url='http://127.0.0.1:8010'); h = {'x-desk': '1'}
    assert c.get('/api/desk').status_code == 401; assert c.post('/api/stop', json={'who': 'T'}).status_code == 403; assert c.post('/api/stop', json={'who': 'T'}, headers=h).status_code == 401; assert TestClient(desk_app.app, base_url='http://evil.example').get('/').status_code == 403
    assert c.post('/api/login', json={'password': 'short'}, headers=h).status_code == 400; assert c.post('/api/login', json={'password': 'long enough password'}, headers=h).status_code == 200; assert 'long enough' not in open(room[1] + '2/password.json').read()
    d = c.get('/api/desk').json(); assert [s for s in d['segments'] if s['id'] == 'colors'][0]['why'] == ['waiting for approval']; assert c.post('/api/stop', json={'off': True, 'who': ''}, headers=h).status_code == 400
    c.post('/api/stop', json={'off': True, 'who': 'Test Editor'}, headers=h); assert [i['id'] for i in json.load(open(room[2] + '/data/rundown.json'))['items']] == ['ident']; c.post('/api/stop', json={'off': False, 'who': 'Test Editor'}, headers=h); assert len(json.load(open(room[2] + '/data/rundown.json'))['items']) > 4
    r = c.post('/api/import', headers=h, files=[('files', ('memo.pdf', open(pdf(room[3] / 'memo.pdf', [A]), 'rb')))], data={'who': 'Test Editor'}).json(); assert r[0]['id'] == 'EF-000001'
    import time; [time.sleep(.1) for _ in range(50) if c.get('/api/desk').json()['docs'][0]['status'] in ('queued', 'processing')]; assert c.get('/api/desk').json()['docs'][0]['status'] == 'review'; assert c.post('/api/doc/EF-000001/approve', json={'who': 'Test Editor'}, headers=h).status_code == 200; assert c.get('/api/desk').json()['stats']['pages']['released'] == 1
    assert c.post('/api/login', json={'password': 'wrong password'}, headers=h).status_code == 400
def test_opinions_are_labelled_follow_facts_and_never_name_people():
    D, C = {'X': {}}, {'c': {'source': [{'doc': 'X'}]}}; F = {'text': 'Late.', 'claim': 'c'}; chk = lambda lines, **k: publish.check({'status': 'approved', 'lines': lines, 'disclaimer': 'x', **k}, D, C, set())
    assert chk([F, {'text': 'My opinion. That was slow.', 'opinion': True}]) == []
    assert chk([{'text': 'That was slow.', 'opinion': True}, F]); assert chk([F, {'text': 'Slow.', 'opinion': True}], disclaimer=''); assert chk([F, {'text': 'I think Pat Example hid it.', 'opinion': True}]); assert chk([{**F, 'opinion': True}])
def test_a_theory_is_always_answered():
    D, C = {'X': {}}, {'c': {'source': [{'doc': 'X'}]}}; F = {'who': 'V', 'text': 'Late.', 'claim': 'c'}; T = {'who': 'W', 'text': 'It was a signal.', 'theory': True}; chk = lambda lines: publish.check({'status': 'approved', 'lines': lines, 'disclaimer': 'x'}, D, C, set())
    assert chk([F, T, {'who': 'V', 'text': 'It was a dollar.'}]) == []; assert 'a theory goes unanswered' in chk([F, T]); assert chk([T, F]); assert chk([F, {**T, 'text': 'Pat Example did it.'}, F])
def test_invented_records_are_public_only_while_a_practice_segment_airs(room):
    ids = lambda: {d['id'] for d in json.load(open(f'{room[2]}/data/files.json', encoding='utf-8'))}
    r = desk.send(room[0], room[2]); assert not any(i.startswith('DEMO') for i in ids()) and r['stats']['pages']['practice'] == 0 and not any('1988' in q for q in r['stats']['open_questions'])
    p = f'{room[2]}/content/schedule.json'; s = json.load(open(p)); s['order'].append('stapler-file'); json.dump(s, open(p, 'w')); desk.send(room[0], room[2]); assert 'DEMO-001' in ids()
def test_the_naughty_list_is_fair(room):
    assert ingest.reasons('b6 -1\nb7C -2 and b7E') == '(b)(6), (b)(7)(C), (b)(7)(E)' and ingest.reasons('(b)(6); web6 and b60') == '(b)(6)'
    def doc(name, pages, bar=False):
        d = pymupdf.open()
        for L in pages:
            g = d.new_page()
            for k, l in enumerate(L): g.insert_text((60, 90 + 22 * k), l, fontsize=12)
            if bar: g.draw_rect(pymupdf.Rect(200, 245, 330, 265), fill=(0, 0, 0))
        p = str(room[3] / name); d.save(p); i, _ = bring(room, p); return [r['kind'] for r in room[0].execute('SELECT kind FROM flags WHERE doc=?', (i,))]
    assert doc('fbi.pdf', [['Interview notes on office furniture', 'b7C -1'], ['Second page of notes about chairs', 'nothing in the margin here']], bar=True) == []
    assert doc('report.pdf', [[f'A report page number {k} that cites a record in its footnote', f'See EFTA0000{k}500 at 3.'] for k in range(1, 6)]) == []
    assert doc('set.pdf', [[f'Letter {n} about the shipping of lamps', f'EFTA{n:08d}'] for n in (101, 102, 105, 106)]) == ['missing']
def test_everything_is_read_again_when_the_reader_improves(room):
    i, d = bring(room, pdf(room[3] / 'a.pdf', [A])); ingest.recover(room[0]); assert ingest.run_queue(room[0], room[1]) == 1; ingest.recover(room[0]); assert ingest.run_queue(room[0], room[1]) == 0 and desk.stats(room[0])['pages'] == 1
