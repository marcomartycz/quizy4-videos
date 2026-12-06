"""musik.py – spannende Quiz-Musik (Moll, 128 BPM, pulsierender Bass, Staccato-Ostinato, Ticken, Riser alle 8 Takte)."""
import numpy as np
import quiz_v2 as v2
SR = 44100
def spannung(total):
    add, tone, env = v2.add, v2.tone, v2.env
    n = int(total * SR) + SR; out = np.zeros(n); r = np.random.default_rng(7)
    beat = 60 / 128; hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    prog = [(50, [62, 65, 69]), (46, [62, 65, 70]), (43, [62, 67, 70]), (45, [61, 64, 69])]   # Dm Bb Gm A
    bar, t0 = 0, 0.0
    while t0 < total + 0.5:
        root, ch = prog[bar % 4]
        for b in range(4):
            tb = t0 + b * beat
            if b in (0, 2) or (b == 3 and bar % 2):                                                   # Kick
                k = np.arange(int(.22 * SR)) / SR
                add(out, np.sin(2 * np.pi * (45 + 80 * np.exp(-k * 30)) * k) * env(len(k), .002, 14) * .5, tb)
            if b == 3:
                nz = r.normal(0, 1, int(.18 * SR)); nz -= np.convolve(nz, np.ones(10) / 10, "same"); add(out, nz * env(len(nz), .001, 18) * .12, tb)
            for h in range(2):                                                                       # Ticken
                nz = np.diff(r.normal(0, 1, int(.03 * SR) + 1)); add(out, nz * env(len(nz), .001, 90) * (.06 if h else .035), tb + h * beat / 2)
            for h in range(2):                                                                       # Bass-Puls
                add(out, tone(hz(root - 12), beat * .42, 10, .30, ((1, 1), (2, .5), (3, .2))), tb + h * beat / 2)
            for s in range(4):                                                                       # Staccato-Ostinato
                m_ = ch[(b * 4 + s) % 3] + (0 if s % 2 else -12)
                add(out, tone(hz(m_), .14, 26, .075, ((1, 1), (2, .5), (3, .33), (4, .2), (5, .12))), tb + s * beat / 4)
        if bar % 8 == 7:                                                                             # Riser
            L = int(4 * beat * SR); k = np.arange(L) / SR; nz = r.normal(0, 1, L)
            nz = np.convolve(nz, np.ones(4) / 4, "same") * (k / k[-1]) ** 2 * .10
            add(out, nz + np.sin(2 * np.pi * (300 + 500 * (k / k[-1]) ** 2) * k) * (k / k[-1]) ** 2 * .03, t0)
        bar += 1; t0 += 4 * beat
    out = out[:int(total * SR)]
    return out / (np.abs(out).max() + 1e-9) * 0.6
