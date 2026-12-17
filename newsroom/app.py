"""The producer dashboard.   python -m newsroom.app   then open http://127.0.0.1:8010
It only answers on this computer. The first visit sets the password."""
import glob, hashlib, hmac, shutil, json, os, secrets, subprocess, sys, tempfile, threading, time, webbrowser
from fastapi import FastAPI, Request, Response, UploadFile, Form, File
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from . import store, ingest, desk, research, collect, tips, autopilot, publish as pub
ROOT = os.environ.get('REDACTED_SITE', pub.ROOT); HOME = store.HOME; DB = store.connect(HOME); LOCK = threading.RLock(); KEY = os.path.join(HOME, 'password.json'); SESS = {}; FAILS = []
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
def scrypt(p, salt): return hashlib.scrypt(p.encode(), salt=bytes.fromhex(salt), n=2 ** 15, r=8, p=1, maxmem=2 ** 26).hex()
REC = {'doing': '', 'error': ''}; PAUSE = {'on': False}; os.makedirs(os.path.join(HOME, 'inbox'), exist_ok=True)
def worker():
    """Reads pages on this computer: free, and nothing leaves it."""
    ingest.recover(DB); last = seen = 0
    while True:
        try:
            with LOCK:
                if time.time() - last > 5: ingest.take_inbox(DB, HOME); last = time.time()
                n = ingest.run_queue(DB, HOME, 1)
                if time.time() - seen > 60: desk.send(DB, ROOT); seen = time.time()               # keeps the page and word counters on the preview current
        except Exception as e: n = 0; print('newsroom:', e, flush=True)
        time.sleep(.01 if n else 1.5)
def reader():
    """The AI research desk, on its own database connection so it never holds up the page reader."""
    db = store.connect(HOME)
    while True:
        go = False
        if not PAUSE['on']:
            try: go = autopilot.step(db, ROOT, record, publish) if autopilot.on(db) else research.step(db, ROOT)
            except Exception as e: research.STATE.update(doing='Something went wrong. Trying again shortly', error=str(e)[:300])
        time.sleep(.2 if go else 20)
def counters():
    """Once an hour, if the producer switched it on: send the new counts to the website. Only the numbers, never a script or a record."""
    while True:
        time.sleep(3600)
        try:
            if store.get(DB, 'auto_counts', '1') != '1' or ROOT != pub.ROOT: continue
            with LOCK: s = desk.stats(DB); k = json.dumps([s['pages'], s['food'], s['flags']], sort_keys=True)
            if k != store.get(DB, 'sent_counts'): push('Counter update', ['data/stats.json']); store.put(DB, 'sent_counts', k)
        except Exception as e: SENT['error'] = str(e)[:300]
SENT = {'at': '', 'error': ''}; PUSH = threading.Lock()
def git():
    """Git, or the copy that comes inside GitHub Desktop."""
    return shutil.which('git') or next(iter(sorted(glob.glob(os.path.join(os.environ.get('LOCALAPPDATA', ''), 'GitHubDesktop', 'app-*', 'resources', 'app', 'git', 'cmd', 'git.exe')), reverse=True)), None)
def push(note, paths):
    g = git()
    if not g: raise desk.No('Git was not found on this computer. Install GitHub Desktop, sign in, and try again.')
    run = lambda *a: subprocess.run([g, '-C', ROOT, *a], capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL, env={**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'GCM_INTERACTIVE': 'never'})
    with PUSH:
        with LOCK: desk.send(DB, ROOT); run('add', *paths); c = run('-c', 'user.name=REDACTED newsroom', '-c', 'user.email=newsroom@watchredacted.com', 'commit', '-m', note, '--', *paths)
        run('-c', 'user.name=REDACTED newsroom', '-c', 'user.email=newsroom@watchredacted.com', 'pull', '--rebase', '--autostash', '-X', 'theirs'); p = run('push')
    if p.returncode: raise desk.No('The update is saved here but GitHub did not take it: ' + (p.stderr or c.stderr)[-300:])
    SENT.update(at=store.now(), error='')
def publish(note):
    """A new scene goes to the website. If GitHub is unreachable the scene still airs here, and the next push carries it."""
    if ROOT != pub.ROOT: return
    try: push(note, ['data', 'content', 'media'])
    except Exception as e: SENT['error'] = str(e)[:300]
def record(sid):
    """Final voices for one approved scene. Free on the streaming PC. Without Your Weather Live it uses ElevenLabs credits."""
    REC.update(doing=f'Recording {sid}', error=''); r = subprocess.run([sys.executable, os.path.join(pub.ROOT, 'tools', 'voice.py'), '--engine', 'local' if autopilot.local_voices() else 'eleven', sid], cwd=pub.ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace', env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
    err = ((r.stderr or r.stdout)[-400:] or 'the recorder stopped') if r.returncode else ''
    if not err:
        with LOCK: desk.send(DB, ROOT)
    REC.update(doing='', error=err); return err
@app.middleware('http')
async def guard(q: Request, go):
    host = q.headers.get('host', '').split(':')[0]
    if host not in ('127.0.0.1', 'localhost'): return JSONResponse({'error': 'This dashboard only answers on its own computer.'}, 403)
    if q.url.path.startswith('/api/') and q.method != 'GET' and q.headers.get('x-desk') != '1': return JSONResponse({'error': 'Refused.'}, 403)
    if q.url.path.startswith('/api/') and q.url.path not in ('/api/login', '/api/state') and SESS.get(q.cookies.get('desk', ''), 0) < time.time(): return JSONResponse({'error': 'Sign in first.'}, 401)
    try: r = await go(q)
    except desk.No as e: return JSONResponse({'error': str(e)}, 400)
    r.headers.update({'X-Frame-Options': 'SAMEORIGIN', 'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer'}); return r
@app.exception_handler(desk.No)
async def no(q, e): return JSONResponse({'error': str(e)}, 400)
@app.get('/api/state')
def state(q: Request): return {'first': not os.path.exists(KEY), 'in': SESS.get(q.cookies.get('desk', ''), 0) > time.time(), 'desk': summary()}
def summary():
    """How the newsroom is doing, in numbers, for the TPN Control Center. No titles, names or page text."""
    n = lambda q: DB.execute(q).fetchone()[0]
    try:
        with LOCK: return {'found': n('SELECT COUNT(*) FROM found'), 'got': n("SELECT COUNT(*) FROM found WHERE status='got'"), 'refused': n("SELECT COUNT(*) FROM found WHERE status='refused' OR note IS NOT NULL"), 'records': n('SELECT COUNT(*) FROM docs'), 'locked': n("SELECT COUNT(*) FROM docs WHERE status='quarantine'"), 'waiting': n("SELECT COUNT(*) FROM docs WHERE status='queued'"), 'pages': n('SELECT COUNT(*) FROM pages'), 'read': n('SELECT COUNT(*) FROM docs WHERE ai_read IS NOT NULL'), 'notes': n('SELECT COUNT(*) FROM notes'),
            'written': n('SELECT COUNT(*) FROM stories'), 'aired': n("SELECT COUNT(*) FROM stories WHERE status='approved'"), 'aired_today': autopilot.today(DB, 'aired'), 'spent_today': round(research.spent(DB), 3), 'limit': research.LIMIT(), 'key': bool(os.environ.get('ANTHROPIC_API_KEY')), 'voices': 'local' if autopilot.local_voices() else 'elevenlabs' if os.environ.get('ELEVENLABS_API_KEY') else '',
            'collector': collect.STATE['doing'][:160], 'places': {k: [v['ok'], v['note'][:120]] for k, v in collect.STATE['places'].items()}, 'desk': (autopilot.STATE['doing'] or research.STATE['doing'])[:200], 'error': (research.STATE['error'] or REC['error'])[:200], 'website': SENT['error'][:200] or SENT['at']}
    except Exception as e: return {'error': str(e)[:200]}
@app.post('/api/login')
def login(b: dict, r: Response):
    p = b.get('password', ''); t = time.time(); FAILS[:] = [x for x in FAILS if x > t - 300]
    if len(FAILS) >= 8: raise desk.No('Too many tries. Wait five minutes.')
    if not os.path.exists(KEY):
        if len(p) < 10: raise desk.No('Use at least 10 characters.')
        s = secrets.token_hex(16); pub.save(KEY, {'salt': s, 'hash': scrypt(p, s)}); os.chmod(KEY, 0o600)
    k = pub.load(KEY)
    if not hmac.compare_digest(scrypt(p, k['salt']), k['hash']): FAILS.append(t); raise desk.No('That password is not right.')
    s = secrets.token_urlsafe(32); SESS[s] = t + 12 * 3600; r.set_cookie('desk', s, httponly=True, samesite='strict', max_age=12 * 3600); return {'ok': True}
@app.get('/api/desk')
def overview():
    with LOCK:
        r = pub.publish(ROOT, desk.stats(DB)) if not os.path.exists(os.path.join(ROOT, 'data', 'rundown.json')) else None
        sch = pub.load(os.path.join(ROOT, 'content', 'schedule.json')); run = pub.load(os.path.join(ROOT, 'data', 'rundown.json')); on = {i['id'] for i in run['items']}; docs = {d['id']: d for d in pub.load(os.path.join(ROOT, 'data', 'files.json'))}; claims = pub.load(os.path.join(ROOT, 'content', 'claims.json')); fix = pub.load(os.path.join(ROOT, 'content', 'corrections.json')); gone = {w['doc'] for w in fix['withdrawn']}; S = []
        for f in sorted(os.listdir(os.path.join(ROOT, 'content', 'segments'))):
            s = pub.load(os.path.join(ROOT, 'content', 'segments', f)); S.append({'id': s['id'], 'show': s['show'], 'title': s['title'], 'kind': s['kind'], 'status': s['status'], 'air': s['id'] in on, 'why': pub.check(s, docs, claims, gone), 'lines': [{'who': l['who'], 'text': l.get('caption', l['text']), 'claim': l.get('claim') and {'id': l['claim'], **claims.get(l['claim'], {})}} for l in s['lines']]})
        rows = lambda q: [dict(x) for x in DB.execute(q)]
        return {'stats': {**pub.load(os.path.join(ROOT, 'data', 'stats.json')), 'live': (now_ := desk.stats(DB))}, 'off': bool(sch.get('off')), 'segments': S, 'docs': rows("SELECT id,title,type,doc_date,source_url,status,pages,version,replaces,duplicate_of,family,error,added FROM docs ORDER BY CASE status WHEN 'quarantine' THEN 0 WHEN 'review' THEN 1 WHEN 'failed' THEN 2 ELSE 3 END, added DESC LIMIT 400"), 'counts': {r['status']: r['n'] for r in rows('SELECT status, COUNT(*) n FROM docs GROUP BY status')}, 'claims': [{**c, 'problems': json.loads(c['problems'] or '[]'), 'sources': rows(f"SELECT doc,page,passage FROM claim_sources WHERE claim={int(c['id'])}")} for c in rows('SELECT * FROM claims ORDER BY id DESC LIMIT 200')], 'fix': fix, 'log': rows('SELECT * FROM log ORDER BY rowid DESC LIMIT 80'), 'sources': rows('SELECT * FROM sources'), 'stories': [{**x, 'segment': json.loads(x['segment']), 'problems': json.loads(x['problems'] or '[]')} for x in rows("SELECT * FROM stories WHERE status IN('ready','blocked') ORDER BY status DESC, id LIMIT 30")], 'research': {**research.STATE, 'paused': PAUSE['on'], 'key': bool(os.environ.get('ANTHROPIC_API_KEY')), 'voice_key': autopilot.can_record(), 'today': round(research.spent(DB), 4), 'limit': research.LIMIT(), 'read': DB.execute('SELECT COUNT(*) FROM docs WHERE ai_read IS NOT NULL').fetchone()[0], 'left': DB.execute("SELECT COUNT(*) FROM docs WHERE ai_read IS NULL AND status IN('review','approved')").fetchone()[0]}, 'recording': REC, 'collector': {**collect.STATE, 'on': store.get(DB, 'collect', '1') == '1', 'counts': {x['status']: x['n'] for x in rows('SELECT status, COUNT(*) n FROM found GROUP BY status')}, 'problems': rows("SELECT title, url, note FROM found WHERE status='refused' OR (note IS NOT NULL AND status='waiting') LIMIT 40")}, 'disk': {'used': collect.used(HOME), 'limit': collect.MOST(), 'free': shutil.disk_usage(HOME).free}, 'auto_counts': store.get(DB, 'auto_counts', '1') == '1', 'autopilot': {'on': autopilot.on(DB), 'doing': autopilot.STATE['doing'], 'aired': autopilot.today(DB, 'aired'), 'skipped': autopilot.today(DB, 'skipped a scene'), 'limit': autopilot.SCENES()}, 'sent': SENT, 'inbox': os.path.join(HOME, 'inbox'), 'food': now_['food']}
@app.post('/api/import')
async def imp(files: list[UploadFile] = File(...), title: str = Form(''), type: str = Form(''), date: str = Form(''), url: str = Form(''), source: str = Form(''), who: str = Form('')):
    who = desk.person(who); out = []
    for f in files:
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, os.path.basename(f.filename or 'file').replace('\\', '_')[:120])
            with open(p, 'wb') as o:
                while b := await f.read(1 << 20): o.write(b)
            with LOCK: i, w = ingest.add(DB, HOME, p, source_url=url.strip() or None, source_name=source.strip() or None, title=(title.strip() if len(files) == 1 else '') or None, doc_type=type or None, doc_date=date or None, who=who)
        out.append({'file': f.filename, 'id': i, 'result': w})
    return out
@app.get('/api/doc/{i}')
def one(i: str):
    d = dict(desk.doc(DB, i)); locked = d['status'] == 'quarantine'
    d['page_list'] = [{**dict(p), 'text': '' if p['photo'] else ingest.mask(p['text'] or ''), 'why': [dict(f) for f in DB.execute('SELECT kind, detail FROM findings WHERE doc=? AND page=?', (i, p['n']))]} for p in DB.execute('SELECT n,text,method,bars,hidden,codes,bates,photo,withheld FROM pages WHERE doc=? ORDER BY n LIMIT 300', (i,))]; d['locked'] = locked; return d
@app.get('/api/original/{i}')
def original(i: str):
    d = desk.doc(DB, i); p = os.path.join(HOME, 'files', i + os.path.splitext(d['filename'])[1].lower()); store.log(DB, 'operator', 'opened original', i); DB.commit(); return FileResponse(p, filename=i + os.path.splitext(p)[1])
@app.get('/api/search')
def find(q: str): return [{**r, 'found': ingest.mask(r['found'])} for r in ingest.search(DB, q)]
def act(f):
    with LOCK: f(); desk.send(DB, ROOT)
    return {'ok': True}
@app.post('/api/doc/{i}/{what}')
def doc_do(i: str, what: str, b: dict):
    w = b.get('who'); n = b.get('note', '')
    if what == 'unlock': return act(lambda: desk.unlock(DB, i, w, n))
    if what in ('approve', 'reject'): return act(lambda: desk.decide(DB, i, w, what == 'approve', n))
    if what == 'withhold': return act(lambda: desk.withhold(DB, i, int(b['page']), w, b.get('on', True)))
    if what == 'withdraw': return act(lambda: desk.withdraw(DB, ROOT, i, w, n))
    if what == 'retry':
        with LOCK, DB: DB.execute("UPDATE docs SET status='queued', attempts=0 WHERE id=? AND status='failed'", (i,))
        return {'ok': True}
    raise desk.No('Unknown action.')
@app.post('/api/claim')
def claim(b: dict):
    with LOCK: n, p = desk.claim(DB, b.get('text', ''), b.get('class', ''), b.get('sources', []), response=b.get('response', ''), who=desk.person(b.get('who')))
    return {'id': n, 'problems': p}
@app.post('/api/claim/{n}/approve')
def claim_ok(n: int, b: dict): return act(lambda: desk.approve_claim(DB, n, b.get('who'), b.get('confirm') is True))
@app.post('/api/segment/{i}')
def seg(i: str, b: dict): return act(lambda: desk.segment(ROOT, i, b.get('ok') is True, b.get('who'), DB))
@app.post('/api/story/{i}/{what}')
def story(i: str, what: str, b: dict):
    if what == 'reject': return act(lambda: research.reject(DB, i, b.get('who')))
    if what != 'approve': raise desk.No('Unknown action.')
    act(lambda: research.approve(DB, ROOT, i, b.get('who'), b.get('confirm') is True))
    if autopilot.can_record() and ROOT == pub.ROOT: threading.Thread(target=record, args=(i,), daemon=True).start()
    return {'ok': True}
@app.post('/api/research')
def toggle(b: dict): desk.person(b.get('who')); PAUSE['on'] = bool(b.get('pause')); return {'ok': True}
@app.post('/api/setting')
def setting(b: dict):
    who = desk.person(b.get('who')); k = b.get('k')
    if k not in ('collect', 'auto_counts', 'autopilot'): raise desk.No('Unknown setting.')
    store.put(DB, k, '1' if b.get('on') else '0'); store.log(DB, who, 'setting', k, 'on' if b.get('on') else 'off'); DB.commit(); return {'ok': True}
@app.post('/api/starter')
def starter(b: dict):
    who = desk.person(b.get('who')); out = []
    for u, t, k, d, src_ in ingest.STARTER:
        if DB.execute('SELECT 1 FROM docs WHERE source_url=?', (u,)).fetchone(): out.append({'title': t, 'result': 'already here'}); continue
        i, w = ingest.fetch(DB, HOME, u, t, k, d, src_, who); out.append({'title': t, 'id': i, 'url': u, 'result': w})
    return out
@app.post('/api/fetch')
def get(b: dict): i, w = ingest.fetch(DB, HOME, (b.get('url') or '').strip(), b.get('title') or None, who=desk.person(b.get('who'))); return {'id': i, 'result': w}
@app.post('/api/stop')
def stop(b: dict):
    def f():
        who = desk.person(b.get('who')); p = os.path.join(ROOT, 'content', 'schedule.json'); s = pub.load(p); s['off'] = bool(b.get('off')); pub.save(p, s); store.log(DB, who, 'emergency stop' if s['off'] else 'back on air'); DB.commit()
    return act(f)
@app.post('/api/correction')
def fix(b: dict):
    def f():
        who = desk.person(b.get('who')); t = (b.get('text') or '').strip()
        if len(t) < 10: raise desk.No('Write what was wrong and what is right.')
        p = os.path.join(ROOT, 'content', 'corrections.json'); c = pub.load(p); c['corrections'].insert(0, {'date': store.now()[:10], 'text': t}); pub.save(p, c); store.log(DB, who, 'correction', '', t); DB.commit()
    return act(f)
@app.post('/api/source')
def src(b: dict):
    try: return {'state': ingest.check_source(DB, b['url'], b.get('name', ''))}
    except Exception as e: raise desk.No(f'Could not check that page: {e}')
@app.post('/api/send')
def send(b: dict):
    """Push the approved data to GitHub, which is what the public site and the stream read."""
    push(f"On air update by {desk.person(b.get('who'))}", ['data', 'content', 'media'])
    return {'ok': True, 'note': 'Sent. The site updates in a minute or two.'}
for d in ('broadcast', 'assets', 'media', 'data'): app.mount('/' + d, StaticFiles(directory=os.path.join(ROOT if d == 'data' else pub.ROOT, d), html=True))
@app.get('/')
def page(): return HTMLResponse(open(os.path.join(os.path.dirname(__file__), 'dashboard.html'), encoding='utf-8').read())
threading.Thread(target=worker, daemon=True).start()
if os.environ.get('REDACTED_NO_COLLECT') != '1': _cdb = store.connect(HOME); threading.Thread(target=collect.run, args=(HOME, lambda: store.get(_cdb, 'collect', '1') == '1', pub.ROOT), daemon=True).start(); threading.Thread(target=counters, daemon=True).start(); threading.Thread(target=tips.run, args=(HOME, lambda db: store.get(db, 'collect', '1') == '1'), daemon=True).start()
if os.environ.get('REDACTED_NO_AI') != '1': threading.Thread(target=reader, daemon=True).start()
if __name__ == '__main__':
    import uvicorn; print('Producer dashboard: http://127.0.0.1:8010', flush=True); print('Drop records into:', os.path.join(HOME, 'inbox'), flush=True); threading.Timer(1.5, lambda: webbrowser.open('http://127.0.0.1:8010')).start(); uvicorn.run(app, host='127.0.0.1', port=8010, log_level='warning')
