import sys, os, time, json, urllib.request, copy
from z3 import *
from collections import deque

def z3_next(S0, S1):
    s1_local = S0 ^ (S0 << 23)
    s0_local = S1
    ns0 = s0_local
    ns1 = s1_local ^ s0_local ^ LShR(s1_local, 18) ^ LShR(s0_local, 5)
    out = ns1 + s0_local
    return out, ns0, ns1
class Rng:
    def __init__(self, a,b):
        s=[a,b]
        if s==[0,0]: s=[1,2]
        self.s=s
    def next(self):
        s1=self.s[0]; s0=self.s[1]
        self.s[0]=s0
        s1 ^= (s1<<23) & ((1<<64)-1)
        self.s[1] = (s1 ^ s0 ^ (s1>>18) ^ (s0>>5)) & ((1<<64)-1)
        return (self.s[1] + s0) & ((1<<64)-1)
    def below(self,n):
        return (((self.next()>>11) * n) >> 53)

def recover_rng(scores):
    S0 = BitVec('S0',64); S1 = BitVec('S1',64)
    solver = Solver()
    solver.add(Or(S0 != 0, S1 != 0))
    cur0,cur1 = S0,S1
    for sc in scores:
        out,cur0,cur1 = z3_next(cur0,cur1)
        solver.add(LShR(out,12) == BitVecVal(sc,64))
    assert solver.check()==sat
    m=solver.model()
    return m.eval(S0).as_long(), m.eval(S1).as_long()

W=10; H=20
TARGET_LINES=50; MAX_WINDOWS=15; MAX_ACTIONS_PER_WINDOW=64; GARBAGE_EVERY=2; OPENING_BAGS=6; LEAKED_SCORES=4
PIECES="IJLOSTZ"

def base_cells(kind):
    return {
        0:([(0,1),(1,1),(2,1),(3,1)],4),
        1:([(0,0),(0,1),(1,1),(2,1)],3),
        2:([(2,0),(0,1),(1,1),(2,1)],3),
        3:([(1,0),(2,0),(1,1),(2,1)],4),
        4:([(1,0),(2,0),(0,1),(1,1)],3),
        5:([(1,0),(0,1),(1,1),(2,1)],3),
        6:([(0,0),(1,0),(1,1),(2,1)],3),
    }[kind]

def pcells(kind, rot):
    base,n = base_cells(kind)
    c=list(base)
    if kind==3: return c
    for _ in range(rot):
        c=[(n-1-p[1], p[0]) for p in c]
    return c

KICK_JLSTZ = [
    [(0,0),(-1,0),(-1,1),(0,-2),(-1,-2)],
    [(0,0),(1,0),(1,1),(0,-2),(1,-2)],
    [(0,0),(1,0),(1,-1),(0,2),(1,2)],
    [(0,0),(1,0),(1,-1),(0,2),(1,2)],
    [(0,0),(1,0),(1,1),(0,-2),(1,-2)],
    [(0,0),(-1,0),(-1,1),(0,-2),(-1,-2)],
    [(0,0),(-1,0),(-1,-1),(0,2),(-1,2)],
    [(0,0),(-1,0),(-1,-1),(0,2),(-1,2)],
]
KICK_I = [
    [(0,0),(-2,0),(1,0),(-2,-1),(1,2)],
    [(0,0),(-1,0),(2,0),(-1,2),(2,-1)],
    [(0,0),(-1,0),(2,0),(-1,2),(2,-1)],
    [(0,0),(2,0),(-1,0),(2,1),(-1,-2)],
    [(0,0),(2,0),(-1,0),(2,1),(-1,-2)],
    [(0,0),(1,0),(-2,0),(1,-2),(-2,1)],
    [(0,0),(1,0),(-2,0),(1,-2),(-2,1)],
    [(0,0),(-2,0),(1,0),(-2,-1),(1,2)],
]

class Piece:
    __slots__=('kind','rot','x','y')
    def __init__(self,kind,rot,x,y): self.kind=kind; self.rot=rot; self.x=x; self.y=y
    def copy(self): return Piece(self.kind,self.rot,self.x,self.y)
    def key(self): return (self.kind,self.rot,self.x,self.y)

class Game:
    @staticmethod
    def from_state(a,b):
        g=Game.__new__(Game)
        g.board=[[0]*W for _ in range(H)]
        g.rng=Rng(a,b)
        g.queue=[]
        g.scores=[g.rng.next()>>12 for _ in range(LEAKED_SCORES)]
        for _ in range(OPENING_BAGS):
            for p in g.bag(): g.queue.append(p)
        g.deal=''.join(PIECES[k] for k in g.queue)
        g.cur=Piece(0,0,3,0)
        g.lines=0; g.windows=0; g.garbage=0; g.locked=0
        g.status='playing'; g.reason=''
        g.spawn()
        return g
    def bag(self):
        b=[0,1,2,3,4,5,6]
        for i in range(6,0,-1):
            j=self.rng.below(i+1); b[i],b[j]=b[j],b[i]
        return b
    def spawn(self):
        if not self.queue:
            for p in self.bag(): self.queue.append(p)
        kind=self.queue.pop(0)
        self.cur=Piece(kind,0,3,0)
        if not self.fits(self.cur):
            self.status='lost'; self.reason='top-out: no room for the next piece to spawn'
    def fits(self,p):
        for cx,cy in pcells(p.kind,p.rot):
            x,y=p.x+cx,p.y+cy
            if x<0 or x>=W or y<0 or y>=H: return False
            if self.board[y][x]!=0: return False
        return True
    def piece_cells(self,p=None):
        if p is None: p=self.cur
        return [(p.x+cx,p.y+cy) for cx,cy in pcells(p.kind,p.rot)]
    def try_move(self,dx,dy):
        p=self.cur.copy(); p.x+=dx; p.y+=dy
        if self.fits(p): self.cur=p; return True
        return False
    def rotate(self,cw):
        if self.cur.kind==3: return
        from_rot=self.cur.rot
        to=(from_rot+1)%4 if cw else (from_rot+3)%4
        idx=from_rot*2 + (0 if cw else 1)
        table = KICK_I if self.cur.kind==0 else KICK_JLSTZ
        for kx,ky in table[idx]:
            p=Piece(self.cur.kind,to,self.cur.x+kx,self.cur.y-ky)
            if self.fits(p): self.cur=p; return
    def lock(self):
        self.locked+=1
        for x,y in self.piece_cells():
            if 0<=y<H and 0<=x<W: self.board[y][x]=self.cur.kind+1
        cleared=0; y=H-1
        while y>=0:
            if all(self.board[y][x]!=0 for x in range(W)):
                for r in range(y,0,-1): self.board[r]=self.board[r-1][:]
                self.board[0]=[0]*W
                cleared+=1
            else:
                y-=1
        self.lines+=cleared
        if self.lines>=TARGET_LINES: self.status='won'; return
        self.spawn()
    def add_garbage(self):
        hole=self.rng.below(W)
        if any(self.board[0][x]!=0 for x in range(W)):
            self.status='lost'; self.reason='top-out: a garbage row pushed the stack over the top'; return
        for r in range(0,H-1): self.board[r]=self.board[r+1][:]
        row=[8]*W; row[hole]=0; self.board[H-1]=row
        self.garbage+=1
        if not self.fits(self.cur):
            p=self.cur.copy(); p.y-=1
            if self.fits(p): self.cur=p
            else: self.status='lost'; self.reason='top-out: a garbage row crushed the active piece'
    def act(self,ch):
        if self.status!='playing': return
        if ch=='L': self.try_move(-1,0)
        elif ch=='R': self.try_move(1,0)
        elif ch=='X': self.rotate(True)
        elif ch=='Z': self.rotate(False)
        elif ch=='D': self.try_move(0,1)
        elif ch=='H':
            while self.try_move(0,1): pass
            self.lock()
    def end_window(self):
        if self.status!='playing': return
        if not self.try_move(0,1):
            self.lock()
            if self.status!='playing': return
        self.windows+=1
        if self.windows % GARBAGE_EVERY == 0:
            self.add_garbage()
            if self.status!='playing': return
        if self.windows >= MAX_WINDOWS:
            self.status='lost'; self.reason='timeout: the cabinet got bored (all windows used before reaching the target)'
    def clone(self): return copy.deepcopy(self)

def enumerate_landings(g):
    start = g.cur.copy()
    if not g.fits(start): return []
    seen=set(); q=deque()
    def key(p): return (p.rot,p.x,p.y)
    seen.add(key(start)); q.append(start.copy())
    parent={key(start):(None,None,start.copy())}
    while q:
        p=q.popleft()
        for act,dx,dy in [('L',-1,0),('R',1,0)]:
            np=p.copy(); np.x+=dx; np.y+=dy
            k=key(np)
            if g.fits(np) and k not in seen:
                seen.add(k); parent[k]=(key(p),act,np); q.append(np)
        for act,cw in [('X',True),('Z',False)]:
            np=p.copy()
            if np.kind!=3:
                from_rot=np.rot; to=(from_rot+1)%4 if cw else (from_rot+3)%4
                idx=from_rot*2 + (0 if cw else 1)
                table = KICK_I if np.kind==0 else KICK_JLSTZ
                rotated=None
                for kx,ky in table[idx]:
                    cand=Piece(np.kind,to,np.x+kx,np.y-ky)
                    if g.fits(cand): rotated=cand; break
                if rotated is not None:
                    k=key(rotated)
                    if k not in seen:
                        seen.add(k); parent[k]=(key(p),act,rotated); q.append(rotated)
    landings=[]
    for k,(pk,pa,piece) in parent.items():
        land=piece.copy()
        while True:
            down=land.copy(); down.y+=1
            if g.fits(down): land=down
            else: break
        actions=[]; cur=k
        while parent[cur][0] is not None:
            actions.append(parent[cur][1]); cur=parent[cur][0]
        actions.reverse()
        landings.append((''.join(actions)+'H', land))
    uniq={}
    for a,p in landings:
        k=(p.rot,p.x,p.y)
        if k not in uniq or len(a)<len(uniq[k][0]): uniq[k]=(a,p)
    return list(uniq.values())

def board_metrics(board):
    heights=[0]*W
    for x in range(W):
        for y in range(H):
            if board[y][x]!=0:
                heights[x]=H-y; break
    agg=sum(heights)
    holes=0
    for x in range(W):
        block=False
        for y in range(H):
            if board[y][x]!=0: block=True
            elif block: holes+=1
    bump=sum(abs(heights[x]-heights[x+1]) for x in range(W-1))
    row_trans=0
    for y in range(H):
        prev=1
        for x in range(W):
            cur = 1 if board[y][x]!=0 else 0
            if cur!=prev: row_trans+=1
            prev=cur
        if prev==0: row_trans+=1
    max_h=max(heights)
    return agg,holes,bump,row_trans,max_h,heights

def score_board(board, lines_total, cleared_now, won):
    if won: return 10**8
    agg,holes,bump,rt,max_h,heights = board_metrics(board)
    s = 0
    s += lines_total * 200
    s += (cleared_now**2) * 120
    s -= agg * 5
    s -= holes * 90
    s -= bump * 4
    s -= max_h * 12
    s -= rt * 2
    if heights[W-1] > min(heights[:W-1]):
        s -= (heights[W-1] - min(heights[:W-1])) * 2
    return s

def simulate_place(g, act):
    sim=g.clone()
    for ch in act:
        sim.act(ch)
        if sim.status=='lost': return None
        if sim.status=='won': return sim
    if sim.status=='lost': return None
    return sim

def best_placement(g, depth=1, beam=30):
    landings = enumerate_landings(g)
    if not landings: return (-10**9, None)
    candidates=[]
    for act,p in landings:
        sim = simulate_place(g, act)
        if sim is None: continue
        if sim.status=='won': return (10**8, act)
        cleared_now = sim.lines - g.lines
        sc = score_board(sim.board, sim.lines, cleared_now, False)
        candidates.append((sc, act, sim))
    candidates.sort(key=lambda x:-x[0])
    candidates=candidates[:beam]
    if depth<=0 or not candidates:
        return (candidates[0][0], candidates[0][1]) if candidates else (-10**9,None)
    best_sc=-10**9; best_act=None
    for sc,act,sim in candidates:
        if sim.status=='won': return (10**8, act)
        sc2,_ = best_placement(sim, depth-1, beam=10)
        total = sc*0.2 + sc2*0.8
        if total > best_sc: best_sc=total; best_act=act
    if best_act is None and candidates: return (candidates[0][0], candidates[0][1])
    return (best_sc,best_act)

def plan(g, verbose=False):
    g=g.clone()
    windows=[]
    while g.status=='playing' and g.windows < MAX_WINDOWS:
        cur=''; placements=0
        while g.status=='playing' and len(cur) <= MAX_ACTIONS_PER_WINDOW-8 and placements < 30:
            sc, act = best_placement(g, depth=1, beam=25)
            if act is None: break
            if len(cur) + len(act) > MAX_ACTIONS_PER_WINDOW: break
            for ch in act:
                g.act(ch); cur+=ch
                if g.status!='playing': break
            placements+=1
            if g.status=='won': break
        if g.status=='playing': g.end_window()
        windows.append(cur)
        if verbose: print(f'window {len(windows)} lines={g.lines} windows={g.windows} status={g.status} placed={placements} buf={len(cur)}')
        if g.status!='playing': break
    return windows,g

def api_post(path, body):
    data=json.dumps(body).encode()
    req = urllib.request.Request('http://34.100.195.217:8081'+path, data=data, headers={'content-type':'application/json'})
    try:
        r=urllib.request.urlopen(req, timeout=15)
        return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read().decode())

if __name__=='__main__':
    start = api_post('/api/start', {})
    token=start['token']; scores=start['scores']; deal=start['deal']
    print('got session, deal', deal)
    a,b = recover_rng(scores)
    g = Game.from_state(a,b)
    assert g.deal == deal
    windows, gend = plan(g, verbose=True)
    print('PLAN lines', gend.lines, 'status', gend.status, 'reason', gend.reason)
    if gend.status != 'won':
        print('plan did not win, exiting')
        sys.exit(2)
    # submit with timing
    start_time = time.time()
    # we need to respect server timing: window k may be submitted once k*2000ms elapsed
    # send incrementally
    sent = []
    for i,w in enumerate(windows):
        sent.append(w)
        # wait until (i+1)*2s has elapsed since start (approx). But we don't know server's start time.
        # Server uses its own issued time. We started just now; allow a bit of slack.
        target = (i+1)*2.0
        while True:
            elapsed = time.time() - start_time
            if elapsed + 0.6 >= target:
                break
            time.sleep(target - (elapsed + 0.6))
        # submit
        for attempt in range(10):
            res = api_post('/api/play', {'token':token,'windows':sent})
            if res.get('code') == 'too_early':
                print('too early, waiting...')
                time.sleep(1.0)
                continue
            break
        print('submitted', i+1, 'status=', res.get('status'), 'lines=', res.get('lines'), 'windows=', res.get('windows'))
        if res.get('status') == 'won':
            print('FLAG:', res.get('flag'))
            open('/tmp/tetris_flag.txt','w').write(json.dumps(res))
            sys.exit(0)
        if res.get('status') == 'lost':
            print('LOST:', res.get('reason'))
            sys.exit(3)
    print('finished sending but not won?', res)
