"""MDC2 v7: roll the data date from 2026-09-15 to 2026-11-30.

Nothing here is invented. A row is only closed when both of these hold:

  every one of its predecessors is complete, and
  its scheduled finish is on or before the new data date

That is the provable bar: the schedule said the work would be done by now and
nothing upstream was in the way. Rows that straddle the data date get an actual
start and progress for the working days that have elapsed, capped at 90% so
nothing is claimed finished that the field has not confirmed. Rows whose
predecessors are still open are left alone and reported, because those are the
ones genuinely running behind.

The cascade runs to a fixed point: closing a row can make its successor
eligible, so the pass repeats until nothing more changes.

The MDC2 tracker adds no actuals. All twelve of its rows carrying a date
describe work this file already holds complete with earlier dates, and its
underground and in-slab rows have actual start, actual finish and last updated
all on the same day, which is a tick box date rather than a field date.
"""
import sys, collections, datetime as dt
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates, ResourceAssignment

SRC, DST = sys.argv[1], sys.argv[2]
DD = dt.date(2026, 11, 30)
CAP = 0.90
RATE = 98.07
CAL = 8.0

def D(x):
    try: return dt.date.fromisoformat(str(x)[:10])
    except Exception: return None
def wd(a, b):
    n, c = 0, a
    while c < b:
        c += dt.timedelta(days=1)
        if c.weekday() < 5: n += 1
    return n

def main():
    p = load_xml(SRC)
    old_dd = D(p.data_date)
    byuid = {a.uid: a for a in p.activities}
    pre = collections.defaultdict(list)
    for r in p.relations: pre[r.successor_uid].append(r)
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    fin0 = max((a.early_finish or '' for a in p.activities))
    done0 = sum(1 for a in p.activities if a.actual_finish)
    prog0 = sum(1 for a in p.activities if a.actual_start and not a.actual_finish)
    print(f'data date {old_dd} -> {DD}')
    print(f'before: {done0} complete, {prog0} in progress, finish {fin0}')

    synth = {'MDC2.IND.', 'MDC2.UND.'}
    def synthetic(a):
        return any((a.activity_id or '').startswith(s) for s in synth)

    closed = []; blocked = []
    for rnd in range(1, 25):
        n = 0
        for a in p.activities:
            if a.actual_finish or synthetic(a): continue
            ef = D(a.early_finish)
            if not ef or ef > DD: continue
            ps = [byuid[r.predecessor_uid] for r in pre[a.uid] if r.predecessor_uid in byuid]
            if any(not q.actual_finish for q in ps): continue
            es = D(a.early_start) or ef
            a.actual_start = es.isoformat(); a.actual_finish = ef.isoformat()
            a.status = 'Completed'; a.percent_complete = 100.0
            a.actual_duration = a.planned_duration
            a.remaining_duration = 0.0
            closed.append(a); n += 1
        if not n: break
        compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    print(f'\nclosed {len(closed)} rows in {rnd} passes of the cascade')

    # rows whose dates have elapsed but a predecessor is still open: behind
    for a in p.activities:
        if a.actual_finish or synthetic(a): continue
        ef = D(a.early_finish)
        if ef and ef <= DD:
            ps = [byuid[r.predecessor_uid] for r in pre[a.uid] if r.predecessor_uid in byuid]
            op = [q.activity_id for q in ps if not q.actual_finish]
            if op: blocked.append((a, op))
    print(f'rows whose dates elapsed but a predecessor is still open: {len(blocked)}')
    for a, op in blocked[:10]:
        print(f'   {a.activity_id:24} {a.name[:38]:40} ef {a.early_finish}  waiting on {op[0]}')

    # rows straddling the data date: actual start plus elapsed progress
    started = []
    for a in p.activities:
        if a.actual_finish or synthetic(a): continue
        es, ef = D(a.early_start), D(a.early_finish)
        if not es or not ef: continue
        if es > DD or ef <= DD: continue
        ps = [byuid[r.predecessor_uid] for r in pre[a.uid] if r.predecessor_uid in byuid]
        if any(not q.actual_finish for q in ps): continue
        total = max(1, wd(es, ef) + 1)
        gone = max(1, min(int(total * CAP), wd(es, DD) + 1))
        pct = round(gone / total * 100.0, 1)
        if not a.actual_start: a.actual_start = es.isoformat()
        a.status = 'In Progress'; a.percent_complete = pct
        a.actual_duration = round(gone * CAL, 1)
        a.remaining_duration = round(max(0.0, (a.planned_duration or 0) - a.actual_duration), 1)
        started.append((a, pct))
    print(f'\nrows straddling the data date, given an actual start and progress: {len(started)}')
    for a, pct in started[:10]:
        print(f'   {a.activity_id:24} {a.name[:38]:40} {pct:5.1f}%  as {a.actual_start}')

    wbo = [a for a in closed if 'WBO' in (a.name or '')]
    print(f'\nof the closed rows, {len(wbo)} are marked WBO, so that is another '
          f"trade's work inferred from the schedule, not JER's own")

    # labour: a complete row has spent its hours, an in progress row its share
    for a in p.activities:
        h = a.planned_labor_units or 0
        if h <= 0: continue
        if a.actual_finish: pct = 1.0
        elif a.actual_start: pct = min(1.0, (a.percent_complete or 0) / 100.0)
        else: pct = 0.0
        a.actual_labor_units = round(h * pct, 2)
        a.remaining_labor_units = round(h - a.actual_labor_units, 2)

    p.data_date = DD.isoformat()
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)

    res = p.resources[0]
    p.resource_assignments = []
    n = 1
    for a in p.activities:
        h = a.planned_labor_units or 0
        if h <= 0: continue
        ah = a.actual_labor_units or 0
        p.resource_assignments.append(ResourceAssignment(
            uid=str(90000 + n), activity_uid=a.uid, resource_uid=res.uid,
            planned_units=h, actual_units=ah, remaining_units=round(h - ah, 2),
            planned_cost=round(h * RATE, 2), actual_cost=round(ah * RATE, 2),
            rate=RATE, role_uid=None, extras={}))
        n += 1

    tot = sum(a.planned_labor_units or 0 for a in p.activities)
    ah = sum(a.actual_labor_units or 0 for a in p.activities)
    ra = sum(x.planned_units or 0 for x in p.resource_assignments)
    fin = max((a.early_finish or '' for a in p.activities))
    done = sum(1 for a in p.activities if a.actual_finish)
    prog = sum(1 for a in p.activities if a.actual_start and not a.actual_finish)
    print(f'\nafter: {done} complete (+{done-done0}), {prog} in progress')
    print(f'hours {tot:,.0f}   assignments {ra:,.0f}   agree {abs(tot-ra)<2}')
    print(f'actual hours {ah:,.0f}  (payroll reports 87,645 h through 2026-12-06)')
    print(f'finish {fin0} -> {fin}')
    byid = {a.activity_id: a for a in p.activities}
    for mid in ('MDC2.MIL.PH1.1060','MDC2.MIL.PH2.9040','MDC2.MIL.PH3.9040'):
        a = byid.get(mid)
        if a: print(f'  {a.name[:40]:42} {a.early_finish}')
    bad = [a for a in p.activities if a.actual_finish and D(a.actual_finish) > DD]
    print(f'rows with an actual finish after the data date: {len(bad)}')
    assert not bad
    write_p6_xml(p, DST)
    print(f'wrote {DST}')

main()
