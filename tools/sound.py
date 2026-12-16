"""The station's own music and effects, made from scratch with math, so there is nothing to license."""
import numpy as np
SR = 44100
rng = np.random.default_rng(7)
def t(d): return np.arange(int(d * SR)) / SR
def note(m): return 440 * 2 ** ((m - 69) / 12)
def lp(x, fc):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(2, fc, 'low', fs=SR, output='sos'), x)
def bp(x, a, b):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(2, [a, b], 'band', fs=SR, output='sos'), x)
def piano(m, d=3.2, v=1.):
    f, x = note(m), t(d); y = 0
    for k in range(1, 9):
        fk = f * k * np.sqrt(1 + .0004 * k * k)
        if fk > 9000: break
        y = y + np.sin(2 * np.pi * fk * x + k) * np.exp(-x * (1.1 + .55 * k)) / k ** 1.35
    y += bp(rng.normal(size=len(x)), 300, 1800) * np.exp(-x * 60) * .25
    return y * np.minimum(1, x / .004) * v * .4
def bass(m, d, v=1.):
    f, x = note(m), t(d); y = sum(np.sin(2 * np.pi * f * k * x + .3 * np.sin(2 * np.pi * 4.7 * x)) / k ** 1.8 for k in range(1, 7))
    return lp(y, 700) * np.minimum(1, x / .09) * np.minimum(1, (d - x) / .35) * v * .33
def strings(ms, d, v=1.):
    x = t(d); y = 0
    for m in ms:
        for det in (-.06, .05, .0): y = y + ((note(m + det) * x * 1. + rng.random()) % 1 * 2 - 1)
    return lp(lp(y, 1100), 1500) * np.minimum(1, x / (d * .45)) * np.minimum(1, (d - x) / (d * .3)) * v * .05
def key(v=1.):  # typewriter
    d = .11; x = t(d); y = bp(rng.normal(size=len(x)), 1500, 6500) * np.exp(-x * 120) * 1.1
    y += np.sin(2 * np.pi * rng.uniform(2300, 2800) * x) * np.exp(-x * 85) * .25 + np.sin(2 * np.pi * 190 * x) * np.exp(-x * 55) * .5
    return y * v * .42
def thunk(v=1.):  # rubber stamp
    x = t(.42); return (np.sin(2 * np.pi * (70 + 60 * np.exp(-x * 40)) * x) * np.exp(-x * 14) + bp(rng.normal(size=len(x)), 200, 1600) * np.exp(-x * 45) * .7) * v * .75
def tick(v=1.):
    x = t(.05); return bp(rng.normal(size=len(x)), 2500, 5200) * np.exp(-x * 160) * v * .4
def paper(d=.5, v=1.):
    x = t(d); n = bp(rng.normal(size=len(x)), 1800, 9000); e = np.abs(np.interp(x, np.linspace(0, d, 9), rng.random(9))) * np.sin(np.pi * x / d)
    return n * e * v * .16
def swell(d, v=1.):
    x = t(d); return lp(rng.normal(size=len(x)), 900) * (x / d) ** 3 * v * .5
def put(b, at, y, pan=0.):
    i = int(at * SR); y = y[:max(0, len(b) - i)]
    b[i:i + len(y), 0] += y * np.sqrt(.5 * (1 - pan)); b[i:i + len(y), 1] += y * np.sqrt(.5 * (1 + pan))
def hall(b, d=1.9, wet=.22):
    from scipy.signal import fftconvolve
    n = int(d * SR); x = np.arange(n) / SR; out = b.copy()
    for c in (0, 1):
        ir = lp(rng.normal(size=n), 3800) * np.exp(-x * 4.2 / d * 1.3); ir /= np.sqrt((ir ** 2).sum())
        out[:, c] += fftconvolve(b[:, c], ir)[:len(b)] * wet
    return out
def title(d=12.):
    """Opening titles: a clock, a low figure, typed letters (2.4s on), and a hard black bar at 6.2s."""
    b = np.zeros((int(d * SR), 2))
    for i in range(int(d * 2)): put(b, i * .5, tick(.7 if i % 2 else 1.), .3)
    for at, m in ((0, 33), (3, 29), (6.2, 26), (9, 33)): put(b, at, bass(m, 3.1, 1.)); 
    for i, m in enumerate((57, 60, 64, 63, 57, 60, 65, 64)): put(b, .5 + i * .75, piano(m, 3., .55), -.25 + .07 * i)
    put(b, 3, strings((57, 60, 64), 3.4, 1.1)); put(b, 6.2, strings((50, 57, 60, 65), 5.4, 1.6))
    for i in range(8): put(b, 2.4 + i * .24 + rng.uniform(-.03, .03), key(.9), -.1)
    put(b, 4.9, swell(1.3, .8)); put(b, 6.2, thunk(1.3)); put(b, 6.2, piano(38, 5., 1.5)); put(b, 6.2, piano(50, 5., 1.))
    for at, m in ((7.7, 69), (8.2, 68), (8.95, 64)): put(b, at, piano(m, 3., .5), .25)
    return fade(hall(b), .01, 1.4)
def card(i=0, d=4.):
    """Segment cards: the same three-note idea, voiced differently for each segment."""
    roots = [33, 29, 26, 31, 28, 34, 27]; tops = [(57, 60, 64), (57, 60, 65), (53, 57, 62), (55, 58, 62), (56, 59, 64), (58, 62, 65), (55, 58, 63)]
    r, p = roots[i % 7], tops[i % 7]; b = np.zeros((int(d * SR), 2)); put(b, 0, bass(r, 2.8, 1.1)); put(b, 0, thunk(.8))
    for k, m in enumerate(p): put(b, .35 + k * .3, piano(m, 2.6, .7), -.2 + .2 * k)
    put(b, 1.25, piano(p[0] + 12, 2.4, .45), .3); put(b, .1, strings(p, 3.2, .9))
    for k in range(4): put(b, .12 + k * .5, tick(.6), .3)
    return fade(hall(b, 1.5), .005, .8)
def ident(d=9.):
    b = np.zeros((int(d * SR), 2)); put(b, 0, bass(33, 5, 1.)); put(b, .2, strings((57, 60, 64, 67), 7.5, 1.3))
    for i, m in enumerate((69, 64, 60, 57)): put(b, .6 + i * .7, piano(m, 3.5, .7), .2 - .13 * i)
    for i in range(8): put(b, 3.6 + i * .16, key(.5))
    put(b, 5.2, thunk(1.)); put(b, 5.2, piano(45, 3.5, 1.))
    return fade(hall(b), .01, 1.8)
def room(d):
    """Room tone: ventilation, a faint mains hum, the tape machine, the wall clock."""
    n = int(d * SR); x = np.arange(n) / SR; b = np.zeros((n, 2))
    for c in (0, 1): b[:, c] = lp(rng.normal(size=n), 240) * .03 + bp(rng.normal(size=n), 3000, 7000) * .0011
    b += (np.sin(2 * np.pi * 60 * x) * .0028 + np.sin(2 * np.pi * 120 * x) * .0016)[:, None]
    for i in range(int(d)): put(b, i + .37, tick(.028), -.6)
    return b
def fade(b, a, z):
    n, m = int(a * SR), int(z * SR); b[:n] *= np.linspace(0, 1, n)[:, None]; b[-m:] *= np.linspace(1, 0, m)[:, None] ** 1.5; return b
