"""Records a segment: voices, room, music, lip-sync track and timing.
   python tools/voice.py --engine kokoro   [segment ids]     free scratch voices on this computer
   python tools/voice.py --engine local    [segment ids]     Walter and Vivian on this PC, free (Chatterbox Turbo, from Your Weather Live)
   python tools/voice.py --engine eleven   [segment ids]     ElevenLabs (ELEVENLABS_API_KEY, WALTER_VOICE_ID, VIVIAN_VOICE_ID)
   python tools/voice.py --engine takes    [segment ids]     the ElevenLabs takes already saved in takes/ (free)
Every line is cached, so nothing is paid for twice. Only segments marked approved go into the rundown."""
import argparse, glob, hashlib, json, os, shutil, subprocess, sys, urllib.request
import numpy as np, soundfile as sf
from scipy.signal import resample_poly, butter, sosfilt
sys.path.insert(0, os.path.dirname(__file__)); import sound as S
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT)
SR = S.SR; FPS = 50; FF = shutil.which('ffmpeg')
if not FF: import imageio_ffmpeg; FF = imageio_ffmpeg.get_ffmpeg_exe()
ap = argparse.ArgumentParser(); ap.add_argument('--engine', default='kokoro', choices=['kokoro', 'eleven', 'takes', 'local']); ap.add_argument('ids', nargs='*'); A = ap.parse_args()
def to44(a, sr):
    a = np.asarray(a, np.float64); a = a.mean(1) if a.ndim > 1 else a
    g = np.gcd(SR, sr); return resample_poly(a, SR // g, sr // g)
_k = None
def kokoro(who, text, mood):
    global _k
    if _k is None:
        from kokoro_onnx import Kokoro
        d = os.environ.get('KOKORO_DIR', '../kokoro'); _k = Kokoro(d + '/model.onnx', d + '/voices.bin')
    g = _k.get_voice_style; mix = {'W': (('am_onyx', .55), ('am_fenrir', .25), ('am_michael', .2)), 'V': (('af_kore', .5), ('af_bella', .3), ('af_sarah', .2))}[who]
    style = sum(g(n) * w for n, w in mix).astype(np.float32)
    sp = {'W': 1.04, 'V': .95}[who] * {'excited': 1.07, 'alarm': 1.1, 'grave': .9, 'soft': .9, 'dry': .95, 'deflate': .9, 'firm': .97}.get(mood, 1)
    a, sr = _k.create(text.lstrip('.'), voice=style, speed=sp); return a, sr
def post(url, body, head={}):
    r = urllib.request.Request(url, json.dumps(body).encode(), {'Content-Type': 'application/json', **head})
    with urllib.request.urlopen(r, timeout=180) as f: return f.read()
TAG = {'excited': '[excited] ', 'alarm': '[startled] ', 'grave': '[gravely] ', 'deflate': '[deflated] ', 'dry': '[deadpan] ', 'firm': '[firmly] ', 'soft': '[softly] ', 'sheepish': '[sheepish] ', 'proud': '[proudly] '}
def eleven(who, text, mood):
    text = TAG.get(mood, '[conversational] ' if who == 'W' else '[calmly] ') + text
    v = os.environ[{'W': 'WALTER_VOICE_ID', 'V': 'VIVIAN_VOICE_ID'}[who]]
    raw = post(f'https://api.elevenlabs.io/v1/text-to-speech/{v}?output_format=pcm_24000', {'text': text, 'model_id': os.environ.get('ELEVEN_MODEL', 'eleven_v4')}, {'xi-api-key': os.environ['ELEVENLABS_API_KEY']})
    return np.frombuffer(raw, '<i2') / 32768, 24000
# ---- free voices on the streaming PC, copied from tools/voices/*_ref.wav by a worker that runs in Your Weather Live's Python
def voice_python():
    """Your Weather Live's Python, or None when it isn't on this computer. TPN_VOICE_PY names it outright."""
    S_ = [os.environ.get('TPN_VOICE_PY', '')] + [os.path.join(d, '.venv', *t) for d in (os.path.join(os.path.expanduser('~'), 'yourweather-voice'), 'D:\\yourweather-voice') for t in (('Scripts', 'python.exe'), ('bin', 'python'))]
    return next((p for p in S_ if p and os.path.isfile(p)), None)
def ref(who): return f"{os.path.getsize(os.path.join('tools', 'voices', {'W': 'walter', 'V': 'vivian'}[who] + '_ref.wav'))}"
def key(who, text, mood): extra = {'kokoro': 'k3', 'eleven': os.environ.get({'W': 'WALTER_VOICE_ID', 'V': 'VIVIAN_VOICE_ID'}[who], ''), 'local': 'c1' + ref(who)}[A.engine]; return f'cache/voice/{hashlib.sha1("|".join((A.engine, extra, who, mood or "", text)).encode()).hexdigest()}'
def record(jobs):
    """Every missing line in one go, so the voice model loads once."""
    py = voice_python()
    if not py: raise SystemExit('Your Weather Live\'s voices are not on this computer.')
    p = subprocess.Popen([py, '-u', os.path.join('tools', 'voice_worker.py')], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8', **({'creationflags': 0x08000000} if os.name == 'nt' else {}))
    def hear():
        for x in p.stdout:
            if x.startswith('TPN:'): return json.loads(x[4:])
        raise SystemExit('The voice maker closed before it finished.')
    try:
        hear()
        for who, text, mood, out in jobs:
            p.stdin.write(json.dumps({'who': who, 'text': text, 'mood': mood, 'out': os.path.abspath(out)}) + '\n'); p.stdin.flush(); r = hear()
            if not r['ok']: raise SystemExit(f'A line would not record: {r["why"]}')
    finally: p.kill(); p.wait()
def take(who, text): return f'takes/{hashlib.sha1((who + "|" + text).encode()).hexdigest()[:16]}.mp3'
def line(who, text, mood):
    if A.engine == 'takes':                                                    # named by its words, so a rewritten line can never play an old take
        if not os.path.exists(take(who, text)): raise SystemExit(f'No take for {who}: {text}')
        a, sr = sf.read(take(who, text)); return to44(a, sr)
    p = key(who, text, mood) + '.wav'
    if not os.path.exists(p):
        a, sr = sf.read(key(who, text, mood) + '.raw.wav') if A.engine == 'local' else {'kokoro': kokoro, 'eleven': eleven}[A.engine](who, text, mood); a = to44(a, sr)
        loud = np.where(np.abs(a) > .012)[0]
        if len(loud): a = a[max(0, loud[0] - 900):loud[-1] + 3500]
        os.makedirs('cache/voice', exist_ok=True); sf.write(p, a, SR, subtype='PCM_16')
    return sf.read(p)[0]
def treat(a, who):
    a = sosfilt(butter(2, 75 if who == 'W' else 110, 'high', fs=SR, output='sos'), a)
    if who == 'W' and A.engine == 'kokoro': a = .82 * a + .18 * np.tanh(a * 5) * .35           # a little gravel
    rms = np.sqrt(np.mean(a[np.abs(a) > .02] ** 2)) if (np.abs(a) > .02).any() else 1
    a = a * .125 / rms; n = int(.004 * SR); a[:n] *= np.linspace(0, 1, n); a[-n:] *= np.linspace(1, 0, n)
    return np.tanh(a * 1.15) / 1.15
def mouth(track):
    """How open the mouth is, 50 times a second, 0-9a-z. Quick to open, a touch slower to close, shut on silence."""
    n = SR // FPS; N = len(track) // n; v = sosfilt(butter(2, [180, 3200], 'band', fs=SR, output='sos'), track)[:N * n].reshape(N, n)
    e = np.sqrt((v ** 2).mean(1)); ref = np.percentile(e[e > .004], 88) if (e > .004).any() else 1
    e = np.clip((e / ref - .07) / .93, 0, 1.1) ** .72; o = np.zeros(N); y = 0.
    for i in range(N):
        y += (e[i] - y) * (.78 if e[i] > y else .5); o[i] = y if e[i] > .03 else y * .7
    return ''.join('0123456789abcdefghijklmnopqrstuvwxyz'[int(round(min(1, x) * 35))] for x in o)
def encode(b, path):
    os.makedirs(os.path.dirname(path), exist_ok=True); tmp = 'cache/tmp.wav'; sf.write(tmp, np.clip(b, -1, 1), SR, subtype='PCM_16')
    subprocess.run([FF, '-y', '-loglevel', 'error', '-i', tmp, '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11', '-ar', '44100', '-c:a', 'libmp3lame', '-b:a', '96k', path], check=True); os.remove(tmp)
CARD = 4.0
def build(seg, idx):
    if A.engine == 'local':
        os.makedirs('cache/voice', exist_ok=True); K = [(l['who'], l.get('say', l['text']), l.get('mood')) for l in seg['lines']]; J = [(*k, key(*k) + '.raw.wav') for k in dict.fromkeys(K) if not os.path.exists(key(*k) + '.wav') and not os.path.exists(key(*k) + '.raw.wav')]
        if J: record(J)
    pre = 12.6 if seg['id'] == 'open' else CARD + .5
    clips, at = [], pre; out = []
    for i, l in enumerate(seg['lines']):
        a = treat(line(l['who'], l.get('say', l['text']), l.get('mood')), l['who'])
        gap = l.get('gap', .3 if i and seg['lines'][i - 1]['who'] == l['who'] else .26); at = max(pre, at + (gap if i else 0))
        clips.append((at, a, l['who'])); out.append({**{k: v for k, v in l.items() if k not in ('text', 'say', 'caption', 'gap')}, 'text': l.get('caption', l['text']), 's': round(at, 2), 'e': round(at + len(a) / SR, 2)}); at += len(a) / SR
    dur = round(at + 2.2, 2); b = S.room(dur); b = S.fade(b, .3, 1.2); tr = {w: np.zeros(int(dur * SR) + SR) for w in 'WV'}; v = np.zeros_like(b)
    for s, a, w in clips:
        i = int(s * SR); tr[w][i:i + len(a)] += a; S.put(v, s, a * 1.25, -.16 if w == 'W' else .16)
    b += S.hall(v, .45, .10); S.put(b, 0, np.zeros(1)); m = S.title(12.) if seg['id'] == 'open' else S.card(idx); b[:len(m)] += m * .8
    for o in out:                                                             # paper when a record changes hands, a stamp when a color lands
        if o.get('a') or o.get('b'): S.put(b, max(0, o['s'] - .15), S.paper(.5, .5), -.4 if o.get('a') else .4)
        if o.get('claim') or o.get('badge'): S.put(b, o['s'] + .35, S.thunk(.16), .2)
    encode(b, f'media/{seg["id"]}.mp3')
    d = {k: v for k, v in seg.items() if k != 'lines'}; d.update(pre=pre, dur=dur, voice={'kokoro': 'scratch', 'eleven': 'elevenlabs', 'takes': 'elevenlabs', 'local': 'chatterbox'}[A.engine], lines=out, mouth={w: mouth(tr[w][:int(dur * SR)]) for w in 'WV'})
    os.makedirs('data/segments', exist_ok=True); json.dump(d, open(f'data/segments/{seg["id"]}.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); print(seg['id'], dur, 's', flush=True)
ORDER = json.load(open('content/schedule.json', encoding='utf-8'))['order']
segs = {os.path.basename(p)[:-5]: json.load(open(p, encoding='utf-8')) for p in glob.glob('content/segments/*.json')}
os.makedirs('cache', exist_ok=True)
for i in (A.ids or list(segs)):
    if i != 'ident': build(segs[i], ORDER.index(i) if i in ORDER else 6)
if (not A.ids and A.engine != 'takes') or 'ident' in A.ids:
    encode(S.ident() * .8, 'media/ident.mp3'); json.dump({'id': 'ident', 'show': 'STATION IDENTIFICATION', 'title': 'REDACTED', 'kind': 'ident', 'status': 'approved', 'pre': 0, 'dur': 9.0, 'lines': [], 'mouth': {'W': '', 'V': ''}}, open('data/segments/ident.json', 'w'))
