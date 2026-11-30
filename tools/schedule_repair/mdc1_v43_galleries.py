#!/usr/bin/env python3
"""
MDC1 v43.  Add the three gallery rooms we do not track: GL 201, 203 and 204.

Holder carries no build-out at all in those three.  His Exhibit S has only
"Level 3 Cx : Startup EDP" rows there, 15 in GL 201, 3 in GL 203, 15 in
GL 204, so there is nothing of his to copy and no finish of his to match
against row by row.  The only date he gives is when each gallery's EDP units
start up, and the build-out has to be done before that.

JER is working in those spaces regardless.  The daily report has
"Installing conduit gallery 201 and ER209" on 2026-10-20, and the foreman's
2026-10-29 note about ceiling grid places work at gallery GL204.  So the
rooms exist in the field and have nowhere to book to.

Rather than replicate his 214 gallery activities, this clones the room
pattern we already use.  GAL 202 is the template: same floor, same phase,
same external targets, nine JER electrical activities at three days each.
Cloning it carries the logic across automatically, inside the room and where
it leaves it, which for a 2xx gallery means FA Permit Approved in front and
DH 201 Complete, Fire Alarm Devices Complete (PH2) and Level 3 Commissioning
Start (PH2) behind.

Everything is created Not Started.  The one day of conduit in gallery 201 on
2026-10-20 is not enough to say which of the nine activities it was, and
guessing would put a start in front of its own predecessors, which is the
condition v40 and v41 spent their time removing.  It is reported instead.
"""
import sys, re, copy, collections, datetime as dt
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
SRC = f'{SCR}/MDC1_logic_repaired_v42.xml'
DST = f'{SCR}/MDC1_logic_repaired_v43.xml'

TEMPLATE = '202'
NEW = ['201', '203', '204']
# the only date Holder gives for these galleries: when their EDPs start up.
HOLDER_EDP = {'201': '2027-03-12', '203': '2027-02-12', '204': '2027-02-12'}
log = []


def finish_of(p):
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    return max((a.early_finish or '' for a in p.activities))


def cycles(p):
    g = collections.defaultdict(list)
    for r in p.relations:
        g[r.predecessor_uid].append(r.successor_uid)
    idx, low, on, st, cnt, n = {}, {}, set(), [], [0], 0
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
                    n += 1
    return n


def main():
    p = load_xml(SRC)
    wbs = {w.uid: w for w in p.wbs_nodes}
    before = finish_of(p)
    print(f'v42 in   {len(p.activities)} activities, {len(p.relations)} relations, '
          f'finish {before}')

    tfolder = next((w for w in p.wbs_nodes
                    if (w.name or '').strip() == f'GAL {TEMPLATE}'), None)
    assert tfolder is not None, 'GAL 202 template folder not found'
    src = [a for a in p.activities if a.wbs_uid == tfolder.uid]
    assert src, 'template room has no activities'
    print(f'template GAL {TEMPLATE}: folder {tfolder.code}, {len(src)} activities, '
          f'parent {wbs[tfolder.parent_uid].code}')

    byid = {a.activity_id for a in p.activities}
    nextW = max(int(w.uid) for w in p.wbs_nodes if str(w.uid).isdigit()) + 1
    nextA = max(int(a.uid) for a in p.activities if str(a.uid).isdigit()) + 1
    nextR = max(int(r.uid) for r in p.relations if str(r.uid).isdigit()) + 1
    made = {}

    for new in NEW:
        assert not any((w.name or '').strip() == f'GAL {new}' for w in p.wbs_nodes), \
            f'GAL {new} already exists'
        f2 = copy.deepcopy(tfolder)
        f2.uid = str(nextW); nextW += 1
        f2.name = f'GAL {new}'
        f2.code = str(tfolder.code).replace(TEMPLATE, new)
        f2.sequence_num = (tfolder.sequence_num or 0) + 10 * (NEW.index(new) + 1)
        p.wbs_nodes.append(f2)
        wbs[f2.uid] = f2

        amap = {}
        for a in src:
            b = copy.deepcopy(a)
            b.uid = str(nextA); nextA += 1
            aid = str(a.activity_id).replace(TEMPLATE, new)
            while aid in byid:
                aid += 'x'
            byid.add(aid)
            b.activity_id = aid
            b.name = str(a.name).replace(f'(GAL {TEMPLATE})', f'(GAL {new})')
            b.wbs_uid = f2.uid
            b.early_start = b.early_finish = None
            b.late_start = b.late_finish = None
            b.total_float = b.free_float = None
            b.is_critical = b.is_longest_path = False
            b.constraint_type = b.constraint_date = None
            b.planned_start = b.planned_finish = None
            b.actual_start = b.actual_finish = None
            b.status = 'Not Started'
            b.percent_complete = 0.0
            b.actual_duration = 0.0
            b.remaining_duration = b.planned_duration
            b.actual_labor_units = 0.0
            b.remaining_labor_units = b.planned_labor_units
            b.udfs = dict(a.udfs or {})
            b.udfs['COMMENTS'] = (
                f'Added in v43. Holder carries no build-out in GL {new}, only '
                f'Level 3 Cx EDP startups, so this room follows our GAL '
                f'{TEMPLATE} pattern. His EDP startup there is '
                f'{HOLDER_EDP[new]}, which this work has to precede.')
            p.activities.append(b)
            amap[a.uid] = b
        made[new] = (f2, amap)

        inside = outside = 0
        for r in list(p.relations):
            pi = r.predecessor_uid in amap
            si = r.successor_uid in amap
            if not pi and not si:
                continue
            n = copy.deepcopy(r)
            n.uid = str(nextR); nextR += 1
            n.predecessor_uid = amap[r.predecessor_uid].uid if pi else r.predecessor_uid
            n.successor_uid = amap[r.successor_uid].uid if si else r.successor_uid
            p.relations.append(n)
            if pi and si:
                inside += 1
            else:
                outside += 1
        log.append(('clone room', f'GAL {new}', f2.code, f'{len(amap)} activities',
                    f'cloned from GAL {TEMPLATE}',
                    f'{inside} ties inside the room, {outside} to the rest of '
                    f'the schedule'))
        print(f'  GAL {new}: {len(amap)} activities, {inside} internal ties, '
              f'{outside} external ties')

    after = finish_of(p)
    moved = (dt.date.fromisoformat(after) - dt.date.fromisoformat(before)).days
    print(f'\nv43 out  {len(p.activities)} activities, {len(p.relations)} relations, '
          f'finish {after}   '
          f'({"no change" if moved == 0 else f"{moved:+d} days"})')

    print('\nnew gallery finishes against the only date Holder gives '
          '(his EDP startup there):')
    for new in NEW:
        f2, amap = made[new]
        acts = list(amap.values())
        fin = max(a.early_finish or '' for a in acts)
        start = min(a.early_start or '9999' for a in acts)
        edp = HOLDER_EDP[new]
        slack = (dt.date.fromisoformat(edp) - dt.date.fromisoformat(fin)).days
        print(f'  GAL {new}  ours {start} -> {fin}   his EDP startup {edp}   '
              f'{"clears it by " + str(slack) + " days" if slack >= 0 else "LANDS " + str(-slack) + " DAYS LATE"}')

    print('\nfor comparison, the galleries we already had:')
    for nm in ('GAL 101', 'GAL 102', f'GAL {TEMPLATE}'):
        w = next((x for x in p.wbs_nodes if (x.name or '').strip() == nm), None)
        acts = [a for a in p.activities if a.wbs_uid == w.uid]
        print(f'  {nm}  {min(a.early_start or "9999" for a in acts)} -> '
              f'{max(a.early_finish or "" for a in acts)}')

    c = cycles(p)
    print(f'\ncycles: {c}')
    assert c == 0, 'v43 introduced a circular relationship'

    # every new activity must have a predecessor and a successor
    pre = collections.defaultdict(int)
    suc = collections.defaultdict(int)
    for r in p.relations:
        pre[r.successor_uid] += 1
        suc[r.predecessor_uid] += 1
    orph = [a.activity_id for new in NEW for a in made[new][1].values()
            if pre[a.uid] == 0 or suc[a.uid] == 0]
    print(f'new activities with an open end: {len(orph)}'
          + (f'  {orph}' if orph else ''))

    write_p6_xml(p, DST)
    print(f'wrote {DST}')

    from openpyxl import Workbook
    wb = Workbook(); ws = wb.active; ws.title = 'v43 galleries'
    ws.append(['Action', 'Room', 'WBS code', 'Size', 'Source', 'Logic'])
    for row in log:
        ws.append(list(row))
    for c2, w in zip('ABCDEF', (14, 10, 24, 18, 26, 56)):
        ws.column_dimensions[c2].width = w
    out = f'{SCR}/MDC1_v43_galleries.xlsx'
    wb.save(out)
    print(f'wrote {out}')


if __name__ == '__main__':
    main()
