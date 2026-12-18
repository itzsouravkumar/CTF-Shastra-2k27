#!/usr/bin/env python3
"""Bananino (misc) solver - Shaastra 2027 Round 2.

Reverse-engineered from the stripped x86-64 ELF (no network needed).

Checks (from disassembly, main @ 0x123c):
  - input length == 12
  - each char is '0'-'9' or 'A'-'Z' (validator @ 0x1209)
  - pair constraint for i in 0..10: (3*key[i] + key[i+1]) & 0xFF == table[i]
      table (rodata @ 0x2020, 11 bytes): 29 ef 35 eb 49 2c e6 1b ea 31 24
  - XOR of all 12 key bytes == 0x09
On success it prints the flag by decrypting a 32-byte blob (rodata @ 0x2040):
      out[i] = enc[i] ^ key[i % 12] ^ (7*i)

Usage:
    python3 solve_bananino.py
"""

TABLE = bytes.fromhex("29 ef 35 eb 49 2c e6 1b ea 31 24")  # 11 bytes
ENC = bytes.fromhex(
    "01 5c 39 47 3d 04 6b 1d 77 1a 32 7b 59 0f 07 34 "
    "7d 49 79 a3 8b ae 82 83 c9 c3 84 bf ec e2 98 e9"
)  # 32 bytes

ALLOWED = [c for c in range(256) if (0x41 <= c <= 0x5A) or (0x30 <= c <= 0x39)]
ALLOWED_SET = set(ALLOWED)


def find_keys():
    sols = []
    path = [0] * 12

    def dfs(i):
        if i == 12:
            x = 0
            for b in path:
                x ^= b
            if x == 0x09:
                sols.append(bytes(path))
            return
        if i == 0:
            for c in ALLOWED:
                path[0] = c
                dfs(1)
        else:
            need = (TABLE[i - 1] - 3 * path[i - 1]) & 0xFF
            if need in ALLOWED_SET:
                path[i] = need
                dfs(i + 1)

    dfs(0)
    return sols


def decrypt(key: bytes) -> str:
    return bytes((7 * i) ^ ENC[i] ^ key[i % 12] for i in range(len(ENC))).decode()


def main():
    keys = find_keys()
    print(f"valid keys ({len(keys)}):")
    for k in keys:
        print("  ", k.decode())
        print("  flag:", decrypt(k))


if __name__ == "__main__":
    main()
