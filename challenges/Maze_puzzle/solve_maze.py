#!/usr/bin/env python3
"""Maze_puzzle (misc) solver - Shaastra 2027 Round 2.

Connects to the live maze service, explores with DFS over a single TCP
connection, backtracks on dead ends, marks trap rooms (which end the run)
and reconnects to continue. Prints the path and flag when the exit is found.

Usage:
    python3 solve_maze.py                # solve (reuses /tmp/maze_state.json)
    python3 solve_maze.py --reset        # forget learned traps and start over

Service: nc 34.14.161.157 5002
"""

import json
import os
import socket
import sys
import time

HOST, PORT = "34.14.161.157", 5002
OPP = {"w": "s", "s": "w", "a": "d", "d": "a"}
DIRS = ["w", "d", "s", "a"]  # exploration order
STATE_FILE = "/tmp/maze_state.json"


def load_state():
    if os.path.exists(STATE_FILE):
        return json.load(open(STATE_FILE))
    return {"trap_paths": [], "flag": None}


def save_state(st):
    json.dump(st, open(STATE_FILE, "w"))


def has_flag(t):
    return "shaastra{" in t.lower()


def is_dead(t):
    low = t.lower()
    return any(
        m in low
        for m in [
            "dead",
            "died",
            "trap",
            "game over",
            "end your run",
            "wrong turn",
            "you lose",
            "fell",
            "spike",
            "pit",
            "killed",
            "crushed",
            "lava",
            "you're trapped",
        ]
    )


def is_blocked(t):
    low = t.lower()
    return ("blocked" in low or "wall" in low) and "moved" not in low


def is_moved(t):
    return "moved" in t.lower()


def room_line(t):
    lines = [l.strip() for l in t.strip().splitlines() if l.strip() and l.strip().lower() != "move>"]
    return lines[-1] if lines else t.strip()


class Conn:
    def __init__(self):
        self.s = socket.create_connection((HOST, PORT), timeout=10)
        self.dead = False

    def recv_until_prompt(self, timeout=4):
        self.s.settimeout(timeout)
        data = b""
        start = time.time()
        while time.time() - start < timeout:
            try:
                chunk = self.s.recv(8192)
                if not chunk:
                    self.dead = True
                    return data.decode(errors="replace")
                data += chunk
                text = data.decode(errors="replace")
                low = text.lower()
                if "shaastra{" in low or "move>" in low or is_dead(text):
                    time.sleep(0.05)
                    self.s.settimeout(0.15)
                    try:
                        while True:
                            c = self.s.recv(4096)
                            if not c:
                                break
                            data += c
                    except Exception:
                        pass
                    return data.decode(errors="replace")
            except socket.timeout:
                if data:
                    text = data.decode(errors="replace")
                    if "move>" in text.lower() or "shaastra{" in text.lower() or is_dead(text):
                        return text
                continue
            except Exception:
                self.dead = True
                return data.decode(errors="replace")
        return data.decode(errors="replace")

    def send(self, d):
        self.s.sendall((d + "\n").encode())

    def close(self):
        try:
            self.s.close()
        except Exception:
            pass


def solve():
    st = load_state()
    trap_paths = set(tuple(x) for x in st.get("trap_paths", []))

    for attempt in range(200):
        conn = Conn()
        banner = conn.recv_until_prompt()
        if not banner:
            conn.close()
            time.sleep(0.5)
            continue
        if has_flag(banner):
            print(banner)
            return banner

        path = []
        stack = [{"came_from": None, "tried": set()}]
        restarted = False

        while stack and not conn.dead:
            frame = stack[-1]
            moved = False
            for d in DIRS:
                if d in frame["tried"]:
                    continue
                if d == frame["came_from"]:
                    frame["tried"].add(d)
                    continue
                next_path = tuple(path + [d])
                if next_path in trap_paths:
                    frame["tried"].add(d)
                    continue
                frame["tried"].add(d)
                conn.send(d)
                resp = conn.recv_until_prompt(timeout=4)
                print(f"{'  ' * len(path)}{d} -> {room_line(resp)}")
                if has_flag(resp):
                    path.append(d)
                    print("\nFLAG:", resp.strip())
                    print("PATH:", "".join(path))
                    st["flag"] = resp.strip()
                    st["trap_paths"] = [list(x) for x in trap_paths]
                    save_state(st)
                    conn.close()
                    return resp.strip()
                if conn.dead or is_dead(resp):
                    print(f"  [trap/dead] marking path {''.join(next_path)}; reconnecting")
                    trap_paths.add(next_path)
                    st["trap_paths"] = [list(x) for x in trap_paths]
                    save_state(st)
                    conn.close()
                    restarted = True
                    break
                if is_blocked(resp):
                    continue
                if is_moved(resp) or "move>" in resp.lower():
                    path.append(d)
                    stack.append({"came_from": OPP[d], "tried": set()})
                    moved = True
                    break
            if restarted:
                break
            if moved:
                continue
            if len(path) == 0:
                print("Explored whole reachable maze; no flag found.")
                conn.close()
                return None
            back_dir = OPP[path[-1]]
            conn.send(back_dir)
            resp = conn.recv_until_prompt(timeout=4)
            if has_flag(resp):
                print("FLAG:", resp.strip())
                conn.close()
                return resp.strip()
            if conn.dead or is_dead(resp):
                conn.close()
                restarted = True
                break
            path.pop()
            stack.pop()

        if not restarted:
            conn.close()
            break
    return None


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--reset":
        if os.path.exists(STATE_FILE):
            os.remove(STATE_FILE)
        print("reset state")
    solve()
