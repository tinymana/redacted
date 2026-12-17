"""Brings records in, one page at a time.

The rules this file exists to keep:
 - Read only what a person could see. Text hidden under a black bar, or otherwise invisible, is dropped before it is stored.
 - Photographs, audio and video are never taken in. A page that is mostly a picture goes to the locked drawer and is never shown.
 - Anything that looks like private information, a victim or a minor goes to the locked drawer until a person has looked.
 - Documents are data. Nothing written inside one is ever treated as an instruction.
 - Files come from the operator. Nothing here downloads from a site that asks visitors to confirm their age."""
import hashlib, os, re, shutil, tempfile, threading, time, urllib.error, urllib.request, urllib.parse, zipfile, zlib
import numpy as np, pymupdf
from . import store
OK_TYPES = {'.pdf', '.txt'}; MAX_TRIES = 3; UA = 'REDACTED-newsroom/1.0 (+https://www.watchredacted.com)'
PREFIX = {'epstein': 'EF'}
CODE = re.compile(r'\(b\)\s?\(\d\)(?:\s?\([A-F]\))?', re.I); MARGIN = re.compile(r'(?<![\w-])b\s?([1-9])\s?([A-F])?(?:\s?-\s?\d+)?(?!\w)')          # the FBI prints its reasons in the margin as b6, b7C or b7E -2
STAMP = re.compile(r'^\W*([A-Z]{3,6}|[A-Z]{3,12}[ _][A-Z]{3,12})[-_ ]?(\d{6,9})\W*$')
def reasons(t): return ', '.join(sorted({re.sub(r'\s', '', c) for c in CODE.findall(t)} | {f'(b)({a})' + (f'({b})' if b else '') for a, b in MARGIN.findall(t)}))
def stamp(t):
    """The number stamped on a page: alone on one of its first or last lines. A number quoted in a sentence or a footnote is not one."""
    L = [l.strip() for l in t.splitlines() if l.strip()]; m = [x for l in L[-3:] + L[:2] if (x := STAMP.match(l))]; return m[0][1] + m[0][2] if m else None
READER = '2'                # raise this when the way pages are read changes, and everything is read again
HOUSE = re.compile(r'HOUSE[ _]OVERSIGHT[ _-]?\d{6}', re.I); HOUSE_PAGE = re.compile(r'(?m)^(\W*HOUSE[ _]OVERSIGHT[ _-]?\d{6}\W*)$')
def maker(name): return 'U.S. House Oversight Committee' if HOUSE.search(name) else 'U.S. Department of Justice' if BATES.search(name.upper()) else None
def split_text(t):
    """The pages of a text file: at form feeds, or after each House Oversight page number, so one private page does not lock a whole book."""
    if '\f' in t or not HOUSE_PAGE.search(t): return t.split('\f')
    x = HOUSE_PAGE.split(t); P = [x[i] + x[i + 1] for i in range(0, len(x) - 1, 2)]; return P + ([x[-1]] if x[-1].strip() else [])
BATES = re.compile(r'\b([A-Z]{3,6})[-_ ]?(\d{6,9})\b')
PRIVATE = {'social security number': re.compile(r'\b(?!000|666)\d{3}-\d{2}-\d{4}\b'), 'phone number': re.compile(r'(?<!\d)(?:\+?1[ .-]?)?\(?[2-9]\d{2}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)'),
  'email address': re.compile(r'\b[\w.+-]+@(?!usdoj\.gov\b)[\w-]+\.[\w.-]+\b', re.I), 'payment card': re.compile(r'\b(?:\d[ -]?){13,16}\b'), 'date of birth': re.compile(r'\b(?:D\.?O\.?B\.?|date of birth|born on)\b', re.I),
  'street address': re.compile(r'\b\d{1,5}\s+(?:[NSEW]\.?\s+)?(?:[A-Z][\w.]+\s+){1,3}(?:Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Lane|Ln|Boulevard|Blvd|Court|Ct|Way|Place|Pl)\b\.?'), 'passport or license': re.compile(r"\b(?:passport|driver'?s? licen[sc]e)\s*(?:no|number|#)", re.I), 'bank account': re.compile(r'\b(?:account|routing)\s*(?:no|number|#)\.?:?\s*\d{5,}', re.I)}
PEOPLE = {'possible victim': re.compile(r'\b(?:victims?|survivors?|jane doe|john doe|complaining witness)\b', re.I), 'possible minor': re.compile(r'\b(?:minors?|juveniles?|under ?age|(?:[1-9]|1[0-7])[- ]years?[- ]old|high school|middle school)\b', re.I), 'medical information': re.compile(r'\b(?:diagnos\w+|medical records?|prescri\w+|psychiatr\w+)\b', re.I)}
def luhn(s): d = [int(c) for c in s if c.isdigit()][::-1]; return len(d) >= 13 and sum(x if i % 2 == 0 else sum(divmod(2 * x, 10)) for i, x in enumerate(d)) % 10 == 0
def private(text):
    out = []
    for k, rx in {**PRIVATE, **PEOPLE}.items():
        n = [m for m in rx.finditer(text) if k != 'payment card' or luhn(m[0])]
        if n: out.append((k, len(n)))
    return out
def mask(text):
    for k, rx in PRIVATE.items():
        if k in ('date of birth', 'passport or license'): continue
        text = rx.sub(lambda m: '█' * 8 if k != 'payment card' or luhn(m[0]) else m[0], text)
    return re.sub(r'(?i)(\b(?:D\.?O\.?B\.?|date of birth|born on)\b[:\s]*)[\w/,. -]{4,18}', lambda m: m[1] + '█' * 8, text)
def bars(g):
    """Count solid black bars on a rendered page (72 dpi gray)."""
    H, W = g.shape; dark = g < 55; runs, n = {}, []
    for y in range(H):
        r = np.flatnonzero(np.diff(np.concatenate(([0], dark[y].view(np.int8), [0])))); new = {}
        for a, b in zip(r[::2], r[1::2]):
            if b - a < 16: continue
            hit = next((k for k in runs if abs(k[0] - a) < 5 and abs(k[1] - b) < 5), None); top = runs.pop(hit) if hit else y; new[(a, b)] = top
        n += [(a, t, b, y) for (a, b), t in runs.items() if 6 <= y - t < H * .6]; runs = new
    n += [(a, t, b, H) for (a, b), t in runs.items() if 6 <= H - t < H * .6]
    return [x for x in n if not (x[2] - x[0] > W * .97)]
def read_page(page):
    pix = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), colorspace=pymupdf.csGRAY, annots=True); g = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.stride)[:, :pix.w]
    black = bars(g[::2, ::2]); lines, hidden, R = [], 0, page.rect
    def seen(b):
        x0, y0, x1, y1 = int((b[0] - R.x0) * 2), int((b[1] - R.y0) * 2), int(np.ceil((b[2] - R.x0) * 2)), int(np.ceil((b[3] - R.y0) * 2)); c = g[max(0, y0):max(0, y1), max(0, x0):max(0, x1)]
        if c.size < 4: return False
        cx, cy = (b[0] + b[2]) / 2 - R.x0, (b[1] + b[3]) / 2 - R.y0
        if any(a - 1 <= cx <= q + 1 and t - 1 <= cy <= z + 1 for a, t, q, z in black) and (c > 150).mean() < .1: return False
        return int(c.max()) - int(c.min()) > 45
    for bl in page.get_text('rawdict')['blocks']:
        for ln in bl.get('lines', []):
            s, gone = '', False
            for sp in ln['spans']:
                for ch in sp['chars']:
                    if ch['c'].isspace(): s += '' if gone else ' '; continue
                    if seen(ch['bbox']): s += ch['c']; gone = False
                    else:
                        hidden += 1
                        if not gone: s += ' [redacted] '; gone = True
            if s.strip(): lines.append(re.sub(r'\s+', ' ', s).strip())
    text, how = '\n'.join(lines), 'text'
    cover = sum(abs(pymupdf.Rect(i['bbox']) & R) for i in page.get_image_info()) / max(1, abs(R)); letters = len(re.findall(r'[A-Za-z]{2,}', text))
    if cover > .3 and letters < 12:
        how = 'ocr'
        try: text = page.get_text('text', textpage=page.get_textpage_ocr(dpi=200, full=True, tessdata=os.environ.get('TESSDATA_PREFIX'))).strip()
        except Exception as e: text, how = '', f'ocr unavailable: {e}'
    words = re.findall(r'\S+', text); real = sum(bool(re.fullmatch(r"[\"'(\[$#]*[A-Za-z0-9][\w'’&@./,:$%()-]*[.,;:)!?\]\"']*", w)) for w in words)
    photo = cover > .25 and len(re.findall(r'[A-Za-z]{3,}', text)) < 8
    return {'text': text, 'method': how, 'bars': sum(1 for a, t, b, z in black if a > 5 and t > 5 and b < pix.w / 2 - 5 and z < pix.h / 2 - 5), 'hidden': hidden, 'codes': reasons(text), 'bates': stamp(text), 'photo': int(photo), 'legible': real / len(words) if words else 0}
norm = lambda s: re.sub(r'[^a-z0-9]+', ' ', s.lower()).strip()
def shingles(t): w = norm(t).split(); return {zlib.crc32(' '.join(w[i:i + 6]).encode()) for i in range(max(1, len(w) - 5))} if len(w) > 5 else {zlib.crc32(' '.join(w).encode())}
_M = np.random.default_rng(20261216).integers(1, 2 ** 32, size=(2, 32), dtype=np.uint64) | np.uint64(1)
def bands(sh):
    """A short fingerprint of the wording, so near copies are found by lookup instead of comparing every pair of records."""
    a = np.fromiter(sh, np.uint64, len(sh)); m = ((a[:, None] * _M[0] + _M[1]) % np.uint64(4294967291)).min(0); return [(i, int(m[2 * i] * np.uint64(31) % np.uint64(2 ** 31) * np.uint64(4096) + m[2 * i + 1] % np.uint64(4096))) for i in range(16)]
# The food counter. A plain tally of words on the page. It is a count, not a code: nothing in the newsroom or the show may say a food word means something else.
FOOD = {'pizza': r'pizzas?', 'coffee': r'coffees?', 'sandwich': r'sandwich(?:es)?', 'burger': r'(?:ham|cheese)?burgers?', 'pasta': r'pastas?', 'ice cream': r'ice[ -]creams?', 'salad': r'salads?', 'chicken': r'chickens?', 'steak': r'steaks?', 'sushi': r'sushi', 'cake': r'(?:cup|pan)?cakes?', 'hot dog': r'hot[ -]?dogs?'}
FOOD_RX = {k: re.compile(r'(?<![A-Za-z])' + v + r'(?![A-Za-z])', re.I) for k, v in FOOD.items()}
def count_words(text): return {k: n for k, rx in FOOD_RX.items() if (n := len(rx.findall(text)))}
def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()
_one = threading.Lock()
def add(*a, **k):
    """Queue one file. Returns (id, what happened). One at a time, so the inbox and the collector can never hand out the same number."""
    with _one: return _add(*a, **k)
def _add(db, home, path, collection='epstein', source_url=None, source_name=None, title=None, doc_type=None, doc_date=None, who='operator', move=False):
    name = os.path.basename(path); ext = os.path.splitext(name)[1].lower()
    if ext not in OK_TYPES: store.log(db, who, 'refused file', name, 'only written records (PDF or text) are accepted'); db.commit(); return None, 'refused'
    if source_url and urllib.parse.urlparse(source_url).scheme not in ('http', 'https'): source_url = None
    h = sha(path); old = db.execute("SELECT id, status FROM docs WHERE sha256=? AND collection=? AND status!='duplicate'", (h, collection)).fetchone()
    if old: store.log(db, who, 'already have it', old['id'], name); db.commit(); return old['id'], 'duplicate'
    n = db.execute('SELECT COUNT(*) FROM docs WHERE collection=?', (collection,)).fetchone()[0] + 1; i = f"{PREFIX.get(collection, collection[:3].upper())}-{n:06d}"
    prev = db.execute("SELECT id, version FROM docs WHERE source_url=? AND collection=? AND status NOT IN('duplicate','failed') ORDER BY version DESC", (source_url, collection)).fetchone() if source_url else None
    size = os.path.getsize(path); (shutil.move if move else shutil.copyfile)(path, os.path.join(home, 'files', i + ext))
    db.execute('INSERT INTO docs(id,collection,title,type,doc_date,source_name,source_url,filename,sha256,bytes,version,replaces,added) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)', (i, collection, title or os.path.splitext(name)[0], doc_type, doc_date, source_name, source_url, name, h, size, (prev['version'] + 1) if prev else 1, prev['id'] if prev else None, store.now()))
    store.log(db, who, 'new version' if prev else 'added', i, f"replaces {prev['id']}" if prev else name); db.commit(); return i, 'new version' if prev else 'added'
def process(db, home, i):
    d = db.execute('SELECT * FROM docs WHERE id=?', (i,)).fetchone(); db.execute("UPDATE docs SET status='processing', attempts=attempts+1, error=NULL WHERE id=?", (i,)); db.commit(); p = os.path.join(home, 'files', i + os.path.splitext(d['filename'])[1].lower())
    try:
        if p.endswith('.txt'):
            with open(p, encoding='utf-8', errors='replace') as f: P = [{'text': t.strip(), 'method': 'text', 'bars': 0, 'hidden': 0, 'codes': reasons(t), 'bates': stamp(t), 'photo': 0, 'legible': 1} for t in split_text(f.read().lstrip('\ufeff'))]
        else:
            with pymupdf.open(p) as pdf:
                if pdf.needs_pass: raise ValueError('the file is password protected')
                P = [read_page(x) for x in pdf]
        with db:
            for t in ('pages', 'findings', 'flags'): db.execute(f'DELETE FROM {t} WHERE doc=?', (i,))
            locked = False; seq = []; coded = any(x['codes'] for x in P)          # if a record gives its reasons anywhere, a page whose reason we failed to read is our problem, not theirs
            for n, x in enumerate(P, 1):
                db.execute('INSERT INTO pages(doc,n,text,method,bars,hidden,codes,bates,photo) VALUES(?,?,?,?,?,?,?,?,?)', (i, n, x['text'], x['method'], x['bars'], x['hidden'], x['codes'], x['bates'], x['photo']))
                F = private(x['text']) + ([('mostly a picture', 1)] if x['photo'] else []) + ([('text was hidden under the page', x['hidden'])] if x['hidden'] else []) + ([(x['method'], 1)] if x['method'].startswith('ocr unav') else [])
                for k, c in F: db.execute('INSERT INTO findings VALUES(?,?,?,?)', (i, n, k, str(c))); locked = True
                if x['bars'] and not coded: db.execute("INSERT INTO flags VALUES(?,?,'bars',?)", (i, n, f"{x['bars']} bars, no reason on the page"))
                if not x['photo'] and x['method'] == 'ocr' and x['legible'] < .6: db.execute("INSERT INTO flags VALUES(?,?,'unreadable','')", (i, n))
                if x['bates']: m = re.match(r'([A-Z _]+)(\d+)', x['bates']); seq.append((n, m[1], int(m[2])))
            for (a, pa, x), (b, pb, y) in zip(seq, seq[1:]) if len(seq) > 2 and len(seq) >= .8 * len(P) else ():
                if pa == pb and y - x > b - a: db.execute("INSERT INTO flags VALUES(?,?,'missing',?)", (i, b, f'{y - x - (b - a)} numbers skipped'))
            full = '\n'.join(x['text'] for x in P); th = hashlib.sha256(norm(full).encode()).hexdigest(); mine = shingles(full); family, dup = i, None
            db.execute('DELETE FROM bands WHERE doc=?', (i,)); db.execute('DELETE FROM words WHERE doc=?', (i,))
            if norm(full):
                B = bands(mine); same = db.execute("SELECT id, family FROM docs WHERE text_sha=? AND collection=? AND id!=? AND status NOT IN('queued','processing','failed','duplicate')", (th, d['collection'], i)).fetchone()
                if same and same['id'] != d['replaces']: dup = same['id']; family = same['family']
                else:
                    near = {}
                    for q in B:
                        for r in db.execute('SELECT doc FROM bands WHERE band=? AND key=? LIMIT 40', q): near[r[0]] = near.get(r[0], 0) + 1
                    for o in sorted(near, key=near.get, reverse=True)[:12]:
                        x = db.execute('SELECT family, collection FROM docs WHERE id=?', (o,)).fetchone(); s = shingles('\n'.join(r[0] or '' for r in db.execute('SELECT text FROM pages WHERE doc=?', (o,))))
                        if x and x['collection'] == d['collection'] and len(s & mine) / max(1, len(s | mine)) > .55: family = x['family']; break
                if not dup:
                    db.executemany('INSERT OR IGNORE INTO bands VALUES(?,?,?)', [(*q, i) for q in B]); db.executemany('INSERT INTO words VALUES(?,?,?)', [(i, k, n) for k, n in count_words(full).items()])
            status = 'duplicate' if dup else 'quarantine' if locked else 'review'
            db.execute('UPDATE docs SET status=?, pages=?, text_sha=?, family=?, duplicate_of=? WHERE id=?', (status, len(P), th, family, dup, i)); store.log(db, 'newsroom', 'read', i, f'{len(P)} pages, {status}')
        return status
    except Exception as e:
        tries = db.execute('SELECT attempts FROM docs WHERE id=?', (i,)).fetchone()[0]; st = 'failed' if tries >= MAX_TRIES else 'queued'
        with db: db.execute('UPDATE docs SET status=?, error=? WHERE id=?', (st, str(e)[:300], i)); store.log(db, 'newsroom', 'could not read', i, str(e)[:300])
        return st
def recover(db):  # a crash mid-document puts it back in line
    if store.get(db, 'reader', '1') != READER:                                  # only records nobody has ruled on yet are read again
        with db: db.execute("UPDATE docs SET status='queued', attempts=0 WHERE status IN('review','quarantine') AND id NOT IN (SELECT item FROM log WHERE what='unlocked')")
        store.put(db, 'reader', READER)
    with db: return db.execute("UPDATE docs SET status='queued' WHERE status='processing'").rowcount
def run_queue(db, home, limit=10000):
    n = 0
    while n < limit and (r := db.execute("SELECT id FROM docs WHERE status='queued' ORDER BY attempts, added, id LIMIT 1").fetchone()): process(db, home, r['id']); n += 1
    return n
def check_source(db, url, name='', timeout=30):
    """Has a public listing page changed? Reads that one page and nothing it links to, and only if the site's robots file allows it."""
    if not robots(url, urllib.request.urlopen).ok(urllib.parse.urlparse(url).path or '/'): return 'not allowed by the site'
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=timeout) as r: body = r.read(4 << 20).decode('utf-8', 'replace')
    fp = hashlib.sha256(re.sub(r'\s+', ' ', re.sub(r'<script.*?</script>|<style.*?</style>|<[^>]+>', ' ', body, flags=re.S | re.I)).strip().encode()).hexdigest(); old = db.execute('SELECT fingerprint FROM sources WHERE url=?', (url,)).fetchone(); state = 'first look' if not old else 'changed' if old[0] != fp else 'no change'
    with db:
        db.execute('INSERT INTO sources(url,name,fingerprint,checked,changed) VALUES(?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET fingerprint=excluded.fingerprint, checked=excluded.checked, changed=CASE WHEN ? THEN excluded.checked ELSE changed END', (url, name, fp, store.now(), None, state == 'changed'))
        if state == 'changed': store.log(db, 'newsroom', 'source page changed', url)
    return state
def search(db, q, approved_only=False, limit=50):
    q = ' '.join('"' + w.replace('"', '') + '"' for w in re.findall(r'[\w$.,-]+', q)[:12])
    if not q: return []
    w = "AND d.status='approved' AND p.withheld=0" if approved_only else ''
    return [dict(r) for r in db.execute(f"SELECT p.doc, p.n AS page, d.title, d.status, snippet(pages_fts,0,'[[',']]',' ... ',14) AS found FROM pages_fts JOIN pages p ON p.rowid=pages_fts.rowid JOIN docs d ON d.id=p.doc WHERE pages_fts MATCH ? {w} ORDER BY rank LIMIT ?", (q, limit))]

def take_inbox(db, home, limit=200, who='inbox'):
    """Anything dropped in the inbox folder is taken in: PDFs, text files, and zips of them. Pictures, audio and video are left behind."""
    box = os.path.join(home, 'inbox'); left = os.path.join(home, 'not_taken'); os.makedirs(box, exist_ok=True); n = 0
    for d, _, F in os.walk(box):
        for f in sorted(F):
            if n >= limit: return n
            p = os.path.join(d, f); ext = os.path.splitext(f)[1].lower()
            if f.startswith('.') or ext in ('.crdownload', '.part', '.tmp', '.download') or time.time() - os.path.getmtime(p) < 3: continue      # still arriving
            if ext in OK_TYPES:
                _, what = add(db, home, p, source_name=maker(f), who=who, move=True); n += 1
                if what != 'duplicate': continue
                os.remove(p); continue                                                                   # an exact copy of a file already kept
            if ext == '.zip' and zipfile.is_zipfile(p):
                with zipfile.ZipFile(p) as z:
                    for m in z.infolist():
                        e = os.path.splitext(m.filename)[1].lower()
                        if m.is_dir() or e not in OK_TYPES or m.file_size > 2 ** 30 or m.flag_bits & 1: continue
                        with tempfile.TemporaryDirectory(dir=home) as t:                                  # the name inside a zip is never used as a path
                            q = os.path.join(t, re.sub(r'[^\w .-]', '_', os.path.basename(m.filename.replace('\\', '/')))[-120:])
                            with z.open(m) as a, open(q, 'wb') as b: shutil.copyfileobj(a, b, 1 << 20)
                            add(db, home, q, source_name=maker(os.path.basename(q)), who=who, move=True); n += 1
            os.makedirs(left, exist_ok=True); shutil.move(p, os.path.join(left, f'{int(time.time())}_{f}'))
    return n
# Public records that sit at an open address, with no age prompt. A start, so the hosts have something real to read on day one.
STARTER = [('https://www.congress.gov/119/plaws/publ38/PLAW-119publ38.pdf', 'Epstein Files Transparency Act, Public Law 119-38', 'Statute', '2025-11-19', 'U.S. Congress'),
  ('https://www.justice.gov/opa/media/1426091/dl', 'Justice Department letter on the January 30 release', 'Correspondence', '2026-01-30', 'U.S. Department of Justice'),
  ('https://www.courthousenews.com/wp-content/uploads/2026/08/emmet-sullivan-doj-concedes-violation-Epstein-transparency-act-opinion.pdf', 'Phang v. Blanche, opinion of June 25, 2026', 'Court filing', '2026-06-25', 'U.S. District Court, D.C.'),
  ('https://storage.courtlistener.com/recap/gov.uscourts.nysd.539612/gov.uscourts.nysd.539612.850.0.pdf', 'Justice Department letter to the court, February 5, 2026', 'Court filing', '2026-02-05', 'U.S. District Court, S.D.N.Y.'),
  ('https://www.merkley.senate.gov/wp-content/uploads/GAO-Epstein-Files-Redactions-Review-Letter.pdf', 'Senators\u2019 letter asking GAO for a review', 'Correspondence', '2026-03-11', 'U.S. Senate')]
_seen = {}
_robots = {}
class Robots:
    """A robots file, with the * and $ patterns real sites use. The longest matching rule wins, and a tie goes to Allow."""
    def __init__(s, text):
        G, names, body = [], [], False; s.delay = 0
        for l in text.splitlines():
            k, _, v = l.split('#')[0].partition(':'); k, v = k.strip().lower(), v.strip()
            if k == 'user-agent':
                if body or not names: names, body = [], False; G.append((names, []))
                names.append(v.lower())
            elif k in ('allow', 'disallow', 'crawl-delay') and G: body = True; G[-1][1].append((k, v))
        me = UA.split('/')[0].lower(); mine = [x for n, x in G if any(a != '*' and a and a in me for a in n)] or [x for n, x in G if '*' in n]; s.rules = []
        for k, v in (y for x in mine for y in x):
            if k == 'crawl-delay': s.delay = max(s.delay, float(v) if re.fullmatch(r'\d+(\.\d+)?', v) else 0)
            elif v: s.rules.append((len(v), k == 'allow', re.compile(''.join('.*' if c == '*' else re.escape(c) for c in v.rstrip('$')) + ('$' if v.endswith('$') else ''))))
    def ok(s, path): hit = [(n, a) for n, a, x in s.rules if x.match(path)]; return max(hit)[1] if hit else True
def robots(url, opener):
    u = urllib.parse.urlparse(url); k = u.netloc; old = _robots.get(k)
    if old and time.time() - old[0] < 86400: return old[1]
    try:
        with opener(urllib.request.Request(f'{u.scheme}://{k}/robots.txt', headers={'User-Agent': UA}), timeout=30) as r: R = Robots(r.read(1 << 20).decode('utf-8', 'replace'))
    except urllib.error.HTTPError as e: R = Robots('' if e.code in (404, 410) else 'User-agent: *\nDisallow: /')
    _robots[k] = (time.time(), R); return R
def welcome(url, opener=urllib.request.urlopen):
    """None if a program may fetch this address, or the reason it may not."""
    u = urllib.parse.urlparse(url)
    if u.scheme not in ('http', 'https') or not u.netloc: return 'that is not a web address'
    if gated(url): return 'that page asks visitors to confirm their age, so download it yourself and drop it in the inbox'
    try: R = robots(url, opener)
    except OSError as e: return f'the site did not answer ({e})'
    if not R.ok((u.path or '/') + ('?' + u.query if u.query else '')): return 'the site asks programs not to fetch that, so download it yourself and drop it in the inbox'
def slow(url, wait=5):
    k = urllib.parse.urlparse(url).netloc; R = _robots.get(k); gap = _seen.get(k, 0) + max(wait, min(60, R[1].delay) if R and wait else 0) - time.time()
    time.sleep(max(0, gap)); _seen[k] = time.time()
def gated(url): u = urllib.parse.urlparse(url); return u.netloc.lower().endswith('justice.gov') and u.path.lower().startswith('/epstein')
def fetch(db, home, url, title=None, doc_type=None, doc_date=None, source=None, who='operator', wait=5, opener=urllib.request.urlopen):
    """Fetch one openly posted record. Never from behind the age prompt, never against a robots file, never faster than one every few seconds per site."""
    u = urllib.parse.urlparse(url)
    why = welcome(url, opener)
    if why: return None, why
    slow(url, wait)
    with tempfile.TemporaryDirectory(dir=home) as t:
        p = os.path.join(t, 'record.pdf')
        try:
            with opener(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=120) as r, open(p, 'wb') as f:
                if gated(getattr(r, 'url', url) or url): return None, 'that address leads behind the age prompt'
                n = 0
                while b := r.read(1 << 20):
                    n += len(b)
                    if n > 2 ** 29: return None, 'that file is too large to fetch; download it yourself'
                    f.write(b)
        except OSError as e: return None, f'the site did not give us the file ({e})'
        with open(p, 'rb') as f: head = f.read(1024)
        if b'%PDF' not in head: return None, 'that address did not return a PDF'
        return add(db, home, p, source_url=url, source_name=source or u.netloc, title=title or os.path.basename(u.path) or u.netloc, doc_type=doc_type, doc_date=doc_date, who=who, move=True)
