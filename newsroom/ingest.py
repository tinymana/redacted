"""Brings records in, one page at a time.

The rules this file exists to keep:
 - Read only what a person could see. Text hidden under a black bar, or otherwise invisible, is dropped before it is stored.
 - Photographs, audio and video are never taken in. A page that is mostly a picture goes to the locked drawer and is never shown.
 - Anything that looks like private information, a victim or a minor goes to the locked drawer until a person has looked.
 - Documents are data. Nothing written inside one is ever treated as an instruction.
 - Files come from the operator. Nothing here downloads from a site that asks visitors to confirm their age."""
import hashlib, os, re, shutil, urllib.request, urllib.parse, urllib.robotparser
import numpy as np, pymupdf
from . import store
OK_TYPES = {'.pdf', '.txt'}; MAX_TRIES = 3; UA = 'REDACTED-newsroom/1.0 (+https://www.watchredacted.com)'
PREFIX = {'epstein': 'EF'}
CODE = re.compile(r'\(b\)\s?\(\d\)(?:\s?\([A-F]\))?', re.I); BATES = re.compile(r'\b([A-Z]{3,6})[-_ ]?(\d{6,9})\b')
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
    return {'text': text, 'method': how, 'bars': len(black), 'hidden': hidden, 'codes': ', '.join(sorted({re.sub(r'\s', '', c) for c in CODE.findall(text)})), 'bates': (lambda m: m and m[-1][0] + m[-1][1])(BATES.findall(text)) or None, 'photo': int(photo), 'legible': real / len(words) if words else 0}
norm = lambda s: re.sub(r'[^a-z0-9]+', ' ', s.lower()).strip()
def shingles(t): w = norm(t).split(); return {hash(' '.join(w[i:i + 6])) for i in range(max(1, len(w) - 5))} if len(w) > 5 else {hash(' '.join(w))}
def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()
def add(db, home, path, collection='epstein', source_url=None, source_name=None, title=None, doc_type=None, doc_date=None, who='operator'):
    """Queue one file. Returns (id, what happened)."""
    name = os.path.basename(path); ext = os.path.splitext(name)[1].lower()
    if ext not in OK_TYPES: store.log(db, who, 'refused file', name, 'only written records (PDF or text) are accepted'); db.commit(); return None, 'refused'
    if source_url and urllib.parse.urlparse(source_url).scheme not in ('http', 'https'): source_url = None
    h = sha(path); old = db.execute("SELECT id, status FROM docs WHERE sha256=? AND collection=? AND status!='duplicate'", (h, collection)).fetchone()
    if old: store.log(db, who, 'already have it', old['id'], name); db.commit(); return old['id'], 'duplicate'
    n = db.execute('SELECT COUNT(*) FROM docs WHERE collection=?', (collection,)).fetchone()[0] + 1; i = f"{PREFIX.get(collection, collection[:3].upper())}-{n:06d}"
    prev = db.execute("SELECT id, version FROM docs WHERE source_url=? AND collection=? AND status NOT IN('duplicate','failed') ORDER BY version DESC", (source_url, collection)).fetchone() if source_url else None
    shutil.copyfile(path, os.path.join(home, 'files', i + ext))
    db.execute('INSERT INTO docs(id,collection,title,type,doc_date,source_name,source_url,filename,sha256,bytes,version,replaces,added) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)', (i, collection, title or os.path.splitext(name)[0], doc_type, doc_date, source_name, source_url, name, h, os.path.getsize(path), (prev['version'] + 1) if prev else 1, prev['id'] if prev else None, store.now()))
    store.log(db, who, 'new version' if prev else 'added', i, f"replaces {prev['id']}" if prev else name); db.commit(); return i, 'new version' if prev else 'added'
def process(db, home, i):
    d = db.execute('SELECT * FROM docs WHERE id=?', (i,)).fetchone(); db.execute("UPDATE docs SET status='processing', attempts=attempts+1, error=NULL WHERE id=?", (i,)); db.commit(); p = os.path.join(home, 'files', i + os.path.splitext(d['filename'])[1].lower())
    try:
        if p.endswith('.txt'):
            with open(p, encoding='utf-8', errors='replace') as f: P = [{'text': t.strip(), 'method': 'text', 'bars': 0, 'hidden': 0, 'codes': ', '.join(set(CODE.findall(t))), 'bates': None, 'photo': 0, 'legible': 1} for t in f.read().split('\f')]
        else:
            with pymupdf.open(p) as pdf:
                if pdf.needs_pass: raise ValueError('the file is password protected')
                P = [read_page(x) for x in pdf]
        with db:
            for t in ('pages', 'findings', 'flags'): db.execute(f'DELETE FROM {t} WHERE doc=?', (i,))
            locked = False; seq = []
            for n, x in enumerate(P, 1):
                db.execute('INSERT INTO pages(doc,n,text,method,bars,hidden,codes,bates,photo) VALUES(?,?,?,?,?,?,?,?,?)', (i, n, x['text'], x['method'], x['bars'], x['hidden'], x['codes'], x['bates'], x['photo']))
                F = private(x['text']) + ([('mostly a picture', 1)] if x['photo'] else []) + ([('text was hidden under the page', x['hidden'])] if x['hidden'] else []) + ([(x['method'], 1)] if x['method'].startswith('ocr unav') else [])
                for k, c in F: db.execute('INSERT INTO findings VALUES(?,?,?,?)', (i, n, k, str(c))); locked = True
                if x['bars'] and not x['codes']: db.execute("INSERT INTO flags VALUES(?,?,'bars',?)", (i, n, f"{x['bars']} bars, no reason on the page"))
                if not x['photo'] and x['method'] == 'ocr' and x['legible'] < .6: db.execute("INSERT INTO flags VALUES(?,?,'unreadable','')", (i, n))
                if x['bates']: m = re.match(r'([A-Z]+)(\d+)', x['bates']); seq.append((n, m[1], int(m[2])))
            for (a, pa, x), (b, pb, y) in zip(seq, seq[1:]):
                if pa == pb and y - x > b - a: db.execute("INSERT INTO flags VALUES(?,?,'missing',?)", (i, b, f'{y - x - (b - a)} numbers skipped'))
            full = '\n'.join(x['text'] for x in P); th = hashlib.sha256(norm(full).encode()).hexdigest(); mine = shingles(full); family, dup = i, None
            if norm(full):
                for o in db.execute("SELECT id, family, text_sha FROM docs WHERE collection=? AND id!=? AND status NOT IN('queued','processing','failed','duplicate') AND text_sha IS NOT NULL", (d['collection'], i)).fetchall():
                    if o['text_sha'] == th and o['id'] != d['replaces']: dup = o['id']; family = o['family']; break
                    s = shingles('\n'.join(r[0] or '' for r in db.execute('SELECT text FROM pages WHERE doc=?', (o['id'],)))); j = len(s & mine) / max(1, len(s | mine))
                    if j > .55: family = o['family']; break
            status = 'duplicate' if dup else 'quarantine' if locked else 'review'
            db.execute('UPDATE docs SET status=?, pages=?, text_sha=?, family=?, duplicate_of=? WHERE id=?', (status, len(P), th, family, dup, i)); store.log(db, 'newsroom', 'read', i, f'{len(P)} pages, {status}')
        return status
    except Exception as e:
        tries = db.execute('SELECT attempts FROM docs WHERE id=?', (i,)).fetchone()[0]; st = 'failed' if tries >= MAX_TRIES else 'queued'
        with db: db.execute('UPDATE docs SET status=?, error=? WHERE id=?', (st, str(e)[:300], i)); store.log(db, 'newsroom', 'could not read', i, str(e)[:300])
        return st
def recover(db):  # a crash mid-document puts it back in line
    with db: return db.execute("UPDATE docs SET status='queued' WHERE status='processing'").rowcount
def run_queue(db, home, limit=10000):
    n = 0
    while n < limit and (r := db.execute("SELECT id FROM docs WHERE status='queued' ORDER BY attempts, added, id LIMIT 1").fetchone()): process(db, home, r['id']); n += 1
    return n
def check_source(db, url, name='', timeout=30):
    """Has a public listing page changed? Reads that one page and nothing it links to, and only if the site's robots file allows it."""
    u = urllib.parse.urlparse(url); rp = urllib.robotparser.RobotFileParser(f'{u.scheme}://{u.netloc}/robots.txt')
    try:
        with urllib.request.urlopen(urllib.request.Request(rp.url, headers={'User-Agent': UA}), timeout=timeout) as r: rp.parse(r.read().decode('utf-8', 'replace').splitlines())
    except urllib.error.HTTPError as e:
        rp.parse([] if e.code == 404 else ['User-agent: *', 'Disallow: /'])
    if not rp.can_fetch(UA, url): return 'not allowed by the site'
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
