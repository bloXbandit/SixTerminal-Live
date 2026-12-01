#!/usr/bin/env python3
"""
MDC1 v50.  Trim the three durations on the phase critical paths that exceed
Holder's own figure for the same work.

This supersedes an earlier null result of mine.  v48's notes record that
PH2's Level 4 Cx Functional Testing 44d -> 24d "bought 0 days".  That test
matched on a duration of exactly 44 days; the row is 43.75 days, so the
filter changed nothing and the zero was the filter failing, not the lever.
Re-measured properly, it is the largest single lever left in the file.

  1  Level 4 Cx: Functional Testing, 43.75d -> 25d.  Holder's figure is 25d
     and our own other phases run 6d and 24d, so 43.75 is the outlier, not
     the norm.  Worth 20 days on the project finish by itself and 27 days on
     Phase 2.
  2  Overhead Rough In Mechanical, 6.25d -> 5d, 24 rows.  His figure is 5d.
     Worth 2 days.
  3  Overhead Rough In Fire Protection, 6.25d -> 5d, 14 rows.  His figure is
     5d.  Worth nothing on its own, because those rows sit on a Start to
     Start chain where the lag rather than the duration carries the dates,
     but it is the same correction as 2 against the same source and leaving
     it out would make the file inconsistent with itself.

Nothing else on the three chains is padded against Holder.  The sweep found
29 days of duration longer than his and these three account for all of it.
On most of the chain we are already tighter than he is, and trimming to his
figures there would make our schedule longer, not shorter:

    High Steel Install          ours  3d   his 21d
    Lighting Install            ours  2d   his  5d
    Device Trim Out             ours  1d   his  3d
    Energize Equipment (PH1)    ours 34d   his 42d
    Level 3 Cx Pre-Functional   ours 44d   his 63d
    Building Finals             ours  5d   his  9d

So this is the end of what can be trimmed on evidence, not a first pass.
"""
import sys, collections, datetime as dt
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
SRC = f'{SCR}/MDC1_logic_repaired_v49.xml'
DST = f'{SCR}/MDC1_logic_repaired_v50.xml'

TRIMS = [
    ('level 4 cx: functional testing', 40.0, 25.0,
     "Holder's figure is 25d; our own PH1 runs 6d and PH3 24d"),
    ('overhead rough in mechanical',    5.01, 5.0, "Holder's figure is 5d"),
    ('overhead rough in fire protection', 5.01, 5.0, "Holder's figure is 5d"),
]
log = []


def finish_of(p):
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    return max((a.early_finish or '' for a in p.activities))


def report(p, label):
    end = finish_of(p)
    bits = [f'end {end}']
    for ph, his in (('PH1', '2027-05-28'), ('PH2', '2027-07-12'), ('PH3', '2027-08-23')):
        a = next(x for x in p.activities
                 if (x.name or '').strip() == f'Substantial Completion ({ph})')
        d = (dt.date.fromisoformat(a.early_finish) - dt.date.fromisoformat(his)).days
        bits.append(f'{ph} {a.early_finish} ({d:+d}d)')
    print(f'  {label:<10}' + '   '.join(bits))
    return end


def main():
    p = load_xml(SRC)
    W = {w.uid: w for w in p.wbs_nodes}

    def area(a):
        w = W.get(a.wbs_uid)
        return w.name if w else '-'

    before = report(p, 'v49 in ')

    for needle, over, newd, why in TRIMS:
        n = 0
        for a in p.activities:
            if a.actual_finish:
                continue
            nm = (a.name or '').strip().lower()
            if needle not in nm:
                continue
            days = (a.planned_duration or 0) / 8
            if days <= over:
                continue
            a.planned_duration = newd * 8.0
            # keep any progress already booked, trim what is left
            done = (a.actual_duration or 0) / 8
            a.remaining_duration = max(0.0, (newd - done)) * 8.0
            u = a.planned_labor_units or 0.0
            if a.status == 'Completed':
                a.remaining_duration = 0.0
            log.append(('trim duration', area(a), a.activity_id, a.name,
                        f'{days:.2f}d', f'{newd:.0f}d, {why}'))
            n += 1
        print(f'  trimmed {n:>3} rows matching {needle!r} to {newd:.0f}d')

    after = report(p, 'v50 out')
    gain = (dt.date.fromisoformat(before) - dt.date.fromisoformat(after)).days
    print(f'  net {gain} days on the project finish')

    # no row may end up with remaining duration below zero or a broken state
    bad = [a.activity_id for a in p.activities
           if (a.remaining_duration or 0) < 0
           or (a.status == 'Not Started' and (a.remaining_duration or 0) != (a.planned_duration or 0))]
    print(f'  rows with an inconsistent remaining duration: {len(bad)}'
          + (f' {bad[:5]}' if bad else ''))
    assert not bad, bad[:5]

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
    wb = Workbook(); ws = wb.active; ws.title = 'v50 trims'
    ws.append(['Change', 'Area', 'Activity ID', 'Activity Name',
               'Was', 'Now, and why'])
    for row in log:
        ws.append(list(row))
    for c, w2 in zip('ABCDEF', (14, 22, 26, 46, 10, 56)):
        ws.column_dimensions[c].width = w2
    ws.freeze_panes = 'A2'
    out = f'{SCR}/MDC1_v50_duration_trims.xlsx'
    wb.save(out)
    print(f'wrote {out}  ({len(log)} rows)')


if __name__ == '__main__':
    main()
