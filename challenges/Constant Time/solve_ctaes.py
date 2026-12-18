#!/usr/bin/env python3
"""Constant Time (crypto) solver - Shaastra 2027 Round 2.

The modified AES S-box is only the affine transform (no GF(2^8) inverse):
    sbox(x) = x ^ rotl(x,1) ^ rotl(x,2) ^ rotl(x,3) ^ rotl(x,4) ^ 0x63
This is affine over GF(2), so the whole "AES" becomes an affine map:
    C = A(P) * K_bits ^ b(P)
Given a known plaintext/ciphertext pair (memo.txt / memo.txt.enc) encrypted
with the same key as vault.txt.enc, we recover the 128-bit key by solving a
linear system over GF(2), then decrypt the vault.

Usage:
    python3 solve_ctaes.py
"""

from pathlib import Path
from ctaes import expand_key, encrypt_block, decrypt_ecb

HERE = Path(__file__).resolve().parent
memo = (HERE / "memo.txt").read_bytes()
memo_enc = (HERE / "memo.txt.enc").read_bytes()
vault_enc = (HERE / "vault.txt.enc").read_bytes()

# PKCS#7 pad memo to match encrypt_ecb
pad = 16 - len(memo) % 16
memo_padded = memo + bytes([pad]) * pad
P0, C0 = memo_padded[:16], memo_enc[:16]


def block_to_bits(b):
    return [(byte >> (7 - i)) & 1 for byte in b for i in range(8)]


def bits_to_block(bits):
    out = bytearray(16)
    for i, bit in enumerate(bits):
        if bit:
            out[i // 8] |= 1 << (7 - (i % 8))
    return bytes(out)


def xor_bits(a, b):
    return [x ^ y for x, y in zip(a, b)]


def enc_with_key(key_bytes):
    return encrypt_block(P0, expand_key(key_bytes))


# g(K) = Enc_K(P0) is affine: g(K) = M*K ^ g(0)
b0 = block_to_bits(enc_with_key(bytes(16)))
# columns of M: M*e_j = g(e_j) ^ g(0)
M_cols = []
for j in range(128):
    key = bytearray(16)
    key[j // 8] |= 1 << (7 - (j % 8))
    M_cols.append(xor_bits(block_to_bits(enc_with_key(bytes(key))), b0))

rhs = xor_bits(block_to_bits(C0), b0)

# Build augmented matrix rows over GF(2): row i holds (M_i,: , rhs_i)
rows = []
for i in range(128):
    mask = 0
    for j in range(128):
        if M_cols[j][i]:
            mask |= 1 << (127 - j)
    rows.append([mask, rhs[i]])

# Gaussian elimination
r = 0
pivot_col = [-1] * 128
for c in range(128):
    bit = 1 << (127 - c)
    piv = next((i for i in range(r, 128) if rows[i][0] & bit), None)
    if piv is None:
        continue
    rows[r], rows[piv] = rows[piv], rows[r]
    pivot_col[r] = c
    for i in range(128):
        if i != r and (rows[i][0] & bit):
            rows[i][0] ^= rows[r][0]
            rows[i][1] ^= rows[r][1]
    r += 1
print("rank:", r)

sol = [0] * 128
for i in range(r):
    sol[pivot_col[i]] = rows[i][1]
key = bits_to_block(sol)
print("key:", key.hex())

# verify against all memo blocks
rk = expand_key(key)
ok = all(
    encrypt_block(memo_padded[i:i+16], rk) == memo_enc[i:i+16]
    for i in range(0, len(memo_padded), 16)
)
print("memo verifies:", ok)

vault = decrypt_ecb(vault_enc, key)
print(vault.decode())
