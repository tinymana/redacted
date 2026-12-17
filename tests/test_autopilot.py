"""Autopilot, with a stand-in for Claude, the recorder and GitHub."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pytest
from test_newsroom import room, pdf, bring, A
from test_research import Fake, NOTES, LOG, setup
from newsroom import autopilot as P, collect, desk, research as R, store
def test_names():
    for t in ('It was signed by Acosta.', 'Pat Example hid it.', 'A note from Mr. Smith', 'Was that Maxwell?', 'SIGNED BY ACOSTA', 'The President called.  President Example left.', 'So Jean-Luc called.'): assert P.names(t), t
    for t in ('Forty lamps arrived on June 3.', 'The Justice Department wrote to Congress, Vivian.', 'Theory one. The dock knew.', "It's the Inspector General's report. Page 12.", 'Form FD-302 went to New York.', 'Epstein had a file. I have string.', 'So Walter has a theory.'): assert not P.names(t), (t, P.names(t))
class Desk:
    def __init__(s, root, fail=''): s.root, s.fail, s.said, s.sent = root, fail, [], []
    def record(s, i):
        s.said.append(i)
        if s.fail: return s.fail
        seg = json.load(open(f'{s.root}/content/segments/{i}.json')); json.dump({**seg, 'dur': 30, 'engine': 'test'}, open(f'{s.root}/data/segments/{i}.json', 'w')); open(f'{s.root}/media/{i}.mp3', 'w').close(); return ''
    def publish(s, n): s.sent.append(n)
def go(room, f, d, n=12):
    k = 0
    while P.step(room[0], room[2], d.record, d.publish, f, voice=True) and k < n: k += 1
    return k
def test_a_safe_scene_airs_with_nobody_there(room):
    os.makedirs(f'{room[2]}/media', exist_ok=True); setup(room, title='Forty lamps'); f = Fake(notes=NOTES, title='Forty lamps'); d = Desk(room[2]); go(room, f, d); s = dict(room[0].execute('SELECT * FROM stories').fetchone()); assert (s['status'], s['reviewed_by']) == ('approved', 'Autopilot'), s['problems']
    assert d.said == [s['id']] and d.sent == [f"New scene: {s['id']}"]; r = desk.send(room[0], room[2]); assert s['id'] in [i['id'] for i in r['items']]; o = json.load(open(f'{room[2]}/content/schedule.json'))['order']; assert o.index(s['id']) == o.index('ident') + 1
@pytest.mark.parametrize('line,last,why', [(('W', 'Signed by somebody called Acosta.', 0, 'none'), {}, 'name a person'), (('V', 'The victims deserve better.', 0, 'none'), {}, 'victims'), (('W', 'Somebody lied.', 0, 'none'), {}, 'accuses'), (None, {'points_to_a_person': True, 'reason': 'It hints at the warden.'}, 'warden'), (None, {'goes_beyond': True, 'reason': 'x'}, 'goes beyond')])
def test_anything_risky_is_skipped_and_nothing_waits(room, line, last, why):
    lines = (lambda l: [l('V', 'Forty lamps arrived on June 3.', 1), l(*line)]) if line else (lambda l: [l('V', 'Forty lamps arrived on June 3.', 1), l('W', 'Good lamps.')]); setup(room); f = Fake(notes=NOTES, title='Forty lamps', lines=lines, last=last); d = Desk(room[2]); go(room, f, d)
    s = room[0].execute('SELECT * FROM stories').fetchone(); assert s['status'] in ('skipped', 'blocked') and d.said == [] and d.sent == []; assert s['status'] == 'blocked' or why in s['problems']; assert room[0].execute("SELECT COUNT(*) FROM stories WHERE status='ready'").fetchone()[0] == 0
def test_locked_drawer_keeps_the_page_and_its_neighbours(room):
    i, d = bring(room, pdf(room[3] / 'a.pdf', [A, ['Page two is about chairs and desks'], ['Call 415-555-0134 about the victim'], ['Page four follows it closely'], LOG])); assert d['status'] == 'quarantine'; assert P.drawer(room[0]) == 1 and P.drawer(room[0]) == 0
    assert desk.doc(room[0], i)['status'] == 'review' and [r['n'] for r in room[0].execute('SELECT n FROM pages WHERE doc=? AND withheld=1 ORDER BY n', (i,))] == [2, 3, 4]; f = Fake(); R.read_one(room[0], i, f); t = json.dumps(f.sent); assert 'lamps' in t and 'victim about' not in t and 'chairs' not in t and 'closely' not in t
    j, d = bring(room, pdf(room[3] / 'b.pdf', [['His passport number 5551234 is in the file']])); assert P.drawer(room[0]) == 0 and desk.doc(room[0], j)['status'] == 'quarantine'
def test_a_failed_recording_waits_an_hour_and_the_day_has_a_limit(room, monkeypatch):
    os.makedirs(f'{room[2]}/media', exist_ok=True); setup(room); f = Fake(notes=NOTES, title='Forty lamps'); d = Desk(room[2], 'out of credits'); go(room, f, d); assert len(d.said) == 1 and 'out of credits' in P.STATE['doing'] and d.sent == []; go(room, f, d); assert len(d.said) == 1
    monkeypatch.setenv('REDACTED_NEW_SCENES_A_DAY', '1'); go(room, f, d); assert "Today's writing" in P.STATE['doing'] or len(d.said) == 1
def test_without_a_voice_key_it_reads_but_does_not_write(room):
    setup(room); f = Fake(notes=NOTES); P.step(room[0], room[2], None, None, f, voice=False); assert room[0].execute('SELECT COUNT(*) FROM stories').fetchone()[0] == 0 and 'Reading only' in P.STATE['doing']
def test_old_scenes_make_room(room):
    p = f'{room[2]}/content/schedule.json'; s = json.load(open(p)); s['order'][1:1] = [f'story-{n:04d}' for n in range(1, 22)]; json.dump(s, open(p, 'w')); os.makedirs(f'{room[2]}/media', exist_ok=True); open(f'{room[2]}/media/story-0001.mp3', 'w').close(); assert P.lineup(room[2]) == ['story-0003', 'story-0002', 'story-0001']; assert not os.path.exists(f'{room[2]}/media/story-0001.mp3')
def test_disk_limit_and_tidy(room, monkeypatch):
    monkeypatch.setenv('REDACTED_MAX_GB', '0.000001'); monkeypatch.setattr(collect, '_size', [0, 0]); monkeypatch.setattr(collect, 'ROOM', 0); assert not collect.pull(room[0], room[1]) and 'limit' in collect.STATE['doing']
    c = room[3] / 'cache' / 'voice'; c.mkdir(parents=True); (c / 'old.wav').write_bytes(b'x' * 10); os.utime(c / 'old.wav', (1, 1)); (c / 'new.wav').write_bytes(b'x'); assert collect.tidy(str(room[3]), room[1]) == 10 and (c / 'new.wav').exists()
def test_it_costs_pennies_whatever_the_old_settings_say(monkeypatch):
    monkeypatch.setenv('REDACTED_DAILY_USD', '20'); monkeypatch.delenv('REDACTED_MAX_USD_A_DAY', raising=False); assert R.LIMIT() == .5; assert {R.READER, R.WRITER, R.CHECKER} == {'claude-haiku-5-5'} and R.FINAL == 'claude-sonnet-5-5'
def test_a_script_gets_its_mistakes_back_to_fix(room):
    """The first try names somebody. It's told so before anybody is paid to check it, and the second try airs."""
    os.makedirs(f'{room[2]}/media', exist_ok=True); setup(room); tries = []
    def lines(l): tries.append(1); return [l('V', 'Forty lamps arrived on June 3.', 1), l('W', 'Signed by somebody called Acosta.' if len(tries) == 1 else 'Signed by the night desk.', 0, 'none')]
    f = Fake(notes=NOTES, title='Forty lamps', lines=lines); d = Desk(room[2]); go(room, f, d); s = room[0].execute('SELECT * FROM stories').fetchone(); assert s['status'] == 'approved', s['problems']; assert len(tries) == 2 and len(d.said) == 1
    W = [b for b in f.sent if 'two puppet reporters' in b['system']]; assert 'Acosta' in W[1]['messages'][0]['content'] and 'name a person' in W[1]['messages'][0]['content']; assert sum('knock the claim down' in b['system'] for b in f.sent) == 1; assert [b['model'] for b in f.sent if 'last check' in b['system']] == ['claude-sonnet-5-5']
def test_it_gives_up_after_three_tries(room):
    setup(room); f = Fake(notes=NOTES, lines=lambda l: [l('V', 'Forty lamps arrived on June 3.', 1), l('W', 'Somebody lied.')]); go(room, f, Desk(room[2])); assert sum('two puppet reporters' in b['system'] for b in f.sent) == 3 and room[0].execute('SELECT status FROM stories').fetchone()[0] == 'blocked' and not any('knock the claim down' in b['system'] for b in f.sent)
def test_offices_are_not_people():
    for t in ('The Palm Beach Police Department stamped it.', 'It went to the Airport Branch on Form 1023.', 'Evidence Control signed the Property Receipt.', 'MEMORANDUM FOR THE SUBJECT FILE', 'The Los Angeles Field Office sent Page Two.'): assert not P.names(t), (t, P.names(t))
