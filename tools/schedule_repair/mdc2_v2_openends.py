"""MDC2 v2: close the open ends on the room sequences.

Within a room the activity id suffix is the intended sequence. Checked against
the file's own logic first: 2,395 in-room ties run low suffix to high and only
85 run the other way, all of them in the submittal and site utility groups
where id order is not sequence. Those groups are excluded here.

So a row with no predecessor gets the nearest lower numbered row in its room,
a row with no successor gets the nearest higher numbered row, and the last row
in a room feeds that phase's Level 3 Commissioning Start. The phase comes from
the file's own WBS branch, which is authoritative and settles the five
generator rooms the tracker is ambiguous on.

Nothing is removed. Every tie here is an addition.
"""
import sys, re, collections, copy
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SRC, DST = sys.argv[1], sys.argv[2]
# groups whose id order is not the work order, left alone
SKIP_GROUP = re.compile(r'^MDC2\.(LLE\.SUB|REM\.SUB|EXT\.SUT|SUB\.SD|DSG|PMT|VDC|SFT)\.')
# milestones that are genuinely the end of the line
TERMINAL = {'MDC2.MIL.1070','MDC2.MIL.1320','MDC2.MIL.1250','MDC2.MIL.PH1.1040',
            'MDC2.MIL.PH2.9050','MDC2.MIL.PH3.9050','MDC2.MIL.PH1.1060',
            'MDC2.MIL.PH2.9040','MDC2.MIL.PH3.9040'}
CX = {'Phase 1':'MDC2.MIL.PH1.1000','Phase 2':'MDC2.MIL.PH2.9000','Phase 3':'MDC2.MIL.PH3.9000'}

def main():
    p = load_xml(SRC)
    byid = {a.activity_id: a for a in p.activities}
    byuid = {a.uid: a for a in p.activities}
    W = {w.uid: w for w in p.wbs_nodes}
    def branch(a):
        w = W.get(a.wbs_uid); names = []
        while w is not None: names.append(w.name); w = W.get(w.parent_uid)
        for n in names:
            for k in CX:
                if n.startswith(k): return k
        return None
    def room(a):
        i = (a.activity_id or '').split('.')
        return '.'.join(i[:-1]) if len(i) >= 4 else None
    def num(a):
        s = (a.activity_id or '').split('.')[-1]
        return int(s) if s.isdigit() else None

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    fin0 = max((a.early_finish or '' for a in p.activities))
    rel0 = len(p.relations)

    rooms = collections.defaultdict(list)
    for a in p.activities:
        r = room(a)
        if r and num(a) is not None and not SKIP_GROUP.match(a.activity_id or ''):
            rooms[r].append(a)
    for r in rooms: rooms[r].sort(key=num)

    pre = collections.defaultdict(list); suc = collections.defaultdict(list)
    for r in p.relations:
        pre[r.successor_uid].append(r); suc[r.predecessor_uid].append(r)
    have = {(r.predecessor_uid, r.successor_uid) for r in p.relations}

    nextR = max(int(r.uid) for r in p.relations if str(r.uid).isdigit()) + 1
    added = []; refused = []
    fwd = collections.defaultdict(set)
    for r in p.relations: fwd[r.predecessor_uid].add(r.successor_uid)
    def reaches(src, dst):
        # is dst downstream of src already
        seen = {src}; stack = [src]
        while stack:
            x = stack.pop()
            for y in fwd.get(x, ()):
                if y == dst: return True
                if y not in seen: seen.add(y); stack.append(y)
        return False
    def tie(a, b, why):
        nonlocal nextR
        if (a.uid, b.uid) in have or a.uid == b.uid: return False
        # a -> b closes a loop when a is already downstream of b. Some rooms
        # carry reverse ties of their own, and those stay as they are.
        if reaches(b.uid, a.uid):
            refused.append((a.activity_id, b.activity_id, why)); return False
        r = copy.deepcopy(p.relations[0]); r.uid = str(nextR); nextR += 1
        r.predecessor_uid = a.uid; r.successor_uid = b.uid
        r.type = 'Finish to Start'; r.lag = 0.0
        p.relations.append(r); have.add((a.uid, b.uid)); fwd[a.uid].add(b.uid)
        added.append((a.activity_id, b.activity_id, why)); return True

    n_pre = n_suc = n_cx = 0
    skipped_cx = []
    for rm, v in rooms.items():
        for i, a in enumerate(v):
            # a row that has not started and has no predecessor takes the one before it
            if not pre[a.uid] and not a.actual_start and i > 0:
                if tie(v[i-1], a, 'room order, missing predecessor'): n_pre += 1
            # a row with no successor takes the one after it
            if not suc[a.uid] and a.activity_id not in TERMINAL:
                if i < len(v) - 1:
                    if tie(a, v[i+1], 'room order, missing successor'): n_suc += 1
                else:
                    ph = branch(a); m = byid.get(CX.get(ph, ''))
                    if m is not None and m.uid != a.uid:
                        if tie(a, m, 'last in room, into Level 3 Cx start'): n_cx += 1
                    else:
                        skipped_cx.append(a)
    print(f'added: {n_pre} missing predecessors, {n_suc} missing successors, '
          f'{n_cx} last-in-room into Level 3 Cx start')
    print(f'ties refused because they would close a loop: {len(refused)}')
    for x in refused[:10]: print(f'   {x[0]:24} -> {x[1]:24} {x[2]}')
    print(f'last-in-room rows with no phase branch to tie into: {len(skipped_cx)}')
    for a in skipped_cx[:8]: print(f'   {a.activity_id:24} {a.name[:52]}')

    # cycle check, Tarjan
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
    if bad:
        for c in bad[:3]: print('   ', [byuid[u].activity_id for u in c[:8]])
    assert not bad

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    fin = max((a.early_finish or '' for a in p.activities))
    pre2 = collections.defaultdict(int); suc2 = collections.defaultdict(int)
    for r in p.relations: pre2[r.successor_uid] += 1; suc2[r.predecessor_uid] += 1
    print(f'\nrelations {rel0} -> {len(p.relations)}')
    print(f'open ends: no successor {sum(1 for a in p.activities if not suc2[a.uid] and not a.actual_finish)}, '
          f'no predecessor {sum(1 for a in p.activities if not pre2[a.uid] and not a.actual_start)}')
    print(f'finish {fin0} -> {fin}')
    for k, v in sorted(CX.items()):
        a = byid[v]; print(f'  {k} Level 3 Cx start {a.early_finish}')
    for mid in ('MDC2.MIL.PH1.1060','MDC2.MIL.PH2.9040','MDC2.MIL.PH3.9040'):
        a = byid.get(mid)
        if a: print(f'  {a.name[:40]:42} {a.early_finish}')
    write_p6_xml(p, DST)
    print(f'wrote {DST}')

main()
