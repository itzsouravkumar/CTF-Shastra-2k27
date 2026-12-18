#!/usr/bin/env python3
"""Quorum (crypto) solver - Shaastra 2027 Round 2.

Setup (from quorum.py):
- 32-byte vault key split byte-at-a-time via Shamir SSS over GF(2^8) (AES poly).
- threshold t=3, custodians x in {1,2,3,4,5}. f(0) = key byte.
- shares re-dealt every hour (fresh random coeffs) but the vault key stays the same.
- v1.2 fix: coeffs = [byte] + [1 + secrets.randbelow(255) for _ in range(t-1)]
  so the degree-1 and degree-2 coefficients are NEVER 0 (in {1..255}).

We only have Meera (x=2) and Kabir (x=5) shares for 1080 hours (same key).
For each byte/hour: y1 = k + a*x1 + b*x1^2, y2 = k + a*x2 + b*x2^2 in GF(2^8),
with unknowns k (constant across hours), a_h,b_h (fresh per hour, but != 0).

Attack: for a guess of k (0..255), solve the 2x2 linear system for (a_h,b_h).
A wrong k yields random-looking (a_h,b_h); P(nonzero over all 1080 hours) ~ (255/256)^(2160) ~ 0.00021.
Filter across 1080 hours -> unique k per byte. Then AES-GCM decrypt vault.enc.

Usage:
    python3 solve_quorum.py
"""

from pathlib import Path
from Crypto.Cipher import AES

HERE = Path(__file__).resolve().parent

# --- GF(2^8), AES polynomial 0x11B ---
def gmul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a <<= 1
        if a & 0x100:
            a ^= 0x11B
        b >>= 1
    return r & 0xFF

# multiplicative inverses (a^254 = a^-1 in GF(256))
inv = [0] * 256
for a in range(1, 256):
    r = 1
    for _ in range(254):
        r = gmul(r, a)
    inv[a] = r

def ginv(a):
    if a == 0:
        raise ZeroDivisionError
    return inv[a]

# Fixed custodians
X1, X2 = 2, 5  # Meera, Kabir

# Precompute inverse of M = [[x1, x1^2],[x2, x2^2]] so [a,b]^T = M^-1 * [y1^k, y2^k]^T
x1sq, x2sq = gmul(X1, X1), gmul(X2, X2)
det = gmul(X1, x2sq) ^ gmul(x1sq, X2)
det_inv = ginv(det)
# M^-1 = (1/det) * [[x2^2, x1^2],[x2, x1]]
MINV = ((gmul(x2sq, det_inv), gmul(x1sq, det_inv)),
        (gmul(X2, det_inv),   gmul(X1, det_inv)))


def solve_ab(y1, y2, k):
    r1, r2 = y1 ^ k, y2 ^ k
    a = gmul(MINV[0][0], r1) ^ gmul(MINV[0][1], r2)
    b = gmul(MINV[1][0], r1) ^ gmul(MINV[1][1], r2)
    return a, b


def load_shares(name):
    shares = {}
    for line in (HERE / name).read_text().splitlines():
        if not line or line.startswith('hour'):
            continue
        h, _x, sh = line.split(',')
        shares[int(h)] = bytes.fromhex(sh)
    return shares


def main():
    meera = load_shares('shares_meera.csv')
    kabir = load_shares('shares_kabir.csv')
    hours = sorted(meera.keys())
    print(f'hours: {len(hours)} (x1={X1}, x2={X2})')

    key = bytearray(32)
    for i in range(32):
        y1s = [meera[h][i] for h in hours]
        y2s = [kabir[h][i] for h in hours]
        cand = []
        for k in range(256):
            ok = True
            for y1, y2 in zip(y1s, y2s):
                a, b = solve_ab(y1, y2, k)
                if a == 0 or b == 0:  # v1.2 guarantees nonzero coeffs
                    ok = False
                    break
            if ok:
                cand.append(k)
        assert len(cand) == 1, f'byte {i} ambiguous: {cand}'
        key[i] = cand[0]
        print(f'byte {i:02d}: 0x{cand[0]:02x}')

    key = bytes(key)
    print('key:', key.hex())

    blob = (HERE / 'vault.enc').read_bytes()
    nonce, tag, ct = blob[:12], blob[12:28], blob[28:]
    pt = AES.new(key, AES.MODE_GCM, nonce=nonce).decrypt_and_verify(ct, tag)
    print(pt.decode())


if __name__ == '__main__':
    main()
