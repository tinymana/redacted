"""Turns approved work into what the website and the broadcast read (the data/ folder).
   python -m newsroom.publish
Nothing reaches the air unless its segment is approved and every record behind it is approved and still public."""
import glob, json, os, re, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAUGHTY = [('bars', 'Black bars, no reason on the page'), ('withdrawn', 'Files pulled after release'), ('unreadable', 'Scans our reader can\'t make out'), ('missing', 'Missing pages'),
           ('mail', 'Checks to the wrong address'), ('heading', 'Misleading column headings'), ('stapler', 'Staplers at large')]
NAMED = re.compile(r"\b(?!Justice Department|Federal Register|White House|United States|Supreme Court|Walter Graves|Vivian Cross)[A-Z][a-z]+\s+(?:[A-Z]\.\s+)?[A-Z][a-z]+\b")
FOOD = ['pizza', 'coffee', 'sandwich', 'burger', 'pasta', 'ice cream', 'salad', 'chicken', 'steak', 'sushi', 'cake', 'hot dog']
CODED = re.compile(r'\b(?:pizza|cheese|pasta|hot ?dogs?|burgers?|food|sushi|jerky)\b[^.?!]{0,60}\b(?:code|coded|means|really|secret|signal)\b|\b(?:code|coded|secret|signal)\b[^.?!]{0,60}\b(?:pizza|cheese|pasta|hot ?dogs?|burgers?|food|sushi|jerky)\b', re.I)
def load(p, d=None):
    try:
        with open(p, encoding='utf-8') as f: return json.load(f)
    except FileNotFoundError:
        if d is None: raise
        return d
def save(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + '.tmp', 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(p + '.tmp', p)
def check(seg, docs, claims, withdrawn):
    """Every reason this segment may not air. An empty list means it may."""
    why = []
    if seg.get('status') != 'approved': why.append('waiting for approval')
    used = set(seg.get('documents', []))
    L = seg.get('lines', []); takes = [l for l in L if l.get('opinion') or l.get('theory')]
    if takes:                                                                  # opinions and theories: labelled, after a fact, about no one by name. Walter never gets the last word on a theory
        if not seg.get('disclaimer'): why.append('opinions and theories need the on-screen disclaimer')
        shown = False
        for i, l in enumerate(L):
            shown = shown or bool(l.get('claim'))
            if l not in takes: continue
            n = 'a theory' if l.get('theory') else 'an opinion'
            if l.get('claim'): why.append(f'a line is marked both fact and {n[2:].strip()}')
            if not shown: why.append(f'{n} comes before any fact')
            if NAMED.search(l['text']): why.append(f'{n} names a person')
            if CODED.search(l['text']): why.append('a food word is being treated as a code')
            if l.get('theory') and not any(x['who'] != l['who'] for x in L[i + 1:i + 3]): why.append('a theory goes unanswered')
    for l in seg.get('lines', []):
        if l.get('full') and not l.get(l['full']): why.append('a full-screen shot has nothing to show')
        for k in ('a', 'b'):
            if l.get(k): used.add(l[k].split(':')[0])
        c = l.get('claim')
        if c:
            if c not in claims: why.append(f'claim "{c}" does not exist'); continue
            if claims[c].get('status') == 'withdrawn': why.append(f'claim "{c}" was withdrawn')
            used |= {s['doc'] for s in claims[c]['source']}
    for d in sorted(used):
        if d in withdrawn: why.append(f'{d} was withdrawn')
        elif d not in docs: why.append(f'{d} is not in the approved files')
    return why
def publish(root=ROOT, released=None):
    """released: numbers from the document database: {'pages','documents','discovered','review','flags':{kind:n}}"""
    c = lambda *p: os.path.join(root, 'content', *p); o = lambda *p: os.path.join(root, 'data', *p)
    docs = {d['id']: d for d in (load(p) for p in sorted(glob.glob(c('documents', '*.json'))))}; claims = load(c('claims.json')); fix = load(c('corrections.json')); sch = load(c('schedule.json'))
    withdrawn = {w['doc'] for w in fix['withdrawn']}; live = {k: v for k, v in docs.items() if k not in withdrawn}
    segs = {s['id']: s for s in (load(p) for p in glob.glob(c('segments', '*.json')))}; segs['ident'] = {'id': 'ident', 'status': 'approved', 'lines': []}
    items, held = [], []
    if sch.get('off'): sch = {**sch, 'order': ['ident']}            # emergency stop: only the station card stays up
    for i in sch['order']:
        why = check(segs[i], live, claims, withdrawn) if i in segs else ['missing']; built = load(o('segments', i + '.json'), {}) if not why else {}
        if not why and not built: why = ['not recorded yet']
        if not why and [l.get('who') for l in built['lines']] != [l['who'] for l in segs[i]['lines']]: why = ['script changed since it was recorded']
        if why: held.append({'id': i, 'title': segs.get(i, {}).get('title', i), 'why': why}); continue
        if built.get('status') != 'approved': built['status'] = 'approved'; save(o('segments', i + '.json'), built)
        items.append({k: built.get(k) for k in ('id', 'show', 'title', 'kind', 'dur')})
    for i, s in segs.items():                                      # a recording never claims more approval than its script has
        b = load(o('segments', i + '.json'), {})
        if b and b.get('status') != s['status']: b['status'] = s['status']; save(o('segments', i + '.json'), b)
    r = released or {}; flags = load(c('flags.json'), []); rf = dict(r.get('flags', {})); rf['withdrawn'] = max(rf.get('withdrawn', 0), len(withdrawn))
    fake = {k for k, d in docs.items() if d.get('demo')}; show = any(i['kind'] == 'demo' for i in items)          # invented records are public only while a practice segment is on air
    if not show: live = {k: d for k, d in live.items() if k not in fake}; claims = {k: v for k, v in claims.items() if not any(s['doc'] in fake for s in v['source'])}
    practice = [d for d in live.values() if d.get('demo')]
    stats = {'pages': {'practice': sum(len(d['pages']) for d in practice), 'released': r.get('pages', 0), 'cleared': r.get('cleared', 0)}, 'food': [{'word': w, 'n': r.get('food', {}).get(w, 0)} for w in FOOD], 'documents': {'practice': len(practice), 'released': r.get('documents', 0)}, 'discovered': r.get('discovered', 0), 'awaiting_review': r.get('review', 0),
             'segments': len({i['id'] for i in items if i['kind'] != 'ident'}), 'findings': {'practice': sum(1 for v in claims.values() if v['class'] == 'GREEN' and any(docs.get(s['doc'], {}).get('demo') for s in v['source'])), 'released': r.get('findings', 0)},
             'open_questions': [v['text'] for v in claims.values() if v['class'] == 'GRAY'],
             'naughty': [{'id': k, 'label': n, 'practice': sum(1 for f in flags if f['kind'] == k and f['doc'] in live), 'released': rf.get(k, 0)} for k, n in NAUGHTY if show or rf.get(k) or k not in ('mail', 'heading', 'stapler')], 'updated': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')}
    save(o('rundown.json'), {'epoch': sch['epoch'], 'items': items}); airing = {x.split(':')[0] for i in items if i['id'] in segs for x in [*segs[i['id']].get('documents', []), *(l[k] for l in segs[i['id']]['lines'] for k in ('a', 'b') if l.get(k))]}
    files = [{**d, 'held': True} if d.get('card') and not d.get('record') and k not in airing else d for k, d in live.items()]          # source cards for a script nobody has approved stay off the public list
    save(o('files.json'), files); save(o('claims.json'), claims); save(o('corrections.json'), fix); save(o('stats.json'), stats)
    save(o('timeline.json'), load(c('timeline.json'), [])); save(o('board.json'), load(c('board.json'), {'nodes': [], 'links': []}))
    return {'items': items, 'held': held, 'stats': stats}
if __name__ == '__main__':
    r = publish(); print('ON AIR'); [print('  ', i['id'], i['dur'], 's') for i in r['items']]; print('HELD'); [print('  ', h['id'], '-', '; '.join(h['why'])) for h in r['held']]
