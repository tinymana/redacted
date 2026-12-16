"""The collector. Looks for public records by itself and brings in the new ones, day and night.

It only goes where programs are welcome: addresses that are open to everyone, that the site's robots file allows, slowly, one file at a time,
saying who it is. It never answers an age prompt, never gets past a "prove you are human" check, and never uses mirror sites, which can still hold
pages an agency took down to protect survivors. If a site says no, the answer is no, and the dashboard says so."""
import datetime, html, json, os, re, shutil, time, urllib.error, urllib.parse, urllib.request
from . import ingest, store
EVERY = 6 * 3600; ROOM = 20e9; TRIES = 4; MOST = lambda: float(os.environ.get('REDACTED_MAX_GB', '50')) * 1e9
OPEN = ingest.STARTER + [
  ('https://oig.justice.gov/sites/default/files/reports/23-085.pdf', 'Inspector General report on Epstein’s custody at MCC New York', 'Report', '2023-06-27', 'DOJ Office of the Inspector General'),
  ('https://oversight.house.gov/wp-content/uploads/2026/11/A-Review-of-the-Federal-Governments-Mishandling-of-the-Jeffrey-Epstein-and-Ghislaine-Maxwell-Criminal-Investigations_OGR-Maj-Report.pdf', 'House Oversight majority staff report', 'Report', None, 'House Committee on Oversight and Government Reform')]
def open_list(get): return [dict(url=u, title=t, type=k, date=d, source=s) for u, t, k, d, s in OPEN]
def vault(get):
    page = get('https://vault.fbi.gov/jeffrey-epstein'); out = {}
    for h in re.findall(r'href="([^"]+/jeffrey-epstein/[^"#?]+?)(?:/view|/at_download/file)"', page):
        u = urllib.parse.urljoin('https://vault.fbi.gov/', html.unescape(h)); name = urllib.parse.unquote(u.rsplit('/', 1)[1])
        if urllib.parse.urlparse(u).netloc == 'vault.fbi.gov': out[urllib.parse.quote(u, safe=':/%') + '/at_download/file'] = dict(url=urllib.parse.quote(u, safe=':/%') + '/at_download/file', title=f'FBI Vault: {name}', type='FBI file', date=None, source='FBI Vault')
    if not out: raise ValueError('the list of files was not on the page')
    return list(out.values())
def register(get):
    q = urllib.parse.urlencode([('per_page', 100), ('order', 'newest'), ('conditions[term]', '"Epstein Files Transparency Act"'), *(('fields[]', f) for f in ('title', 'pdf_url', 'publication_date', 'type'))])
    return [dict(url=r['pdf_url'], title=f"Federal Register: {r['title']}", type=r['type'], date=r['publication_date'], source='Federal Register') for r in json.loads(get('https://www.federalregister.gov/api/v1/documents.json?' + q))['results'] if r.get('pdf_url')]
def oversight(get):
    """PDFs linked from the committee's own pages that mention Epstein in their address."""
    out = {}
    for p in json.loads(get('https://oversight.house.gov/wp-json/wp/v2/search?search=epstein&per_page=20')):
        u = p.get('url', '')
        if urllib.parse.urlparse(u).netloc != 'oversight.house.gov': continue
        for h in re.findall(r'href="(https://oversight\.house\.gov/wp-content/uploads/[^"]+\.pdf)"', get(u), re.I):
            if re.search(r'epstein|maxwell', h, re.I): out[h] = dict(url=html.unescape(h), title=re.sub(r'[-_]+', ' ', urllib.parse.unquote(h.rsplit('/', 1)[1][:-4]))[:120], type='Committee record', date=None, source='House Committee on Oversight and Government Reform')
    return list(out.values())
PLACES = {'Open records list': open_list, 'FBI Vault': vault, 'Federal Register': register, 'House Oversight Committee': oversight}
STATE = {'doing': 'Starting', 'places': {}}
def size(*paths):
    n = 0
    for p in paths:
        for d, _, F in os.walk(p):
            for f in F:
                try: n += os.path.getsize(os.path.join(d, f))
                except OSError: pass
    return n
_size = [0, 0]
def used(home):
    if time.time() - _size[0] > 120: _size[:] = [time.time(), size(home)]
    return _size[1]
def tidy(root, home, days=14):
    """Clears out what the newsroom made for itself and no longer needs: old voice cache, and leftovers of broken downloads. Never a record, a setting or a file somebody dropped in."""
    n = 0
    for d, _, F in os.walk(os.path.join(root, 'cache')):
        for f in F:
            p = os.path.join(d, f)
            if time.time() - os.path.getmtime(p) > days * 86400: n += os.path.getsize(p); os.remove(p)
    for f in os.listdir(home):
        p = os.path.join(home, f)
        if f.startswith('tmp') and os.path.isdir(p) and time.time() - os.path.getmtime(p) > 86400: n += size(p); shutil.rmtree(p, ignore_errors=True)
    return n
def reader(opener):
    def get(url):
        why = ingest.welcome(url, opener)
        if why: raise PermissionError(why)
        ingest.slow(url)
        with opener(urllib.request.Request(url, headers={'User-Agent': ingest.UA}), timeout=60) as r: return r.read(20_000_000).decode('utf-8', 'replace')
    return get
def look(db, opener=urllib.request.urlopen, places=None):
    """Ask every place what it has. Returns how many new records were found."""
    new = 0
    for name, f in (places or PLACES).items():
        try:
            L = f(reader(opener)); n = 0
            with db:
                for r in L:
                    if ingest.gated(r['url']) or db.execute('SELECT 1 FROM docs WHERE source_url=?', (r['url'],)).fetchone(): continue
                    n += db.execute("INSERT OR IGNORE INTO found(url,title,type,date,source,status,tries,at) VALUES(?,?,?,?,?,'waiting',0,?)", (r['url'], r['title'], r['type'], r['date'], r['source'], store.now())).rowcount
                if n: store.log(db, 'collector', 'found', name, f'{n} new')
            STATE['places'][name] = {'ok': True, 'note': f'{len(L)} records listed', 'at': store.now()}; new += n
        except Exception as e:
            code = getattr(e, 'code', None); STATE['places'][name] = {'ok': False, 'note': 'the site turned the newsroom away' if code in (401, 403, 429) else str(e)[:160], 'at': store.now()}
    return new
def pull(db, home, opener=urllib.request.urlopen):
    """Bring in one waiting record. Returns True if there was one to try."""
    if shutil.disk_usage(home).free < ROOM: STATE['doing'] = 'Stopped: less than 20 GB free on this drive'; return False
    if used(home) > MOST(): STATE['doing'] = f'Stopped: the newsroom has reached its {MOST() / 1e9:g} GB limit'; return False
    r = db.execute("SELECT * FROM found WHERE status='waiting' AND (again IS NULL OR again<?) ORDER BY tries, rowid LIMIT 1", (store.now(),)).fetchone()
    if not r: STATE['doing'] = 'Up to date. Looking again every six hours'; return False
    STATE['doing'] = f"Getting {r['title']}"; i, what = ingest.fetch(db, home, r['url'], r['title'], r['type'], r['date'], r['source'], 'collector', opener=opener); t = r['tries'] + 1
    with db:
        if i: db.execute("UPDATE found SET status='got', doc=?, note=NULL, tries=? WHERE url=?", (i, t, r['url']))
        else:
            again = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=t * t)).isoformat(timespec='seconds')
            db.execute('UPDATE found SET status=?, note=?, tries=?, again=? WHERE url=?', ('refused' if t >= TRIES else 'waiting', what, t, again, r['url']))
    return True
def run(home, on, root='.'):
    db = store.connect(home); last = swept = 0
    while True:
        busy = False
        try:
            if time.time() - swept > 86400: tidy(root, home); swept = time.time()
            if on():
                if time.time() - last > EVERY: STATE['doing'] = 'Looking for new records'; look(db); last = time.time()
                busy = pull(db, home)
            else: STATE['doing'] = 'Paused'
        except Exception as e: STATE['doing'] = f'Something went wrong, trying again shortly: {str(e)[:160]}'
        time.sleep(2 if busy else 15)
