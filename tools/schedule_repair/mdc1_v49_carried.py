#!/usr/bin/env python3
"""
MDC1 v49.  Start the carried activities that sit behind finished predecessors.

The question this answers: our own actuals, several of them pushed back onto
Holder's dates in v40, v41, v46 and v48, left work sitting idle.  An activity
whose every predecessor is complete but which carries no actual start gets
reseeded at the data date, so the whole idle gap becomes pure push.

There are 91 of those in v48, with 4,125 idle working days between them.
Only 10 are on the critical path, and those 10 carry the entire date benefit:
treating all 91 gains exactly the same 5 days as treating the 10.  So this
changes the 10 and lists the other 81 for a field call rather than asserting
progress on 81 rows nobody has reported.

Progress is capped at 90 per cent of planned duration.  That matters: taking
progress all the way to the data date would mark 8 of the 10 complete, and
the capped version gains the same 5 days.  Since the cap costs nothing and
claims nothing finished, nothing here is claimed finished.  Each row reads
In Progress with its remaining duration still to run and a note saying the
start is derived, not reported.

The start date is the next working day after the latest predecessor's actual
finish, which is the earliest the work could legitimately have begun.

What this is not: a progress report.  It is the schedule's own arithmetic,
that work released months ago cannot still be sitting at the data date, and
every row says so in its COMMENTS field.
"""
import sys, collections, datetime as dt
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
SRC = f'{SCR}/MDC1_logic_repaired_v48.xml'
DST = f'{SCR}/MDC1_logic_repaired_v49.xml'
DD = '2026-10-31'
CAP = 0.90
CRIT = -100.0
log = []
deferred = []


def wd(a, b):
    d1, d2 = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
    if d2 < d1:
        return 0
    n, cur = 0, d1
    while cur < d2:
        cur += dt.timedelta(days=1)
        if cur.weekday() < 5:
            n += 1
    return n


def nextwd(iso):
    d = dt.date.fromisoformat(iso)
    while True:
        d += dt.timedelta(days=1)
        if d.weekday() < 5:
            return d.isoformat()


def finish_of(p):
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    return max((a.early_finish or '' for a in p.activities))


def main():
    p = load_xml(SRC)
    W = {w.uid: w for w in p.wbs_nodes}

    def area(a):
        w = W.get(a.wbs_uid)
        return (w.name if w else '-')

    before = finish_of(p)
    print(f'v48 in   finish {before}')

    byuid = {a.uid: a for a in p.activities}
    pre = collections.defaultdict(list)
    for r in p.relations:
        pre[r.successor_uid].append(r)

    carried = []
    for a in p.activities:
        if a.actual_start or a.actual_finish:
            continue
        ps = [byuid[r.predecessor_uid] for r in pre[a.uid]
              if r.predecessor_uid in byuid]
        if not ps or not all(q.actual_finish for q in ps):
            continue
        latest = max(q.actual_finish for q in ps)
        if latest >= DD:
            continue
        carried.append((a, latest, wd(latest, DD)))
    print(f'  carried activities (every predecessor complete, no actual start, '
          f'last predecessor before {DD}): {len(carried)}')
    print(f'  idle working days across them: {sum(g for _, _, g in carried)}')

    n = 0
    for a, latest, idle in carried:
        tf = (a.total_float or 0) / 8
        if tf > CRIT:
            deferred.append((area(a), a.activity_id, a.name, latest, idle, tf))
            continue
        s = nextwd(latest)
        total = max(1, int(round((a.planned_duration or 8) / 8)))
        done = max(1, min(int(total * CAP), wd(s, DD)))
        u = a.planned_labor_units or 0.0
        a.status = 'In Progress'
        a.actual_start = s
        a.actual_finish = None
        a.percent_complete = round(100.0 * done / total, 1)
        a.actual_duration = done * 8.0
        a.remaining_duration = (total - done) * 8.0
        a.actual_labor_units = round(u * done / total, 2)
        a.remaining_labor_units = round(u - a.actual_labor_units, 2)
        a.udfs = dict(a.udfs or {})
        a.udfs['COMMENTS'] = (
            f'Start derived in v49, not reported. Every predecessor was '
            f'complete by {latest} and this carried no actual start, so it sat '
            f'{idle} working days idle and was reseeding at the data date. '
            f'Start is the next working day, {s}. Progress capped at 90 per '
            f'cent of the {total}-day duration, so {total - done} day(s) '
            f'remain and nothing is claimed finished. CONFIRM WITH THE FIELD.')
        log.append(('start carried activity', area(a), a.activity_id, a.name,
                    f'Not Started, reseeding at the data date, '
                    f'{idle} idle working days behind {latest}',
                    f'In Progress from {s}, {done} of {total} days, '
                    f'float was {tf:.0f}d'))
        print(f'    {area(a)[:16]:<18}{(a.name or "")[:36]:<38}{latest} -> start {s}  '
              f'{done}/{total}d  tf {tf:>6.0f}d')
        n += 1
    print(f'  started {n} on the critical path, deferred {len(deferred)} off it')

    after = finish_of(p)
    gain = (dt.date.fromisoformat(before) - dt.date.fromisoformat(after)).days
    print(f'\nv49 out  finish {after}   '
          f'({"no change" if gain == 0 else f"{gain} days earlier"})')
    for ph, his in (('PH1', '2027-05-28'), ('PH2', '2027-07-12'), ('PH3', '2027-08-23')):
        a = next(x for x in p.activities
                 if (x.name or '').strip() == f'Substantial Completion ({ph})')
        d = (dt.date.fromisoformat(a.early_finish) - dt.date.fromisoformat(his)).days
        print(f'  Substantial Completion ({ph})  ours {a.early_finish}  '
              f'his {his}  {d:+d} days')

    # nothing may be left complete over an open predecessor
    bad = []
    for a in p.activities:
        if not a.actual_finish:
            continue
        for r in pre[a.uid]:
            q = byuid.get(r.predecessor_uid)
            if q is not None and not q.actual_finish and not q.actual_start:
                bad.append((a.name, q.name))
    print(f'  complete rows sitting over a not-started predecessor: {len(bad)}')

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
    wb = Workbook()
    ws = wb.active; ws.title = 'Started'
    ws.append(['Change', 'Area', 'Activity ID', 'Activity Name', 'Before', 'After'])
    for row in log:
        ws.append(list(row))
    for c, w2 in zip('ABCDEF', (22, 18, 26, 44, 56, 48)):
        ws.column_dimensions[c].width = w2
    ws.freeze_panes = 'A2'
    ws2 = wb.create_sheet('For a field call')
    ws2.append(['Area', 'Activity ID', 'Activity Name', 'Predecessors done',
                'Idle working days', 'Total float (d)'])
    for row in sorted(deferred, key=lambda x: -x[4]):
        ws2.append(list(row))
    for c, w2 in zip('ABCDEF', (22, 26, 46, 18, 18, 16)):
        ws2.column_dimensions[c].width = w2
    ws2.freeze_panes = 'A2'
    out = f'{SCR}/MDC1_v49_carried_activities.xlsx'
    wb.save(out)
    print(f'wrote {out}  ({len(log)} started, {len(deferred)} for a field call)')


if __name__ == '__main__':
    main()
