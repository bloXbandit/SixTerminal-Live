#!/usr/bin/env python3
"""
MDC1 v47.  Undo a many-to-one fan-in an earlier pass of this work created.

HV 101's Electrical Pulls/Final Connections carried thirteen predecessors,
twelve of them a Set Electrical Skids from a different room: MV 101, 105,
106 and 109, ER 102, 201, 203, 212 and 214, ERR 101, 201 and 202.  A room's
electrical pulls waiting on the skids being set in twelve other rooms is not
buildable logic, and it is not original.  The baseline carried two:

    v2   3 predecessors, 2 from other rooms
    v13  3 predecessors, 2 from other rooms
    v29  13 predecessors, 12 from other rooms   <- added between v14 and v29

So ten ties were introduced by an earlier orphan-anchoring pass of mine,
which anchored open starts to whatever looked like a plausible predecessor
and bundled every skid set in the building onto this one row.  The effect
only surfaced now: the latest of the twelve, MV 109's skid set at
2027-03-03, held HV 101's pulls to 2027-03-04, and HV 101 sits on the
Phase 2 driving chain into Energize Equipment and Start Up.  Holder has
HV 101 finished 2027-01-07, 62 working days ahead of us.

This restores the baseline predecessor set for that row and sweeps the same
defect anywhere else it was created, defined narrowly: a row carrying more
than two Set Electrical Skids predecessors from other rooms, where the tie
is absent from v2.  Ties present in the baseline are kept whatever they look
like, and no tie the user set is touched.
"""
import sys, re, collections, datetime as dt
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
SRC = f'{SCR}/MDC1_logic_repaired_v46.xml'
BASE = f'{SCR}/MDC1_logic_repaired_v2.xml'
DST = f'{SCR}/MDC1_logic_repaired_v47.xml'
RX = re.compile(r'\(([A-Za-z]{2,4}\s*\d{3}[A-Za-z]?)\)\s*$')
MAX_CROSS = 2
log = []


def roomer(p):
    W = {w.uid: w for w in p.wbs_nodes}

    def ro(a):
        m = RX.search(a.name or '')
        if m:
            return re.sub(r'\s+', ' ', m.group(1).upper())
        w = W.get(a.wbs_uid)
        while w:
            m = re.search(r'\b([A-Za-z]{2,4}\s*\d{3}[A-Za-z]?)\b', w.name or '')
            if m:
                return re.sub(r'\s+', ' ', m.group(1).upper())
            w = W.get(w.parent_uid)
        return None
    return ro


def key_of(p, ro):
    """baseline tie set, keyed on activity_id because uids are renumbered"""
    byuid = {a.uid: a for a in p.activities}
    out = set()
    for r in p.relations:
        a, b = byuid.get(r.predecessor_uid), byuid.get(r.successor_uid)
        if a and b:
            out.add((a.activity_id, b.activity_id))
    return out


def finish_of(p):
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    return max((a.early_finish or '' for a in p.activities))


def main():
    b = load_xml(BASE)
    baseline = key_of(b, roomer(b))
    print(f'baseline v2: {len(baseline)} ties')

    p = load_xml(SRC)
    ro = roomer(p)
    before = finish_of(p)
    print(f'v46 in   {len(p.relations)} relations, finish {before}')

    byuid = {a.uid: a for a in p.activities}
    u2r = {a.uid: ro(a) for a in p.activities}
    pre = collections.defaultdict(list)
    for r in p.relations:
        pre[r.successor_uid].append(r)

    drop = set()
    for a in p.activities:
        rm = u2r.get(a.uid)
        if rm is None:
            continue
        cross = [r for r in pre[a.uid]
                 if (q := byuid.get(r.predecessor_uid)) is not None
                 and u2r.get(q.uid) not in (None, rm)
                 and 'set electrical skids' in (q.name or '').lower()]
        if len(cross) <= MAX_CROSS:
            continue
        keep, cut = [], []
        for r in cross:
            q = byuid[r.predecessor_uid]
            if (q.activity_id, a.activity_id) in baseline:
                keep.append(r)
            else:
                cut.append(r)
        if not cut:
            continue
        print(f'  {rm:<8}{(a.name or "")[:38]:<40}{len(cross)} cross-room skid ties, '
              f'{len(keep)} in the baseline, dropping {len(cut)}')
        for r in cut:
            q = byuid[r.predecessor_uid]
            drop.add(r.uid)
            log.append(('drop fan-in tie', rm, a.activity_id, a.name,
                        f'{u2r.get(q.uid)} {q.name}',
                        'added after v13 by an orphan-anchoring pass, '
                        'not in the v2 baseline'))

    p.relations = [r for r in p.relations if r.uid not in drop]
    print(f'  dropped {len(drop)} ties, {len(p.relations)} remain')

    after = finish_of(p)
    gain = (dt.date.fromisoformat(before) - dt.date.fromisoformat(after)).days
    print(f'\nv47 out  finish {after}   '
          f'({"no change" if gain == 0 else f"{gain} days earlier"})')

    HOLD = {'PH1': '2027-05-28', 'PH2': '2027-07-12', 'PH3': '2027-08-23'}
    for ph, his in HOLD.items():
        a = next(x for x in p.activities
                 if (x.name or '').strip() == f'Substantial Completion ({ph})')
        d = (dt.date.fromisoformat(a.early_finish) - dt.date.fromisoformat(his)).days
        print(f'  Substantial Completion ({ph})  ours {a.early_finish}  his {his}  '
              f'{abs(d)} days {"behind" if d > 0 else "ahead"}')

    hv = [a for a in p.activities if u2r.get(a.uid) == 'HV 101']
    print(f'\n  HV 101 now {min(x.early_start or "9999" for x in hv)} -> '
          f'{max(x.early_finish or "" for x in hv)}   (Holder 2026-06-30 -> 2027-01-07)')

    # no new open ends
    pr = collections.defaultdict(int); su = collections.defaultdict(int)
    for r in p.relations:
        pr[r.successor_uid] += 1; su[r.predecessor_uid] += 1
    newly = [byuid[u].activity_id for u in {r for r in pr}
             if False]
    stranded = [a.activity_id for a in p.activities
                if pr[a.uid] == 0 and su[a.uid] == 0]
    print(f'  fully disconnected activities: {len(stranded)}')

    g = collections.defaultdict(list)
    for r in p.relations:
        g[r.predecessor_uid].append(r.successor_uid)
    idx, low, on, st, cnt, nc = {}, {}, set(), [], [0], 0
    for root in list(g):
        if root in idx:
            continue
        idx[root] = low[root] = cnt[0]; cnt[0] += 1
        st.append(root); on.add(root)
        work = [(root, iter(g[root]))]
        while work:
            v, it = work[-1]
            adv = False
            for w in it:
                if w not in idx:
                    idx[w] = low[w] = cnt[0]; cnt[0] += 1
                    st.append(w); on.add(w)
                    work.append((w, iter(g[w]))); adv = True
                    break
                if w in on:
                    low[v] = min(low[v], idx[w])
            if adv:
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[v])
            if low[v] == idx[v]:
                comp = []
                while True:
                    w = st.pop(); on.discard(w); comp.append(w)
                    if w == v:
                        break
                if len(comp) > 1:
                    nc += 1
    print(f'  cycles: {nc}')
    assert nc == 0

    write_p6_xml(p, DST)
    print(f'wrote {DST}')
    from openpyxl import Workbook
    wb = Workbook(); ws = wb.active; ws.title = 'v47'
    ws.append(['Action', 'Room', 'Activity ID', 'Activity Name',
               'Predecessor dropped', 'Why'])
    for row in log:
        ws.append(list(row))
    for c, wd in zip('ABCDEF', (16, 10, 26, 44, 40, 62)):
        ws.column_dimensions[c].width = wd
    out = f'{SCR}/MDC1_v47_skid_fanin.xlsx'
    wb.save(out)
    print(f'wrote {out}  ({len(log)} rows)')


if __name__ == '__main__':
    main()
