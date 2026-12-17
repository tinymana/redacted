"""The tip line, with a stand-in for Epstein Exposed. Nothing is sent."""
import io, json, os, sys, urllib.error
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_newsroom import room
from newsroom import autopilot, collect, ingest, store, tips
SAID = 'The generator in the north shed was serviced on Tuesday and the new fuel filter came with a two year warranty from the shop'
def stock(room):
    db, h = room[0], room[1]
    for n, t in (('1', 'Lunch menu for the week, soup and bread and a salad'), ('2', SAID), ('3', 'An invoice for nine folding chairs and a table'), ('4', 'One victim wrote about the invoice for the school')):
        p = os.path.join(h, f'HOUSE_OVERSIGHT_03000{n}.txt'); open(p, 'w').write(f'{t}\nHOUSE_OVERSIGHT_03000{n}'); ingest.add(db, h, p)
    ingest.run_queue(db, h); autopilot.drawer(db); return {r['filename'][-5]: r['id'] for r in db.execute('SELECT id, filename FROM docs')}
def site(answer, sent):
    def go(req, timeout=0):
        sent.append(req)
        if isinstance(answer, int): raise urllib.error.HTTPError(req.full_url, answer, 'no', {'Retry-After': '7200'}, None)
        return io.BytesIO(json.dumps(answer).encode())
    return go
NEXT = "SELECT id FROM docs WHERE status IN('review','approved') AND ai_read IS NULL ORDER BY (status='approved') DESC, (id IN (SELECT doc FROM tips)) DESC, id"
def test_a_lead_moves_our_own_page_up_and_leaves_nothing_behind(room):
    db = room[0]; d = stock(room); sent = []
    a = {'status': 'ok', 'data': {'documents': [{'id': 'x1', 'title': 'HOUSE OVERSIGHT 030003', 'summary': 'A secret summary of theirs'}, {'id': 'EFTA00123456', 'title': 'Something we do not hold'}, {'ref': 'HOUSE_OVERSIGHT_030004'}], 'emails': [{'body_snippet': '<b>' + SAID + '</b>'}]}, 'citation': {}}
    assert tips.look(db, site(a, sent)) == tips.EVERY; moved = {r[0] for r in db.execute('SELECT doc FROM tips')}
    assert moved == {d['2'], d['3']}                                                   # by its words, and by its number. The locked page stays locked
    assert [r[0] for r in db.execute(NEXT)] == [d['2'], d['3'], d['1']]
    assert 'redacted' in sent[0].get_header('User-agent').lower() and 'Mozilla' not in sent[0].get_header('User-agent') and not sent[0].has_header('X-api-key')
    assert 'secret summary' not in ' '.join(str(tuple(r)) for T in ('docs', 'log', 'tips', 'notes', 'settings') for r in db.execute(f'SELECT * FROM {T}')); assert collect.STATE['places'][tips.NAME]['ok']
def test_it_takes_no_for_an_answer(room, monkeypatch):
    db = room[0]; stock(room); sent = []; assert tips.look(db, site(403, sent)) == tips.DAY and len(sent) == 1 and not collect.STATE['places'][tips.NAME]['ok']
    assert tips.look(db, site(429, sent)) == 7200; monkeypatch.setenv('EPSTEIN_EXPOSED_KEY', 'abc'); tips.look(db, site({'data': []}, sent)); assert sent[-1].get_header('X-api-key') == 'abc'
def test_it_asks_nothing_when_nothing_is_waiting(room): sent = []; tips.look(room[0], site({'data': []}, sent)); assert sent == []
def test_odd_answers_do_no_harm(room):
    stock(room)
    for a in ([], {}, {'data': None}, {'data': {'x': 3}}, {'data': ['plain', {'a': None}]}, {'data': [{'t': 'invoice " OR * ' * 9}]}): tips.look(room[0], site(a, []))
