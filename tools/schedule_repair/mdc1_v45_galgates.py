#!/usr/bin/env python3
"""
MDC1 v45.  Gate the gallery pulls on the equipment actually being set.

Our gallery chain was nothing but our own activities in a Finish to Start
line, so nothing held the electrical back and the galleries ran about two
months ahead of Holder.  He carries 25 gate rows in his galleries that we
have none of: Set Fan Wals, Set EDPs, Set CDUs, Wall Close-Ins and Frame FW
Partitions, sitting Oct 2026 to Jan 2027.

We do carry the equipment sets, at the data hall level rather than per
gallery: Fan Walls Set / Install and CDUs Set / Install in DH 101 and DH 201.
DH 201's sit at 2027-01-26 and 2027-02-01, on top of Holder's gallery gate
dates, so they are the right anchor and no new activity is needed.

MDC3 hangs the same pulls FS+1 off the equipment being set, so that is the
tie used here:

    Fan Walls Connection - Electrical (Pull / Terminate)
        <- FS+1d  Fan Walls Set / Install   (the gallery's data hall)
    CDUs Connection - Electrical (Pull / Terminate)
        <- FS+1d  CDUs Set / Install        (the gallery's data hall)

The controls rows stay SS behind their pulls and move with them, so they are
gated too without needing ties of their own.

Phase 3 galleries (GL 101, 102) take DH 101, Phase 2 galleries (GL 201 to
204) take DH 201, matching how each gallery already ties to its own data
hall's Level 3 Cx milestone.  No existing tie is removed.
"""
import sys, re, copy, collections, datetime as dt
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
SRC = f'{SCR}/MDC1_logic_repaired_v44.xml'
DST = f'{SCR}/MDC1_logic_repaired_v45.xml'

GAL_HALL = {'101': 'DH 101', '102': 'DH 101',
            '201': 'DH 201', '202': 'DH 201',
            '203': 'DH 201', '204': 'DH 201'}
GATES = [('Fan Walls Connection - Electrical (Pull / Terminate)',
          'Fan Walls Set / Install'),
         ('CDUs Connection - Electrical (Pull / Terminate)',
          'CDUs Set / Install')]
LAG_DAYS = 1
log = []


def finish_of(p):
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    return max((a.early_finish or '' for a in p.activities))


def cycles(p):
    g = collections.defaultdict(list)
    for r in p.relations:
        g[r.predecessor_uid].append(r.successor_uid)
    idx, low, on, st, cnt, n, bad = {}, {}, set(), [], [0], 0, []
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
                    n += 1; bad.append(comp)
    return n, bad


def main():
    p = load_xml(SRC)
    W = {w.uid: w for w in p.wbs_nodes}

    def path(a):
        out, w = [], W.get(a.wbs_uid)
        while w:
            out.append(w.name or '')
            w = W.get(w.parent_uid)
        return ' / '.join(reversed(out))

    before = finish_of(p)
    print(f'v44 in   {len(p.activities)} relations {len(p.relations)}, finish {before}')

    # locate the equipment sets per data hall
    sets = {}
    for a in p.activities:
        nm = (a.name or '').strip()
        if nm in ('Fan Walls Set / Install', 'CDUs Set / Install'):
            m = re.search(r'DH \d{3}', path(a))
            if m:
                sets[(m.group(0), nm)] = a
    print('  equipment sets found:')
    for (hall, nm), a in sorted(sets.items()):
        print(f'    {hall}  {nm:<26}{a.early_start}->{a.early_finish} [{a.status}]')

    nextR = max(int(r.uid) for r in p.relations if str(r.uid).isdigit()) + 1
    existing = {(r.predecessor_uid, r.successor_uid, r.type, r.lag)
                for r in p.relations}
    added = 0
    for gl, hall in GAL_HALL.items():
        folder = next(w for w in p.wbs_nodes if (w.name or '').strip() == f'GAL {gl}')
        room = {(a.name or '').replace(f' (GAL {gl})', '').strip(): a
                for a in p.activities if a.wbs_uid == folder.uid}
        for pull_name, set_name in GATES:
            pull = room.get(pull_name)
            gate = sets.get((hall, set_name))
            if pull is None or gate is None:
                print(f'    GAL {gl}: {pull_name!r} or {set_name!r} missing, skipped')
                continue
            key = (gate.uid, pull.uid, 'Finish to Start', LAG_DAYS * 8.0)
            if key in existing:
                print(f'    GAL {gl}: tie already present, skipped')
                continue
            r = copy.deepcopy(p.relations[0])
            r.uid = str(nextR); nextR += 1
            r.predecessor_uid, r.successor_uid = gate.uid, pull.uid
            r.type, r.lag = 'Finish to Start', LAG_DAYS * 8.0
            p.relations.append(r)
            existing.add(key)
            added += 1
            log.append(('gate the pull', f'GAL {gl}', pull.activity_id, pull.name,
                        f'was driven only by our own conduit row',
                        f'now also FS+{LAG_DAYS}d behind {set_name} ({hall}), '
                        f'per the MDC3 precedent'))
    print(f'  added {added} gate ties')

    after = finish_of(p)
    moved = (dt.date.fromisoformat(after) - dt.date.fromisoformat(before)).days
    print(f'\nv45 out  finish {after}   '
          f'({"no change" if moved == 0 else f"{moved:+d} days"})')

    nc, bad = cycles(p)
    print(f'cycles: {nc}')
    assert nc == 0, bad[:2]

    HOLD = {'101': '2027-02-16', '102': '2027-02-16', '202': '2027-01-15',
            '201': '2027-03-12', '203': '2027-02-12', '204': '2027-02-12'}
    print('\ngallery spans now, against Holder:')
    for gl in sorted(GAL_HALL):
        w = next(x for x in p.wbs_nodes if (x.name or '').strip() == f'GAL {gl}')
        acts = [a for a in p.activities if a.wbs_uid == w.uid]
        s = min(a.early_start or '9999' for a in acts)
        f = max(a.early_finish or '' for a in acts)
        his = HOLD[gl]
        d = (dt.date.fromisoformat(his) - dt.date.fromisoformat(f)).days
        kind = 'his JER rows end' if gl in ('101', '102', '202') else 'his EDP startup'
        print(f'  GAL {gl}  ours {s} -> {f}   {kind} {his}   '
              f'{abs(d)} days {"early" if d > 0 else "LATE"}')

    write_p6_xml(p, DST)
    print(f'wrote {DST}')

    from openpyxl import Workbook
    wb = Workbook(); ws = wb.active; ws.title = 'v45 gallery gates'
    ws.append(['Action', 'Room', 'Activity ID', 'Activity Name', 'Before', 'After'])
    for row in log:
        ws.append(list(row))
    for c, wd in zip('ABCDEF', (14, 10, 26, 52, 40, 72)):
        ws.column_dimensions[c].width = wd
    out = f'{SCR}/MDC1_v45_gallery_gates.xlsx'
    wb.save(out)
    print(f'wrote {out}  ({len(log)} rows)')


if __name__ == '__main__':
    main()
