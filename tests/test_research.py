"""The research desk, tested with a stand-in for Claude. No key is used and nothing is sent."""
import json, os, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pytest
from test_newsroom import room, pdf, bring, A
from newsroom import research as R, desk, ingest, store
LOG = ['Dock log for the first week of summer', 'June 3: forty lamps signed for at the loading dock by the night clerk', 'A pizza and two coffees were left for the crew', 'The gate was locked at nine that evening as usual']
class Fake:
    def __init__(s, **k): s.sent = []; s.k = k
    def __call__(s, b):
        s.sent.append(b); t = b['messages'][0]['content']; sysm = b['system']
        if 'pull out' in sysm: o = s.k.get('read') or {'gist': 'Lamps.', 'date_on_document': '2001-06-03', 'document_type': 'Log', 'notes': [dict(page=1, passage=p, why='It dates the delivery.', kind='date', weight=w) for p, w in s.k.get('notes', []) if p in t] + [dict(page=1, passage='Ninety lamps were stolen by night', why='Invented.', kind='money', weight=5)]}
        elif 'two puppet reporters' in sysm:
            import re; ids = [int(x) for x in re.findall(r'<note id="(\d+)"', t)]; docs = re.findall(r'record="([\w-]+)"', t); two = [ids[0], next(i for i, d in zip(ids, docs) if d != docs[0])]
            ln = lambda w, x, c=0, k='none': dict(who=w, text=x, claim=c, take=k, mood='plain', look='cam')
            o = {'title': s.k.get('title', 'Forty Lamps'), 'show': 'INSIDE THE FILES', 'claims': [dict(text='Forty lamps arrived on June 3.', color='GREEN', response='', note_ids=two)], 'lines': s.k.get('lines', lambda l: [l('V', 'Forty lamps arrived on June 3.', 1), l('W', 'Theory one. The dock knew.', 0, 'theory'), l('V', 'It is a dock, Walter.')])(ln)}
        elif 'last check' in sysm: o = {'points_to_a_person': False, 'accuses': False, 'touches_harm': False, 'goes_beyond': False, 'reason': '', **s.k.get('last', {})}
        else: o = s.k.get('check', {'supported': True, 'names_private_person': False, 'problem': ''})
        return {'content': [{'type': 'text', 'text': json.dumps(o)}], 'stop_reason': 'end_turn', 'usage': {'input_tokens': 1000, 'output_tokens': 200}}
NOTES = [('Forty lamps were delivered on June 3', 4), ('The invoice was paid in full by the treasurer', 3), ('forty lamps signed for at the loading dock', 4), ('The gate was locked at nine that evening', 2)]
def setup(room, **k):
    i, _ = bring(room, pdf(room[3] / 'a.pdf', [A])); j, _ = bring(room, pdf(room[3] / 'b.pdf', [LOG])); f = Fake(notes=NOTES, **k); [R.read_one(room[0], x, f) for x in (i, j)]; return i, j, f
def test_reader_keeps_only_exact_words_and_never_sees_the_locked_drawer(room):
    i, j, f = setup(room); n = [r['passage'] for r in room[0].execute('SELECT * FROM notes')]; assert len(n) == 4 and not any('Ninety' in x for x in n)
    k, d = bring(room, pdf(room[3] / 'c.pdf', [['Call 415-555-0134 about the victim']])); assert d['status'] == 'quarantine'; before = len(f.sent); assert R.read_one(room[0], k, f) == 0 and len(f.sent) == before
def test_private_details_are_masked_before_a_page_leaves(room):
    k, _ = bring(room, pdf(room[3] / 'c.pdf', [['The office memo about chairs and tables', 'Call 415-555-0134 after six']])); desk.unlock(room[0], k, 'Test Editor', 'It is the public press line'); f = Fake(); R.read_one(room[0], k, f); assert '555-0134' not in json.dumps(f.sent) and 'chairs' in json.dumps(f.sent)
def test_draft_waits_then_one_approval_puts_it_on_air(room):
    i, j, f = setup(room); s = R.draft(room[0], room[2], f); st = room[0].execute('SELECT * FROM stories').fetchone(); assert st['status'] == 'ready', st['problems']; assert not os.path.exists(f'{room[2]}/content/segments/{s}.json')
    with pytest.raises(desk.No): R.approve(room[0], room[2], s, 'Test Editor', False)
    with pytest.raises(desk.No): R.approve(room[0], room[2], s, '', True)
    R.approve(room[0], room[2], s, 'Test Editor', True); r = desk.send(room[0], room[2]); assert [h['why'] for h in r['held'] if h['id'] == s] == [['not recorded yet']]; assert r['stats']['pages'] == {'practice': 0, 'released': 2, 'cleared': 2}
def test_a_claim_the_checker_rejects_blocks_the_draft(room):
    _, _, f = setup(room, check={'supported': False, 'names_private_person': False, 'problem': 'The page says May.'}); s = R.draft(room[0], room[2], f); st = room[0].execute('SELECT * FROM stories').fetchone(); assert st['status'] == 'blocked' and 'May' in st['problems']
    with pytest.raises(desk.No): R.approve(room[0], room[2], s, 'Test Editor', True)
@pytest.mark.parametrize('line,why', [(('W', 'Pizza is a code for something else.', 0, 'theory'), 'food'), (('W', 'Pat Example hid the lamps.', 0, 'theory'), 'names'), (('V', 'It cost $9,000 in 1994.', 0, 'none'), 'without a source'), (('W', 'My theory stands alone.', 0, 'theory'), 'unanswered')])
def test_bad_lines_block_the_draft(room, line, why):
    _, _, f = setup(room, lines=lambda l: [l('V', 'Forty lamps arrived on June 3.', 1), l(*line)] + ([l('V', 'No.')] if why != 'unanswered' else [])); R.draft(room[0], room[2], f); st = room[0].execute('SELECT * FROM stories').fetchone(); assert st['status'] == 'blocked' and why in st['problems'].lower()
def test_a_withdrawn_record_stops_a_waiting_draft(room):
    i, j, f = setup(room); s = R.draft(room[0], room[2], f); desk.withdraw(room[0], room[2], i, 'Test Editor', 'The agency pulled it.')
    with pytest.raises(desk.No): R.approve(room[0], room[2], s, 'Test Editor', True)
    assert desk.doc(room[0], j)['status'] == 'review'
def test_budget_is_a_hard_stop(room, monkeypatch):
    i, _ = bring(room, pdf(room[3] / 'a.pdf', [A])); monkeypatch.setenv('REDACTED_MAX_USD_A_DAY', '0.0001'); f = Fake(); assert R.step(room[0], room[2], f) is False; assert f.sent == [] and 'budget' in R.STATE['doing']; monkeypatch.setenv('REDACTED_MAX_USD_A_DAY', '5'); assert R.step(room[0], room[2], f) is True and 0 < R.spent(room[0]) < .01
def test_works_through_everything_then_rests(room):
    for k in range(3): ingest.add(room[0], room[1], pdf(room[3] / f'{k}.pdf', [[f'Report number {k} on the parking structure', f'Level {k} was repainted in the spring of that year']]))
    ingest.run_queue(room[0], room[1]); f = Fake(); n = 0
    while R.step(room[0], room[2], f) and n < 50: n += 1
    assert n == 3 and R.STATE['doing'] == 'Everything has been read'
def test_food_is_counted_and_copies_are_not(room):
    p = pdf(room[3] / 'b.pdf', [LOG]); bring(room, p); s = desk.stats(room[0])['food']; assert s == {'pizza': 1, 'coffee': 2 - 1}; bring(room, pdf(room[3] / 'again.pdf', [LOG[:2], LOG[2:]])); assert desk.stats(room[0])['food'] == s; assert ingest.count_words('Pizzas, pizza; pizzazz. Hot dogs') == {'pizza': 2, 'hot dog': 1}
def test_inbox_takes_folders_and_zips_and_leaves_pictures(room, monkeypatch):
    h = room[1]; box = os.path.join(h, 'inbox', 'set1'); os.makedirs(box); pdf(os.path.join(box, 'a.pdf'), [A]); open(os.path.join(box, 'x.jpg'), 'wb').write(b'x')
    with zipfile.ZipFile(os.path.join(h, 'inbox', 'z.zip'), 'w') as z: z.write(pdf(room[3] / 'b.pdf', [LOG]), '../../evil.pdf'); z.writestr('pic.png', b'x')
    monkeypatch.setattr(ingest.time, 'time', lambda t=__import__('time').time() + 60: t); assert ingest.take_inbox(room[0], h) == 2; ingest.run_queue(room[0], h); assert desk.stats(room[0])['pages'] == 2; assert not os.path.exists(os.path.join(room[3], 'evil.pdf')); assert sorted(x.split('_', 1)[1] for x in os.listdir(os.path.join(h, 'not_taken'))) == ['x.jpg', 'z.zip']
def test_fetch_stays_out_from_behind_the_age_prompt(room):
    calls = []
    def op(*a, **k): calls.append(1); raise AssertionError
    for u in ('https://www.justice.gov/epstein/files/DataSet%201/EFTA1.pdf', 'https://justice.gov/Epstein/doj-disclosures', 'file:///etc/passwd'): assert ingest.fetch(room[0], room[1], u, opener=op)[0] is None
    assert calls == []
def test_full_screen_needs_something_to_show():
    from newsroom import publish as pub
    assert 'a full-screen shot has nothing to show' in pub.check({'status': 'approved', 'lines': [{'who': 'W', 'text': 'Look.', 'full': 'a'}]}, {}, {}, set())
class Web:
    """A pretend internet: {address: bytes, or an error number}."""
    def __init__(s, pages): s.pages = pages; s.asked = []
    def __call__(s, req, timeout=0):
        import io, urllib.error
        u = req.full_url; s.asked.append(u); b = s.pages.get(u, 404)
        if isinstance(b, int): raise urllib.error.HTTPError(u, b, 'no', {}, None)
        r = io.BytesIO(b); r.url = u; return r
def test_robots_patterns():
    R = ingest.Robots('User-agent: Googlebot\nDisallow: /\n\nUser-agent: *\nCrawl-delay: 10\nDisallow: /*?page=\nDisallow: /core/\nAllow: /core/*.css$\nDisallow: /*sendto_form$'); assert R.delay == 10 and R.ok('/a/b.pdf') and not R.ok('/a?page=2') and R.ok('/core/x.css') and not R.ok('/core/x') and not R.ok('/y/sendto_form') and R.ok('/y/sendto_form/z')
    assert not ingest.Robots('User-agent: *\nDisallow: /').ok('/x') and ingest.Robots('').ok('/x') and not ingest.Robots('User-agent: A\nUser-agent: *\nDisallow: /q').ok('/q1')
def test_collector_finds_new_records_once_and_respects_no(room, monkeypatch):
    from newsroom import collect as C
    monkeypatch.setattr(ingest, '_robots', {}); monkeypatch.setattr(ingest.time, 'sleep', lambda s: None); monkeypatch.setattr(C, 'ROOM', 0); B = 'https://vault.fbi.gov/jeffrey-epstein'; P = B + '/Jeffrey%20Epstein%20Part%20'
    body = open(pdf(room[3] / 'v.pdf', [LOG]), 'rb').read(); web = Web({'https://vault.fbi.gov/robots.txt': b'User-agent: *\nDisallow: /login', B: f'<a href="{P}01/view">1</a><a href="{P}01/view">1</a><a href="{P}02/view">2</a><a href="https://evil.example/jeffrey-epstein/x/view">x</a>'.encode(), P + '01/at_download/file': body, P + '02/at_download/file': 403})
    only = {'FBI Vault': C.vault}; assert C.look(room[0], web, only) == 2 and C.look(room[0], web, only) == 0
    assert C.pull(room[0], room[1], web) and C.pull(room[0], room[1], web) and not C.pull(room[0], room[1], web); ingest.run_queue(room[0], room[1]); st = {r['title']: (r['status'], r['tries']) for r in room[0].execute('SELECT * FROM found')}
    assert st == {'FBI Vault: Jeffrey Epstein Part 01': ('got', 1), 'FBI Vault: Jeffrey Epstein Part 02': ('waiting', 1)}; s = desk.stats(room[0]); assert s['pages'] == 1 and s['food']['pizza'] == 1
    web.pages['https://vault.fbi.gov/jeffrey-epstein'] = 403; C.look(room[0], web, only); assert C.STATE['places']['FBI Vault'] == {**C.STATE['places']['FBI Vault'], 'ok': False, 'note': 'the site turned the newsroom away'}
def test_collector_reads_the_federal_register(room, monkeypatch):
    from newsroom import collect as C
    monkeypatch.setattr(ingest, '_robots', {}); monkeypatch.setattr(ingest.time, 'sleep', lambda s: None); got = C.register(lambda u: json.dumps({'results': [{'title': 'Report', 'pdf_url': 'https://www.govinfo.gov/x.pdf', 'publication_date': '2026-08-27', 'type': 'Notice'}, {'title': 'No file', 'pdf_url': None}]})); assert [g['url'] for g in got] == ['https://www.govinfo.gov/x.pdf']
    assert not any(ingest.gated(u[0]) for u in C.OPEN)
def test_house_oversight_text_zip_is_labelled_and_split_by_page(room, monkeypatch):
    h = room[1]; n = lambda i: f'HOUSE_OVERSIGHT_0{i}'
    book = ''.join(f'Plain words about the weather on page {i}.\n{n(10000 + i)}\n' for i in range(1, 8)).replace('page 2.', 'page 2. A victim wrote to us.')
    os.makedirs(os.path.join(h, 'inbox'), exist_ok=True)
    with zipfile.ZipFile(os.path.join(h, 'inbox', 'TEXT.zip'), 'w') as z: z.writestr('TEXT/001/HOUSE_OVERSIGHT_010001.txt', '\ufeff' + book); z.writestr('IMAGES/001/HOUSE_OVERSIGHT_010001.jpg', b'x')
    monkeypatch.setattr(ingest.time, 'time', lambda t=__import__('time').time() + 60: t); assert ingest.take_inbox(room[0], h) == 1; ingest.run_queue(room[0], h)
    d = room[0].execute("SELECT * FROM docs WHERE filename LIKE '%010001%'").fetchone(); assert d['source_name'] == 'U.S. House Oversight Committee' and d['pages'] == 7 and d['status'] == 'quarantine'
    assert [r[0] for r in room[0].execute('SELECT bates FROM pages WHERE doc=? ORDER BY n', (d['id'],))][0] == 'HOUSE_OVERSIGHT010001'
    from newsroom import autopilot; autopilot.drawer(room[0])
    assert [r[0] for r in room[0].execute('SELECT n FROM pages WHERE doc=? AND withheld=0 ORDER BY n', (d['id'],))] == [4, 5, 6, 7]
    assert not room[0].execute("SELECT 1 FROM flags WHERE doc=? AND kind='missing'", (d['id'],)).fetchone()
    assert ingest.maker('EFTA00012345.pdf') == 'U.S. Department of Justice' and ingest.maker('notes.txt') is None
def test_an_email_address_is_blacked_out_and_the_rest_is_read(room, monkeypatch):
    from newsroom import autopilot
    db, h = room[0], room[1]; box = os.path.join(h, 'inbox'); os.makedirs(box, exist_ok=True); mk = lambda f, t: open(os.path.join(box, f), 'w').write(t)
    mk('HOUSE_OVERSIGHT_020001.txt', 'From: A [someone@example.com]\nTel 212-555-0187\nSSN 123-45-6789, DOB: 01/20/1953, card 4111 1111 1111 1111, account number 99887766\nShip to 14 Maple Grove Road\nSubject: lamps\nPlease order four lamps for the front hall.\nHOUSE_OVERSIGHT_020001')
    mk('HOUSE_OVERSIGHT_020002.txt', 'From: B [other@example.com]\nSubject: the case\nOne victim wrote to us about the school.\nHOUSE_OVERSIGHT_020002')
    monkeypatch.setattr(ingest.time, 'time', lambda t=__import__('time').time() + 60: t); ingest.take_inbox(db, h); ingest.run_queue(db, h)
    ids = {r['filename'][-5:-4]: r['id'] for r in db.execute('SELECT id, filename FROM docs')}
    store.log(db, 'x', 'kept locked', ids['1'], 'the older rule'); db.commit(); autopilot.drawer(db); st = {k: db.execute('SELECT status FROM docs WHERE id=?', (v,)).fetchone()[0] for k, v in ids.items()}
    assert st == {'1': 'review', '2': 'quarantine'}
    f = Fake(); R.read_one(db, ids['1'], f); t = json.dumps(f.sent); assert 'lamps' in t and not [x for x in ('example', '555', '6789', '1953', '4111', '99887766', 'Maple') if x in t], t
    assert ingest.private('write to someone@example.com') and ingest.private('call 212-555-0187')          # a quote with either is still refused
