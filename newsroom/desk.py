"""Editorial decisions. Every one needs a named person, and every one is written to the log."""
import json, os, re
from . import store, publish as pub
from .ingest import mask, norm, private
CLASSES = ('GREEN', 'BLUE', 'YELLOW', 'ORANGE', 'GRAY')
LOADED = re.compile(r'\b(?:accus\w+|alleg\w+|abus\w+|assault\w*|traffick\w+|fraud\w*|launder\w*|brib\w+|conspir\w+|crim\w+|illegal\w*|cover[- ]?up|complicit|guilty|co-?conspirator|solicit\w*|coerc\w+|rap(?:e|ed|ist))\b', re.I)
NAME = re.compile(r"\b[A-Z][a-z]+(?:\s+[A-Z]\.)?\s+(?:Mc|Mac|O')?[A-Z][a-z]+\b")
class No(Exception): pass
def person(who):
    if not (who or '').strip(): raise No('Enter the name of the person deciding.')
    return who.strip()[:80]
def doc(db, i):
    d = db.execute('SELECT * FROM docs WHERE id=?', (i,)).fetchone()
    if not d: raise No(f'{i} is not in the newsroom.')
    return d
def unlock(db, i, who, reason):
    """Let a record out of the locked drawer, into normal review."""
    who = person(who)
    if doc(db, i)['status'] != 'quarantine': raise No('That record is not in the locked drawer.')
    if len((reason or '').strip()) < 12: raise No('Say what you checked, in a sentence.')
    with db: db.execute("UPDATE docs SET status='review' WHERE id=?", (i,)); store.log(db, who, 'unlocked', i, reason.strip())
def withhold(db, i, page, who, on=True):
    who = person(who); doc(db, i)
    with db: db.execute('UPDATE pages SET withheld=? WHERE doc=? AND n=?', (int(on), i, page)); store.log(db, who, 'withheld page' if on else 'restored page', f'{i}:{page}')
def decide(db, i, who, ok, note=''):
    who = person(who); d = doc(db, i)
    if d['status'] == 'quarantine': raise No('It is in the locked drawer. Unlock it first.')
    if d['status'] not in ('review', 'approved', 'rejected'): raise No(f"It can't be decided while it is {d['status']}.")
    with db: db.execute('UPDATE docs SET status=?, reviewed_by=?, reviewed_at=? WHERE id=?', ('approved' if ok else 'rejected', who, store.now(), i)); store.log(db, who, 'approved' if ok else 'rejected', i, note)
def problems(db, c, S):
    out = []
    if c['class'] not in CLASSES: out.append('Pick one of the five colors.')
    if not S: out.append('It needs a page to stand on.')
    fam = set()
    for s in S:
        d = db.execute('SELECT status, family FROM docs WHERE id=?', (s['doc'],)).fetchone(); p = db.execute('SELECT text, withheld FROM pages WHERE doc=? AND n=?', (s['doc'], s['page'])).fetchone()
        if not d or not p: out.append(f"{s['doc']} page {s['page']} does not exist."); continue
        if d['status'] != 'approved': out.append(f"{s['doc']} is not approved.")
        if p['withheld']: out.append(f"{s['doc']} page {s['page']} is withheld.")
        if not norm(s['passage']) or norm(s['passage']) not in norm(p['text'] or ''): out.append(f"Those words are not on {s['doc']} page {s['page']}.")
        fam.add(d['family'])
        if private(s['passage']): out.append('The quoted passage holds private information.')
    if c['class'] == 'GREEN' and len(fam) < 2: out.append('Green needs two independent records. Copies of the same record count once.')
    if private(c['text']): out.append('The claim itself holds private information.')
    if c['sensitive'] and not (c['response'] or '').strip(): out.append('It is sensitive. Record what the person or organization said in reply, or that no reply was found.')
    if c['class'] in ('GREEN', 'BLUE') and LOADED.search(c['text']) and NAME.search(c['text']): out.append('It ties a named person to wrongdoing. Use yellow or orange unless a court has ruled, and cite the ruling.') if 'convicted' not in c['text'].lower() else None
    return list(dict.fromkeys(out))
def claim(db, text, cls, sources, collection='epstein', response='', who='operator'):
    text = text.strip(); sens = int(bool(LOADED.search(text) or NAME.search(text)))
    if not text: raise No('Write the claim.')
    with db:
        n = db.execute('INSERT INTO claims(collection,text,class,sensitive,response,added) VALUES(?,?,?,?,?,?)', (collection, text, cls, sens, response, store.now())).lastrowid
        for s in sources: db.execute('INSERT INTO claim_sources VALUES(?,?,?,?)', (n, s['doc'], int(s['page']), s['passage'].strip()))
        store.log(db, who, 'wrote claim', n, text[:200])
    return n, recheck(db, n)
def recheck(db, n):
    c = db.execute('SELECT * FROM claims WHERE id=?', (n,)).fetchone(); P = problems(db, c, db.execute('SELECT * FROM claim_sources WHERE claim=?', (n,)).fetchall())
    with db: db.execute('UPDATE claims SET problems=? WHERE id=?', (json.dumps(P), n))
    return P
def approve_claim(db, n, who, confirm=False):
    who = person(who); c = db.execute('SELECT * FROM claims WHERE id=?', (n,)).fetchone()
    if not c: raise No('No such claim.')
    P = recheck(db, n)
    if P: raise No(' '.join(P))
    if c['sensitive'] and not confirm: raise No('This claim names someone or describes wrongdoing. Confirm that you have read the original page.')
    with db: db.execute("UPDATE claims SET status='approved', reviewed_by=?, reviewed_at=? WHERE id=?", (who, store.now(), n)); store.log(db, who, 'approved claim', n)
def segment(root, i, ok, who, db=None):
    """Approve a script for air, or take it off."""
    who = person(who)
    if not re.fullmatch(r'[a-z0-9-]+', i): raise No('No such segment.')
    p = os.path.join(root, 'content', 'segments', i + '.json')
    if not os.path.exists(p): raise No('No such segment.')
    with open(p, encoding='utf-8') as f: s = f.read()
    with open(p, 'w', encoding='utf-8') as f: f.write(re.sub(r'"status": "\w+"', f'"status": "{"approved" if ok else "held"}"', s, count=1))
    if db: 
        with db: store.log(db, who, 'approved for air' if ok else 'took off air', i)
def withdraw(db, root, i, who, reason, today=None):
    """The agency pulled or changed it. Everything that stood on it comes down."""
    who = person(who)
    if len((reason or '').strip()) < 8: raise No('Say why. It is posted on the Correction Desk.')
    d = db.execute('SELECT * FROM docs WHERE id=?', (i,)).fetchone(); p = os.path.join(root, 'content', 'corrections.json'); C = pub.load(p); local = os.path.join(root, 'content', 'documents', i + '.json')
    if not d and not os.path.exists(local): raise No(f'{i} is not in the newsroom.')
    if any(w['doc'] == i for w in C['withdrawn']): raise No('It is already withdrawn.')
    C['withdrawn'].append({'doc': i, 'title': d['title'] if d else pub.load(local)['title'], 'reason': reason.strip(), 'date': today or store.now()[:10]}); pub.save(p, C)
    with db:
        db.execute("UPDATE docs SET status='withdrawn' WHERE id=?", (i,)); n = db.execute("UPDATE claims SET status='withdrawn' WHERE id IN (SELECT claim FROM claim_sources WHERE doc=?)", (i,)).rowcount; store.log(db, who, 'withdrew', i, f'{reason.strip()} ({n} claims)')
    return send(db, root)
def stats(db):
    """Pages read: every page the newsroom has actually been through, copies left out. Cleared: pages in records a person has approved."""
    one = lambda q: db.execute(q).fetchone()[0] or 0; READ = "('review','quarantine','approved','rejected','withdrawn')"
    food = {r[0]: r[1] for r in db.execute('SELECT word, SUM(n) FROM words GROUP BY word')}
    return {'discovered': one('SELECT COUNT(*) FROM docs'), 'documents': one(f"SELECT COUNT(*) FROM docs WHERE status IN {READ}"), 'pages': one(f"SELECT SUM(pages) FROM docs WHERE status IN {READ}"), 'cleared': one("SELECT COUNT(*) FROM pages p JOIN docs d ON d.id=p.doc WHERE d.status='approved' AND p.withheld=0"),
            'review': one("SELECT COUNT(*) FROM docs WHERE status IN('review','quarantine')"), 'findings': one("SELECT COUNT(*) FROM claims WHERE status='approved' AND class='GREEN'"), 'food': food,
            'flags': {r[0]: r[1] for r in db.execute(f"SELECT f.kind, COUNT(*) FROM flags f JOIN docs d ON d.id=f.doc WHERE d.status IN {READ} GROUP BY f.kind")} | {'withdrawn': one("SELECT COUNT(*) FROM docs WHERE status='withdrawn'")}}
def cards(db, root):
    """The public gets a record's details and the approved passages. Never the whole file, never a page image."""
    import textwrap
    out = os.path.join(root, 'content', 'documents')
    for f in os.listdir(out):
        if f.endswith('.json') and pub.load(os.path.join(out, f)).get('record') and not db.execute("SELECT 1 FROM docs WHERE id=? AND status='approved'", (f[:-5],)).fetchone(): os.remove(os.path.join(out, f))
    for d in db.execute("SELECT * FROM docs WHERE status='approved'").fetchall():
        P = []
        for s in db.execute("SELECT DISTINCT s.page, s.passage FROM claim_sources s JOIN claims c ON c.id=s.claim WHERE s.doc=? AND c.status='approved' ORDER BY s.page", (d['id'],)):
            P.append({'head': ['EXCERPT', f"{d['id']}, PAGE {s['page']} OF {d['pages']}"], 'of': s['page'], 'rows': [{'t': d['title'], 'big': 1}, {'g': .5}] + [{'t': l, **({'id': 'quote', 'span': min(9, n)} if k == 0 else {})} for L in [textwrap.wrap('“' + s['passage'] + '”', 40)] for n in [len(L)] for k, l in enumerate(L)] + [{'g': 1}, {'t': 'Exact words from the record. Layout by REDACTED.', 'small': 1}]})
        if not P: P = [{'head': ['RECORD', d['id']], 'rows': [{'t': d['title'], 'big': 1}, {'g': .5}, {'k': ['PAGES', str(d['pages'])]}, {'k': ['STATUS', 'Read, nothing reported']}]}]
        pub.save(os.path.join(out, d['id'] + '.json'), {'id': d['id'], 'record': True, 'card': True, 'demo': False, 'title': d['title'], 'type': d['type'] or 'Record', 'date': d['doc_date'], 'source': d['source_name'] or 'Operator-provided public record', 'url': d['source_url'], 'pages': P})
    C = pub.load(os.path.join(root, 'content', 'claims.json'))
    C = {k: v for k, v in C.items() if not k.startswith('n')or not k[1:].isdigit()}
    for c in db.execute("SELECT * FROM claims WHERE status IN('approved','withdrawn')").fetchall(): C[f"n{c['id']}"] = {'class': c['class'], 'text': c['text'], 'status': c['status'], 'response': c['response'], 'source': [dict(doc=s['doc'], page=s['page'], passage=s['passage']) for s in db.execute('SELECT * FROM claim_sources WHERE claim=?', (c['id'],))]}
    pub.save(os.path.join(root, 'content', 'claims.json'), C)
def send(db, root): cards(db, root); return pub.publish(root, stats(db))
