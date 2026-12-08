"""MDC2 v3: close the front end, and wire the generator high steel as crew flow.

Two kinds of row are left with no predecessor after v2.

The sixteen 'Install High Steel (Gen NNN)' rows are first in their room and
staggered about a week apart in a single order, which is one crew walking the
generator rooms. An FS chain would turn that walk into a serial line, so they
get Start to Start with the lag each pair already carries. Dates are preserved
and the walk now moves as one.

Everything else still open at the front is a room's first row, most of it other
trade work such as Overhead Rough In Fire Protection. Those hang off Finish
Precast, which is complete as of 2026-08-07, so the tie closes the open end
without moving a single date.
"""
import sys, re, collections, copy, datetime as dt
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SRC, DST = sys.argv[1], sys.argv[2]
PRECAST = 'MDC2.MIL.1390'

def wd(a, b):
    """working days between two dates, Mon-Fri"""
    n, c = 0, a
    step = 1 if b >= a else -1
    while c != b:
        c += dt.timedelta(days=step)
        if c.weekday() < 5: n += step
    return n

def main():
    p = load_xml(SRC)
    byid = {a.activity_id: a for a in p.activities}
    byuid = {a.uid: a for a in p.activities}
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    fin0 = max((a.early_finish or '' for a in p.activities))
    rel0 = len(p.relations)
    dates0 = {a.activity_id: (a.early_start, a.early_finish) for a in p.activities}

    pre = collections.defaultdict(int)
    for r in p.relations: pre[r.successor_uid] += 1
    have = {(r.predecessor_uid, r.successor_uid) for r in p.relations}
    fwd = collections.defaultdict(set)
    for r in p.relations: fwd[r.predecessor_uid].add(r.successor_uid)
    def reaches(src, dst):
        seen = {src}; stack = [src]
        while stack:
            x = stack.pop()
            for y in fwd.get(x, ()):
                if y == dst: return True
                if y not in seen: seen.add(y); stack.append(y)
        return False
    nextR = max(int(r.uid) for r in p.relations if str(r.uid).isdigit()) + 1
    added = []; refused = []
    def tie(a, b, typ, lag, why):
        nonlocal nextR
        if (a.uid, b.uid) in have or a.uid == b.uid: return False
        if reaches(b.uid, a.uid):
            refused.append((a.activity_id, b.activity_id, why)); return False
        r = copy.deepcopy(p.relations[0]); r.uid = str(nextR); nextR += 1
        r.predecessor_uid = a.uid; r.successor_uid = b.uid
        r.type = typ; r.lag = float(lag)
        p.relations.append(r); have.add((a.uid, b.uid)); fwd[a.uid].add(b.uid)
        added.append((a.activity_id, b.activity_id, typ, lag/8.0, why)); return True

    def D(s):
        try: return dt.date.fromisoformat(str(s)[:10])
        except Exception: return None

    # 1. the generator high steel crew walk, Start to Start with its own stagger
    hs = [a for a in p.activities
          if re.match(r'MDC2\.GEN\.\d{3}\.', a.activity_id or '')
          and 'Install High Steel' in (a.name or '')
          and not pre[a.uid] and not a.actual_start]
    hs.sort(key=lambda a: (a.early_start or ''))
    print(f'generator high steel rows with no predecessor: {len(hs)}')
    n_hs = 0
    for i in range(len(hs) - 1):
        s0, s1 = D(hs[i].early_start), D(hs[i+1].early_start)
        if not s0 or not s1: continue
        lag = max(0, wd(s0, s1)) * 8.0
        if tie(hs[i], hs[i+1], 'Start to Start', lag, 'generator high steel crew walk'):
            n_hs += 1
    print(f'  crew walk ties added: {n_hs}  '
          f'lags {sorted(set(round(x[3]) for x in added))[:12]} working days')

    # 2. everything still open at the front hangs off Finish Precast
    pc = byid[PRECAST]
    pre = collections.defaultdict(int)
    for r in p.relations: pre[r.successor_uid] += 1
    front = [a for a in p.activities
             if not pre[a.uid] and not a.actual_start and a.uid != pc.uid]
    n_pc = 0
    for a in front:
        if tie(pc, a, 'Finish to Start', 0.0, 'first in room, off Finish Precast'):
            n_pc += 1
    print(f'front end rows tied off Finish Precast ({pc.actual_finish}): {n_pc} '
          f'of {len(front)}')

    # 3. a tie off a complete milestone must not pull a row forward. Anything
    # that gained a predecessor here keeps the start it already had, by a
    # Start On or After constraint, so closing the open end changes no date.
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    gained = {x[1] for x in added}
    pinned = 0
    for a in p.activities:
        if a.activity_id not in gained or a.actual_start: continue
        was = dates0.get(a.activity_id, (None, None))[0]
        now = a.early_start
        if was and now and str(now)[:10] < str(was)[:10] and not a.constraint_type:
            a.constraint_type = 'Start On or After'
            a.constraint_date = str(was)[:10]
            pinned += 1
    print(f'rows pinned to the start they already had: {pinned}')

    print(f'ties refused as loop closing: {len(refused)}')
    for x in refused[:6]: print(f'   {x[0]:24} -> {x[1]:24} {x[2]}')

    # cycle check
    g = collections.defaultdict(list)
    for r in p.relations: g[r.predecessor_uid].append(r.successor_uid)
    idx = {}; low = {}; on = {}; st = []; cnt = [0]; bad = []
    for root in list(g):
        if root in idx: continue
        work = [(root, iter(g[root]))]
        idx[root] = low[root] = cnt[0]; cnt[0] += 1; st.append(root); on[root] = True
        while work:
            x, it = work[-1]; adv = False
            for w in it:
                if w not in idx:
                    idx[w] = low[w] = cnt[0]; cnt[0] += 1
                    st.append(w); on[w] = True
                    work.append((w, iter(g[w]))); adv = True; break
                elif on.get(w): low[x] = min(low[x], idx[w])
            if adv: continue
            work.pop()
            if work: low[work[-1][0]] = min(low[work[-1][0]], low[x])
            if low[x] == idx[x]:
                comp = []
                while True:
                    w = st.pop(); on[w] = False; comp.append(w)
                    if w == x: break
                if len(comp) > 1: bad.append(comp)
    print(f'cycles: {len(bad)}')
    assert not bad, [[byuid[u].activity_id for u in c[:6]] for c in bad[:2]]

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    fin = max((a.early_finish or '' for a in p.activities))
    moved = [(k, dates0[k], (a.early_start, a.early_finish))
             for k, a in ((x.activity_id, x) for x in p.activities)
             if k in dates0 and dates0[k] != (a.early_start, a.early_finish)]
    print(f'\nrelations {rel0} -> {len(p.relations)}   added {len(added)}')
    print(f'activities whose dates moved: {len(moved)}')
    for k, o, n in moved[:8]: print(f'   {k:24} {o[0]}..{o[1]}  ->  {n[0]}..{n[1]}')
    pre2 = collections.defaultdict(int); suc2 = collections.defaultdict(int)
    for r in p.relations: pre2[r.successor_uid] += 1; suc2[r.predecessor_uid] += 1
    print(f'open ends: no successor '
          f'{sum(1 for a in p.activities if not suc2[a.uid] and not a.actual_finish)}, '
          f'no predecessor '
          f'{sum(1 for a in p.activities if not pre2[a.uid] and not a.actual_start)}')
    print(f'finish {fin0} -> {fin}')
    ty = collections.Counter(r.type for r in p.relations)
    print('relation types now:', dict(ty))
    for mid in ('MDC2.MIL.PH1.1060','MDC2.MIL.PH2.9040','MDC2.MIL.PH3.9040'):
        a = byid.get(mid)
        if a: print(f'  {a.name[:40]:42} {a.early_finish}')
    write_p6_xml(p, DST)
    print(f'wrote {DST}')

main()
