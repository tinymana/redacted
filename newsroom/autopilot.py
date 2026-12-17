"""Autopilot. Runs the newsroom around the clock with nobody at the desk.

It sorts the locked drawer, writes, checks, records, airs and publishes by itself. What keeps that safe is a narrow lane:
a scene goes out only if it names no real person, stays off the victims and the crimes, accuses nobody, and rests word for word on the record.
Anything else is skipped, not queued, so nothing ever waits for a person. Every decision is in the log under the name Autopilot."""
import datetime, json, os, re
from . import collect, desk, publish as pub, research as R, store
from .ingest import PEOPLE, PRIVATE, private
ME = 'Autopilot'; KEEP = 18; SCENES = lambda: int(os.environ.get('REDACTED_NEW_SCENES_A_DAY', '8')); STATE = {'doing': ''}
on = lambda db: store.get(db, 'autopilot', '1') == '1'
# ---- the locked drawer: the page stays locked, and so do its neighbours; the rest of the record can be read
BLACKED_OUT = {k for k in PRIVATE if k != 'passport or license'}      # these are blacked out before anything reads the page, and no quote may hold one, so the page itself can be read. What mask() can't cover stays locked
def drawer(db):
    if not store.get(db, 'drawer'):                                                # records locked under the older, stricter rule get one more look
        with db: db.execute("UPDATE log SET what='kept locked, old rule' WHERE what='kept locked'")
        store.put(db, 'drawer', '2')
    n = 0; published = {u[0] for u in collect.OPEN}
    for d in db.execute("SELECT id, source_url, source_name FROM docs WHERE status='quarantine' AND id NOT IN (SELECT item FROM log WHERE what='kept locked') LIMIT 50").fetchall():
        report = d['source_url'] in published or d['source_name'] == 'Federal Register'; P = [r[0] for r in db.execute('SELECT n FROM pages WHERE doc=?', (d['id'],))]; bad = set()
        for f in db.execute('SELECT page, kind FROM findings WHERE doc=?', (d['id'],)):
            if f['kind'] in BLACKED_OUT: continue
            if report and f['kind'] == 'possible victim': continue                      # a published report says the word on every page; the gate below still keeps it off the air
            bad |= {f['page']} if report else {f['page'] - 1, f['page'], f['page'] + 1}
        free = [p for p in P if p not in bad]
        with db:
            if not free: store.log(db, ME, 'kept locked', d['id'], 'every page is private or next to one that is'); continue
            db.executemany('UPDATE pages SET withheld=1 WHERE doc=? AND n=?', [(d['id'], p) for p in bad]); db.execute("UPDATE docs SET status='review' WHERE id=?", (d['id'],)); store.log(db, ME, 'unlocked', d['id'], f'{len(free)} of {len(P)} pages can be read, {len(P) - len(free)} stay locked'); n += 1
    return n
# ---- the gate
KNOWN = set('''January February March April May June July August September October November December Monday Tuesday Wednesday Thursday Friday Saturday Sunday Christmas Eve Thanksgiving
Epstein Walter Vivian Graves Cross Redacted Theory I A The In On At It And But So No Yes If We You He She They That This These Those There What When Who Why How One Two Three Four Five My Our Your Page Line Part Volume Section Exhibit File Files Record Records Report Letter Notice Memo Memorandum Form Log Act Law Public Title Code Rule Number No
Justice Department Departments Federal Bureau Investigation Investigations Prison Prisons Register Congress Congressional House Senate Committee Oversight Government Reform Accountability Office Offices Inspector General Generals Professional Responsibility Supreme Court Courts District Circuit Appeals Southern Northern Eastern Western Middle United States State County City Treasury Reserve Bank Internal Revenue Service Customs Border Protection Marshals Marshal Attorney Attorneys Agency Agent Agents Division Unit Field Headquarters Records Freedom Information Privacy Transparency American America Americans Republican Republicans Democrat Democrats Democratic Majority Minority
New York Florida Palm Beach Miami Manhattan Washington Virgin Islands Island London Paris Mexico Texas Ohio Jersey Metropolitan Correctional Center Special Housing Control Operations Vault Bates Eastern English Spanish French Roman Social Security FOIA Not
Police Airport Airlines Airways Street Avenue Road Boulevard Floor Building Tower Suite Hotel School University College Museum Library Company Corporation Incorporated Inc LLC Ltd Trust Foundation Institute Services Administration Commission Council Board Authority National International Archives Archive Academy Mail Telephone Phone Fax Email Box Table Figure Appendix Chapter Footnote Index Summary Introduction Conclusion Recommendation Recommendations Finding Findings Draft Final Copy Original Confidential Sensitive Unclassified Classified Secret Urgent Priority Routine Subject Date Time From With Signed Received Evidence Property Inventory Receipt Invoice Voucher Expense Expenses Travel Budget Purchase Order Request Response Release Section Schedule Roster Shift Count Counts Round Rounds Institution Institutions Facility Facilities Policy Procedure Procedures Program Statement Review Audit Assessment Committee Subcommittee Staff Branch Bureau Squad Team Group Task Force Criminal Civil Privacy Information Management Technology Systems System Network Camera Cameras Video Recorder Memoranda Blue Green Gray Yellow Orange Theory Boston Chicago Los Angeles Santa Fe Albuquerque Mexico Atlanta Houston Philadelphia Britain British Europe European Africa African Asia Asian Canada Canadian France Germany Spain Israel Brooklyn Queens Bronx Newark Teterboro Saint Thomas'''.split()); UP = {w.upper() for w in KNOWN}
TITLED = re.compile(r'\b(?:Mr|Mrs|Ms|Miss|Dr|Prof|Sen|Rep|Gov|Judge|President|Prince|Princess|Duke|Senator|Governor|Secretary|Congressman|Congresswoman|Representative|Detective|Officer|Sergeant|Captain|Lieutenant)\.?\s+[A-Z]')
def names(t):
    """Capitalized words that could be a person. Wrong on the careful side: a scene it stops costs nothing."""
    out = [m[0] for m in TITLED.finditer(t)]
    for s in re.split(r'(?<=[.?!:…])\s+|[\n"“”]+', t):
        W = re.findall(r"[A-Za-z][A-Za-z'’-]*", s)
        for k, w in enumerate(W):
            b = re.sub(r"['’]s$", '', w).strip("'’-"); parts = [x for x in b.split('-') if x]
            for x in parts:
                if re.fullmatch(r'[A-Z][a-z]+(?:[A-Z][a-z]+)*', x) and x not in KNOWN and (k > 0 or (len(W) > 1 and re.match(r'[A-Z][a-z]', W[1]) and W[1] not in KNOWN)): out.append(x)
                elif re.fullmatch(r'[A-Z]{4,}', x) and x not in UP: out.append(x)
    return list(dict.fromkeys(out))
OFF = re.compile(r'\b(?:victims?|survivors?|girls?|boys?|child\w*|minors?|teen\w*|under ?age|daughters?|sex\w*|nude\w*|naked|massag\w*|rap(?:e|ed|es|ist)|molest\w*|abus\w+|assault\w*|traffick\w*|prostitut\w*|porn\w*|suicid\w*|died|dies|dead|death|hang(?:ed|ing)|corpse|autopsy|murder\w*|kill\w*|noose|pedo\w*|disappeared)\b', re.I)
BLAME = re.compile(r'\b(?:guilty|crook\w*|corrupt\w*|brib\w+|launder\w*|blackmail\w*|fraud\w*|cover(?:ed|ing)?[- ]?up|conspir(?:acy|ed|ing)|complicit|accus\w+|lied|lying|liar|illegal\w*|criminals?)\b', re.I)
def risks(T, classes):
    """What makes words unfit to air with nobody watching."""
    why = []
    for t in T:
        if n := names(t): why.append(f"may name a person ({', '.join(n[:3])})")
        if OFF.search(t): why.append(f'touches on the victims, the crimes or a death ({OFF.search(t)[0]})')
        if BLAME.search(t): why.append(f'accuses somebody ({BLAME.search(t)[0]})')
        if private(t): why.append('holds private details')
    if any(c not in ('GREEN', 'BLUE', 'GRAY') for c in classes): why.append('rests on an allegation or a dispute')
    if not classes: why.append('reports nothing')
    return list(dict.fromkeys(why))
def early(seg, used):
    """The same gate, run on a script the moment it's written, so it can be fixed instead of thrown away."""
    return risks([seg['title']] + [l['text'] for l in seg['lines']] + [c['text'] for c in used] + [p for c in used for p in c['passages']], [c['class'] for c in used])
def said(db, seg):
    C = {f"n{c['id']}": c for c in db.execute('SELECT * FROM claims')}; used = [C[l['claim']] for l in seg['lines'] if l.get('claim') in C]; ids = {c['id'] for c in used}
    return used, [seg['title']] + [l['text'] for l in seg['lines']] + [c['text'] for c in used] + [s['passage'] for i in ids for s in db.execute('SELECT passage FROM claim_sources WHERE claim=?', (i,))]
def gate(db, seg):
    """Why this scene can't go out with nobody watching. An empty list means it can."""
    used, T = said(db, seg); return risks(T, [c['class'] for c in used]) + R.rules(db, seg)
LAST = R.RULES + """
Your job: the last check before this scene airs with no human watching. Read it as the most careful libel lawyer and the kindest editor in the building. Answer each question about the whole scene.
points_to_a_person: does any line name, describe or hint at a real living person, a private person, or a victim? Institutions and Jeffrey Epstein himself don't count.
accuses: does any line say or wink that somebody did something wrong, beyond what the quoted record plainly says about paperwork?
touches_harm: does it mention or joke near sexual abuse, victims, minors or a death?
goes_beyond: does any factual line say more than the claims and quoted passages support, or treat an ordinary word as a code?
When in doubt, answer true."""
LAST_OUT = R.obj(points_to_a_person=R.B, accuses=R.B, touches_harm=R.B, goes_beyond=R.B, reason=R.S)
NARROW = """
This scene airs without a human editor, so stay in the narrow lane. Name no person at all except Walter, Vivian and, only if needed, Epstein. Don't describe anyone who could be recognized, including by job title. Write the title in sentence case. Say nothing about victims, abuse, minors, crimes or anybody's death. Accuse nobody. Use only BLUE, GREEN and GRAY.
The story is the paperwork: what kind of record it is, dates, page counts, form numbers, who signs forms by office, what is blacked out and the reason printed next to it, odd procedures, dull expenses, what two records say differently, and what the page does not say. Walter can be thrilled by any of it."""
AIM = '''
Only choose passages that name no person at all and stay off victims, abuse and death. Look for the paperwork: dates, amounts, form numbers, offices, procedures, page counts, oddities. Skip pages that offer none.'''
def usable(n): return not names(n['passage']) and not OFF.search(n['passage']) and not BLAME.search(n['passage'])
def judge(db, root, sid, send=None):
    """Air it or skip it. Returns True if it is approved."""
    seg = json.loads(db.execute('SELECT segment FROM stories WHERE id=?', (sid,)).fetchone()[0]); why = gate(db, seg)
    if not why:
        used, _ = said(db, seg); v = R.ask(db, R.FINAL, 'last check', LAST, json.dumps({'title': seg['title'], 'lines': [{'who': l['who'], 'text': l['text'], 'kind': 'theory' if l.get('theory') else 'opinion' if l.get('opinion') else 'fact' if l.get('claim') else 'talk'} for l in seg['lines']], 'claims': [{'text': c['text'], 'quoted': [s['passage'] for s in db.execute('SELECT passage FROM claim_sources WHERE claim=?', (c['id'],))]} for c in used]}, ensure_ascii=False), LAST_OUT, 4000, send)
        why = [k.replace('_', ' ') + ': ' + v['reason'][:200] for k in ('points_to_a_person', 'accuses', 'touches_harm', 'goes_beyond') if v[k]]
    if not why:
        try: R.approve(db, root, sid, ME, True); return True
        except desk.No as e: why = [str(e)[:300]]
    with db: db.execute("UPDATE stories SET status='skipped', problems=?, reviewed_by=? WHERE id=?", (json.dumps(why, ensure_ascii=False), ME, sid)); store.log(db, ME, 'skipped a scene', sid, '; '.join(why)[:300])
    return False
def lineup(root):
    """Newest scene first, right after the main story. The oldest ones make room."""
    p = os.path.join(root, 'content', 'schedule.json'); s = pub.load(p); auto = sorted((i for i in s['order'] if i.startswith('story-')), reverse=True); rest = [i for i in s['order'] if not i.startswith('story-')]; k = rest.index('ident') + 1 if 'ident' in rest else len(rest)
    s['order'] = rest[:k] + auto[:KEEP] + rest[k:]; pub.save(p, s)
    for i in auto[KEEP:]:
        for f in (os.path.join(root, 'media', i + '.mp3'), os.path.join(root, 'data', 'segments', i + '.json')):
            if os.path.exists(f): os.remove(f)
    return auto[KEEP:]
def today(db, what): return db.execute('SELECT COUNT(*) FROM log WHERE who=? AND what=? AND at LIKE ?', (ME, what, store.now()[:10] + '%')).fetchone()[0]
def can_record():
    """Your Weather Live's free voices on this PC, or an ElevenLabs key."""
    return local_voices() or bool(os.environ.get('ELEVENLABS_API_KEY'))
def local_voices():
    S = [os.environ.get('TPN_VOICE_PY', '')] + [os.path.join(d, '.venv', *t) for d in (os.path.join(os.path.expanduser('~'), 'yourweather-voice'), 'D:\\yourweather-voice') for t in (('Scripts', 'python.exe'), ('bin', 'python'))]
    return any(p and os.path.isfile(p) for p in S)
def step(db, root, record, publish, send=None, voice=None):
    """One unit of work. Returns False when there is nothing to do for a while."""
    voice = can_record() if voice is None else voice; moved = drawer(db); run = pub.load(os.path.join(root, 'content', 'schedule.json'))['order']
    for sid in [i for i in run if i.startswith('story-')]:                                   # approved but not recorded yet, for example after a power cut
        if os.path.exists(os.path.join(root, 'data', 'segments', sid + '.json')): continue
        tries = int(store.get(db, 'rec ' + sid, '0')); when = store.get(db, 'rec at ' + sid)
        if not voice or when > store.now(): continue
        STATE['doing'] = f'Recording {sid}'; err = record(sid)
        if err:
            store.put(db, 'rec ' + sid, tries + 1); store.put(db, 'rec at ' + sid, (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M:%SZ')); STATE['doing'] = 'Recording failed. Trying again in an hour: ' + err[:200]; return False
        lineup(root)
        with db: store.log(db, ME, 'aired', sid)
        publish(f'New scene: {sid}'); STATE['doing'] = ''; return True
    for r in db.execute("SELECT id FROM stories WHERE status='ready' ORDER BY id").fetchall():
        STATE['doing'] = f"Checking {r['id']}"
        try: judge(db, root, r['id'], send); return True
        except (R.Broke, R.Down) as e: STATE['doing'] = str(e)[:200]; return False
        except (ValueError, KeyError, StopIteration): 
            with db: db.execute("UPDATE stories SET status='skipped' WHERE id=?", (r['id'],))
            return True
    room = voice and today(db, 'approved story') < SCENES() and db.execute("SELECT COUNT(*) FROM log WHERE what='drafted' AND at LIKE ?", (store.now()[:10] + '%',)).fetchone()[0] < 3 * SCENES(); STATE['doing'] = '' if voice else 'Reading only, because nothing on this computer can record voices. It needs Your Weather Live, or an ELEVENLABS_API_KEY in .env'
    if voice and not room: STATE['doing'] = "Today's writing is done. Still reading, and writing again tomorrow"
    return R.step(db, root, send, may_write=room, keep=usable, extra=NARROW, aim=AIM, gate=early) or bool(moved)
