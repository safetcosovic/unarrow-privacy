"""Synth music bed + SFX for the 3D story ads.
usage: python3 audio.py sfx.json out.wav [keyShift]
sfx.json: {"dur":20, "bpm":112, "events":[{"t":5.7,"type":"tap"}, ...], "duck":[[0,5,0.7]]}
types: tap, pop, whoosh, success, sad, chime, bubbles, alarm
"""
import json, sys, wave
import numpy as np

SR = 44100
cfg = json.load(open(sys.argv[1]))
out = sys.argv[2]
key = int(sys.argv[3]) if len(sys.argv) > 3 else 0
DUR = cfg.get('dur', 20)
N = int(SR * DUR)
L = np.zeros(N); Rr = np.zeros(N)
rng = np.random.default_rng(5)

def f(n):  # midi -> Hz
    return 440 * 2 ** ((n + key - 69) / 12)

def env(n, a=0.005, d=0.3):
    t = np.arange(n) / SR
    e = np.minimum(1, t / a) * np.exp(-t / d)
    return e

def add(sig, t0, gain=1.0, pan=0.0):
    i = int(t0 * SR)
    if i >= N: return
    sig = sig[:N - i]
    L[i:i + len(sig)] += sig * gain * (1 - pan) / 1.0
    Rr[i:i + len(sig)] += sig * gain * (1 + pan) / 1.0

def tone(freq, length, harm=((1, 1),), a=0.005, d=0.3):
    n = int(length * SR); t = np.arange(n) / SR
    s = sum(amp * np.sin(2 * np.pi * freq * h * t) for h, amp in harm)
    return s * env(n, a, d)

# ---------------- music ----------------
bpm = cfg.get('bpm', 112); beat = 60 / bpm; bar = beat * 4
prog = [(60, [60, 64, 67]), (57, [57, 60, 64]), (53, [53, 57, 60]), (55, [55, 59, 62])]  # C Am F G
music_L = np.zeros(N); music_R = np.zeros(N)
def madd(sig, t0, g, pan=0):
    i = int(t0 * SR)
    if i >= N: return
    sig = sig[:N - i]
    music_L[i:i + len(sig)] += sig * g * (1 - pan); music_R[i:i + len(sig)] += sig * g * (1 + pan)

nb = int(DUR / bar) + 1
for b in range(nb):
    root, ch = prog[b % 4]; t0 = b * bar
    # pad
    for k, n in enumerate(ch):
        p = tone(f(n), bar + 0.3, ((1, 1), (2, .25), (3, .08)), a=0.25, d=3.0)
        madd(p, t0, 0.035, pan=(k - 1) * 0.3)
    # bass
    for q in range(4):
        madd(tone(f(root - 24), beat * 0.9, ((1, 1), (2, .3)), a=0.01, d=0.35), t0 + q * beat, 0.16)
    # marimba arpeggio (8ths)
    pat = [0, 1, 2, 1, 0, 2, 1, 2]
    for q in range(8):
        n = ch[pat[q]] + 12 + (12 if q in (5, 7) else 0)
        madd(tone(f(n), 0.4, ((1, 1), (4, .25), (10, .05)), a=0.002, d=0.12), t0 + q * beat / 2, 0.07, pan=(-.35 if q % 2 else .35))
    # kick + shaker
    for q in range(4):
        n = int(0.25 * SR); t = np.arange(n) / SR
        kick = np.sin(2 * np.pi * (50 + 90 * np.exp(-t * 30)) * t) * np.exp(-t * 14)
        madd(kick, t0 + q * beat, 0.28)
    for q in range(8):
        n = int(0.05 * SR); sh = rng.standard_normal(n) * np.exp(-np.arange(n) / SR * 90)
        sh = np.diff(np.concatenate([[0], sh]))  # crude highpass
        madd(sh, t0 + q * beat / 2 + beat / 4, 0.035 if q % 2 else 0.02)

# ducking / volume automation
vol = np.ones(N)
for a, b, g in cfg.get('duck', []):
    i, j = int(a * SR), int(b * SR); vol[i:j] = g
k = int(0.3 * SR); vol = np.convolve(vol, np.ones(k) / k, mode='same')
fade = np.ones(N); fl = int(0.8 * SR); fade[-fl:] = np.linspace(1, 0, fl); fade[:int(.05*SR)] = np.linspace(0, 1, int(.05*SR))
L += music_L * vol * fade; Rr += music_R * vol * fade

# ---------------- sfx ----------------
def sfx_tap():
    n = int(0.06 * SR); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 1800 * t) * 0.6 + rng.standard_normal(n) * 0.3) * np.exp(-t * 120)

def sfx_pop():
    n = int(0.25 * SR); t = np.arange(n) / SR
    fr = 300 + 900 * (1 - np.exp(-t * 25))
    ph = 2 * np.pi * np.cumsum(fr) / SR
    return np.sin(ph) * np.exp(-t * 18)

def sfx_whoosh(length=0.5):
    n = int(length * SR); t = np.arange(n) / SR
    no = rng.standard_normal(n)
    out_ = np.zeros(n); y = 0
    for i in range(n):  # sweeping one-pole lowpass
        a = 0.02 + 0.25 * np.sin(np.pi * i / n)
        y += a * (no[i] - y); out_[i] = y
    return out_ * np.sin(np.pi * t / length) * 2.2

def sfx_success():
    s = np.zeros(int(1.4 * SR))
    for i, n in enumerate([72, 76, 79, 84, 88]):
        tn = tone(f(n), 0.9, ((1, 1), (2, .3), (3, .1)), a=0.003, d=0.35)
        j = int(i * 0.09 * SR); s[j:j + len(tn)] += tn[:len(s) - j]
    return s

def sfx_sad():
    s = np.zeros(int(0.9 * SR))
    for i, n in enumerate([67, 63]):
        tn = tone(f(n), 0.5, ((1, 1), (2, .4), (3, .2)), a=0.01, d=0.25)
        j = int(i * 0.28 * SR); s[j:j + len(tn)] += tn
    return s

def sfx_chime():
    s = np.zeros(int(1.6 * SR))
    for i, n in enumerate([84, 91, 96]):
        tn = tone(f(n), 1.4, ((1, 1), (2.76, .3), (5.4, .1)), a=0.002, d=0.5)
        j = int(i * 0.06 * SR); s[j:j + len(tn)] += tn[:len(s) - j]
    return s

def sfx_bubbles(length=1.0, count=8):
    s = np.zeros(int(length * SR))
    for k in range(count):
        n = int(0.07 * SR); t = np.arange(n) / SR
        f0 = 500 + rng.random() * 900
        ph = 2 * np.pi * np.cumsum(f0 * (1 + 2.5 * t / 0.07)) / SR
        b = np.sin(ph) * np.exp(-t * 50)
        j = int(rng.random() * (length - 0.08) * SR); s[j:j + n] += b
    return s

def sfx_alarm():
    n = int(0.18 * SR); t = np.arange(n) / SR
    return np.sign(np.sin(2 * np.pi * 880 * t)) * 0.25 * np.exp(-t * 8)

G = {'tap': (sfx_tap, .35), 'pop': (sfx_pop, .45), 'whoosh': (sfx_whoosh, .22), 'success': (sfx_success, .3),
     'sad': (sfx_sad, .25), 'chime': (sfx_chime, .22), 'bubbles': (sfx_bubbles, .18), 'alarm': (sfx_alarm, .12)}
for ev in cfg['events']:
    fn, g = G[ev['type']]
    add(fn(), ev['t'], g * ev.get('g', 1), ev.get('pan', 0))

mix = np.stack([L, Rr], 1)
mix = np.tanh(mix * 1.1) * 0.9
pk = np.abs(mix).max(); mix = mix / pk * 0.89
data = (mix * 32767).astype(np.int16)
with wave.open(out, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(data.tobytes())
print('wrote', out, DUR, 's')
