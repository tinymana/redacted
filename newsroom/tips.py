"""The tip line. Asks Epstein Exposed's public API where the paperwork is, then reads that page in our own copy of the official release.

It is a lead, never a source. Nothing they send is stored, shown to Claude or put on air: a lead only moves one of our own records to the
front of the reading line, and a lead we hold no official page for is dropped. Their API page (epsteinexposed.com/api-docs) offers this without
a key at 100 requests an hour. This asks twice an hour, says who it is, and if their firewall says no, it takes no for an answer."""
import json, os, re, time, urllib.error, urllib.parse, urllib.request
from . import collect, store
from .ingest import UA
API = 'https://epsteinexposed.com/api/v2/search'; NAME = 'Epstein Exposed (tip line)'; EVERY = 1800; DAY = 86400
# Paperwork, not people. These are the stories that can air with nobody watching.
TOPICS = ['invoice', 'wire transfer', 'aircraft maintenance', 'property tax', 'construction estimate', 'furniture order', 'catering', 'grocery order', 'computer equipment', 'insurance policy', 'boat repair', 'electric bill', 'shipping receipt',
  'landscaping', 'website design', 'press release', 'permit application', 'fuel receipt', 'storage unit', 'phone bill', 'printer', 'generator', 'real estate listing', 'airport fees', 'calendar', 'office lease', 'bank statement', 'tax return', 'lab equipment', 'menu']
NUMBER = re.compile(r'\b(HOUSE[ _]OVERSIGHT|EFTA)[ _-]?(\d{6,8})(?!\d)', re.I)
def ask(topic, opener=urllib.request.urlopen):
    key = os.environ.get('EPSTEIN_EXPOSED_KEY', '').strip(); h = {'User-Agent': UA, 'Accept': 'application/json', **({'X-API-Key': key} if key else {})}
    with opener(urllib.request.Request(API + '?' + urllib.parse.urlencode({'q': topic, 'type': 'all', 'limit': 25}), headers=h), timeout=40) as r: return json.loads(r.read(4 << 20).decode('utf-8', 'replace'))
def strings(x):
    if isinstance(x, str): yield x
    elif isinstance(x, dict):
        for v in x.values(): yield from strings(v)
    elif isinstance(x, list):
        for v in x: yield from strings(v)
def items(x):
    """Each result in the answer, whatever the lists inside it are called."""
    d = x.get('data') if isinstance(x, dict) else x
    L = [d] if isinstance(d, list) else [v for v in d.values() if isinstance(v, list)] if isinstance(d, dict) else []
    return [i for l in L for i in l if isinstance(i, (dict, str))]
def ours(db, item):
    """The records we hold that this lead points to: by the number stamped on the page, or by eight words in a row."""
    hit = set(); S = [re.sub(r'<[^>]+>', '', s) for s in strings(item)]
    for s in S:
        for a, n in NUMBER.findall(s):
            a = a.upper().replace(' ', '_')
            hit |= {r[0] for r in db.execute('SELECT doc FROM pages WHERE bates=? UNION SELECT id FROM docs WHERE filename LIKE ? ESCAPE ?', (a + n, f'{a}{n}.%'.replace('_', '\\_') if a == 'EFTA' else f'{a}_{n}.%'.replace('_', '\\_'), '\\'))}
    if hit: return hit
    for s in S:
        w = re.findall(r"[A-Za-z0-9]+", s)
        for k in sorted({2, len(w) // 2, max(0, len(w) - 10)}) if len(w) >= 12 else ():
            got = {r[0] for r in db.execute('SELECT p.doc FROM pages_fts JOIN pages p ON p.rowid=pages_fts.rowid WHERE pages_fts MATCH ? LIMIT 4', ('"' + ' '.join(w[k:k + 8]) + '"',))}
            if 0 < len(got) < 4: hit |= got                                             # words on more pages than that are boilerplate
    return hit
def unread(db): return db.execute("SELECT COUNT(*) FROM docs WHERE ai_read IS NULL AND status IN('review','approved')").fetchone()[0]
def look(db, opener=urllib.request.urlopen):
    """One question. Returns how long to wait before the next one."""
    say = lambda ok, note: collect.STATE['places'].__setitem__(NAME, {'ok': ok, 'note': note, 'at': store.now()})
    if unread(db) < 2: say(True, 'Nothing is waiting to be read, so there is nothing to ask about'); return EVERY
    k = int(store.get(db, 'tip', '0')); topic = TOPICS[k % len(TOPICS)]
    try: L = items(ask(topic, opener))
    except urllib.error.HTTPError as e:
        if e.code in (401, 403): say(False, 'They turned the newsroom away, so it will ask again tomorrow. A key from them, in .env as EPSTEIN_EXPOSED_KEY, would let it in'); return DAY
        after = (e.headers or {}).get('Retry-After') or ''; say(False, f'Their site answered {e.code}. Trying again later'); return max(EVERY, int(after) if after.isdigit() else 0)
    except (OSError, ValueError) as e: say(False, f'No answer: {str(e)[:100]}. Trying again later'); return EVERY
    store.put(db, 'tip', k + 1); new = 0
    with db:
        for i in L:
            for d in ours(db, i): new += db.execute("INSERT OR IGNORE INTO tips SELECT id, ?, ? FROM docs WHERE id=? AND ai_read IS NULL AND status IN('review','approved')", (topic, store.now(), d)).rowcount
        if new: store.log(db, 'tip line', 'moved up', '', f'{new} records about "{topic}"')
    n = db.execute('SELECT COUNT(*) FROM tips').fetchone()[0]; say(True, f'Asked about "{topic}": {len(L)} leads, {new} in our own records. {n} moved to the front so far'); return EVERY
def run(home, on):
    db = store.connect(home); time.sleep(90)
    while True:
        try: wait = look(db) if on(db) else 60
        except Exception as e: wait = EVERY; print('tip line:', e, flush=True)
        time.sleep(wait)
