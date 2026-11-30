#!/usr/bin/env python3
"""
MDC1 v42.  Actualise the start of Interior Partition Framing in DH 201.

That row is the single activity holding the project finish, at -177 days of
float, and it carried a note from v18 saying its completion had been withdrawn
"pending a field call".  The field call has now been made: it is under way.

The start date is not invented.  Its only predecessor, Branch Power/Lighting
West (DH 201), has an actual finish of 2026-10-27, and the tie is Finish to
Start with no lag, so the earliest legitimate start is the next working day,
2026-10-28.  Both other data halls start this activity the moment that same
predecessor finishes, so 10-28 also matches how the work actually sequences.

Progress to our 2026-10-31 data date is three working days (10-28, 10-29,
10-30) of a twenty day activity, so it is set 15 per cent complete with
seventeen days remaining rather than claimed finished.  Hours are split on the
same ratio.

This recovers only the few days the activity had been sitting idle.  It does
not undo the 55 day move, because the rest of the DH 201 chain behind it, MEP
In Wall through Ceiling Grid Install, is still open.
"""
import sys, re, collections, datetime as dt
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
SRC = f'{SCR}/MDC1_logic_repaired_v41.xml'
DST = f'{SCR}/MDC1_logic_repaired_v42.xml'
OUR_DD = '2026-10-31'
log = []


def workdays(a, b):
    """working days from a up to and including b"""
    d1, d2 = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
    n, cur = 0, d1
    while cur <= d2:
        if cur.weekday() < 5:
            n += 1
        cur += dt.timedelta(days=1)
    return n


def next_workday(iso):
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

    def path(a):
        out, w = [], W.get(a.wbs_uid)
        while w:
            out.append(w.name or '')
            w = W.get(w.parent_uid)
        return ' / '.join(reversed(out))

    before = finish_of(p)
    print(f'v41 in   finish {before}')

    byuid = {a.uid: a for a in p.activities}
    pre = collections.defaultdict(list)
    for r in p.relations:
        pre[r.successor_uid].append(r)

    target = [a for a in p.activities
              if 'interior partition framing' in (a.name or '').lower()
              and 'DH 201' in path(a)]
    assert len(target) == 1, f'expected one DH 201 row, found {len(target)}'
    a = target[0]
    assert not a.actual_start, 'it already carries an actual start'

    # the start has to clear its predecessor's actual finish
    preds = [byuid[r.predecessor_uid] for r in pre[a.uid]
             if r.predecessor_uid in byuid]
    anchor = max((q for q in preds if q.actual_finish),
                 key=lambda q: q.actual_finish, default=None)
    assert anchor is not None, 'no completed predecessor to date the start from'
    start = next_workday(anchor.actual_finish)
    assert start <= OUR_DD, f'derived start {start} is past the data date'

    total = max(1, int(round((a.planned_duration or 8) / 8)))
    done = min(total, workdays(start, OUR_DD))
    pct = round(100.0 * done / total, 1)

    print(f'  {a.name} ({a.activity_id})')
    print(f'    predecessor   {anchor.name} actual finish {anchor.actual_finish}')
    print(f'    actual start  {start}  (next working day, FS+0)')
    print(f'    progress      {done} of {total} working days to the '
          f'{OUR_DD} data date = {pct}%')

    a.status = 'In Progress'
    a.actual_start = start
    a.actual_finish = None
    a.actual_duration = done * 8.0
    a.remaining_duration = (total - done) * 8.0
    a.percent_complete = pct
    planned_units = a.planned_labor_units or 0.0
    a.actual_labor_units = round(planned_units * done / total, 2)
    a.remaining_labor_units = round(planned_units - a.actual_labor_units, 2)
    note = (a.udfs or {}).get('COMMENTS', '')
    a.udfs = dict(a.udfs or {})
    a.udfs['COMMENTS'] = (
        f'Start actualised in v42 on the field call. {start} is the next '
        f'working day after Branch Power/Lighting West finished '
        f'{anchor.actual_finish}, and the tie is FS+0. {done} of {total} days '
        f'run to the {OUR_DD} data date. Previously: {note}')
    log.append(('actualise start', 'DH 201', a.activity_id, a.name,
                'Not Started, no actual start',
                f'In Progress, actual start {start}, {pct}% complete, '
                f'{total - done} days remaining'))

    after = finish_of(p)
    gain = (dt.date.fromisoformat(before) - dt.date.fromisoformat(after)).days
    print(f'\nv42 out  finish {after}   '
          f'({"no change" if gain == 0 else f"{gain} days earlier"})')
    print(f'  {a.name}: now {a.early_start} -> {a.early_finish}, '
          f'float {(a.total_float or 0) / 8:.0f}d')

    # the hall behind it has to still read as open, this changed one start only
    opens = [x for x in p.activities
             if 'DH 201' in path(x) and not x.actual_start]
    print(f'  DH 201 rows still untouched and not started: {len(opens)}')

    # cycle screen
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
    print(f'cycles: {nc}')
    assert nc == 0

    write_p6_xml(p, DST)
    print(f'wrote {DST}')


if __name__ == '__main__':
    main()
