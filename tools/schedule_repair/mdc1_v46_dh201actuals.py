#!/usr/bin/env python3
"""
MDC1 v46.  Close out DH 201's Interior Partition Framing and MEP In Wall on
Holder's actuals.  These two rows were driving the project finish.

Holder splits every data hall East and West.  Our file carries one bar per
hall, which is why the match was missed until now.  For DH 201 he reports
both halves of both activities actual-complete:

    Interior Partition Framing(DH201 - East)   5d  2026-04-15 -> 04-21  ACT
    Interior Partition Framing (DH201 - West)  3d  2026-07-16 -> 07-20  ACT
    MEP In Wall(DH201 - East)                  4d  2026-07-31 -> 08-05  ACT
    MEP In Wall (DH201 - West)                 5d  2026-08-05 -> 08-11  ACT

We had the framing 15 per cent complete from 2026-10-28 and MEP In Wall not
started, and the chain behind them, Partial Drywall Close in through Ceiling
Grid Install, was reseeding at the data date and pushing the Phase 2 Cx
ladder and the project finish into 2028.

v42 actualised the framing's start at 2026-10-28, reasoning from its
predecessor's actual finish.  That was the best available read at the time
and it is now superseded: Holder reports the work finished in July, so the
start is his, not the one derived from our own logic.

Our single bar covers both halves, so each takes the earliest East start and
the latest West finish.

One consequence is recorded rather than hidden: our logic puts Branch
Power/Lighting West (DH 201, actual finish 2026-10-27) in front of Interior
Partition Framing, and Holder has the framing done in July. That pair is now
out of sequence on the actuals. Both rows are complete so nothing forward
depends on it, but the tie disagrees with the GC's own sequence and is
flagged for a field call rather than quietly rewired.
"""
import sys, re, collections, datetime as dt
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
SRC = f'{SCR}/MDC1_logic_repaired_v45.xml'
DST = f'{SCR}/MDC1_logic_repaired_v46.xml'

# hall -> activity name -> (actual start, actual finish) from Holder's E/W rows
CLOSE = {
    'DH 201': {
        'Interior Partition Framing': ('2026-04-15', '2026-07-20'),
        'MEP In Wall':                ('2026-07-31', '2026-08-11'),
    },
}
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
    W = {w.uid: w for w in p.wbs_nodes}

    def path(a):
        out, w = [], W.get(a.wbs_uid)
        while w:
            out.append(w.name or '')
            w = W.get(w.parent_uid)
        return ' / '.join(reversed(out))

    before = finish_of(p)
    print(f'v45 in   finish {before}')
    byuid = {a.uid: a for a in p.activities}
    pre = collections.defaultdict(list)
    for r in p.relations:
        pre[r.successor_uid].append(r)

    n = 0
    for hall, rowmap in CLOSE.items():
        for nm, (s, f) in rowmap.items():
            cands = [a for a in p.activities
                     if (a.name or '').strip() == nm and hall in path(a)]
            assert len(cands) == 1, f'{hall} {nm}: found {len(cands)}'
            a = cands[0]
            was = (f'{a.status}, {a.percent_complete or 0}%'
                   + (f', actual start {a.actual_start}' if a.actual_start else ''))
            a.status = 'Completed'
            a.actual_start, a.actual_finish = s, f
            a.percent_complete = 100.0
            a.actual_duration = a.planned_duration
            a.remaining_duration = 0.0
            a.actual_labor_units = a.planned_labor_units
            a.remaining_labor_units = 0.0
            a.udfs = dict(a.udfs or {})
            a.udfs['COMMENTS'] = (
                f'Closed out in v46 on Holder 11/03, who splits this hall East '
                f'and West and reports both halves actual-complete. Span is his '
                f'earliest East start to his latest West finish, {s} to {f}. '
                f'Supersedes the v42 derived start.')
            log.append(('close on Holder actuals', hall, a.activity_id, a.name,
                        was, f'Completed {s} to {f}'))
            print(f'  {hall} {nm}: {was}  ->  Completed {s} to {f}')
            n += 1

            for r in pre[a.uid]:
                q = byuid.get(r.predecessor_uid)
                if q is not None and q.actual_finish and q.actual_finish > f:
                    print(f'      out of sequence on the actuals: predecessor '
                          f'{q.name} finished {q.actual_finish}, after this')
                    log.append(('flag, out of sequence', hall, a.activity_id,
                                a.name, f'predecessor {q.name} finished '
                                f'{q.actual_finish}',
                                'both complete, nothing forward depends on it, '
                                'field call'))

    after = finish_of(p)
    gain = (dt.date.fromisoformat(before) - dt.date.fromisoformat(after)).days
    print(f'\nv46 out  finish {after}   '
          f'({"no change" if gain == 0 else f"{gain} days earlier"})')

    print('\nDH 201 chain now:')
    for a in sorted([x for x in p.activities if 'DH 201' in path(x)],
                    key=lambda x: (x.early_start or '9999')):
        print(f'  {(a.name or "")[:44]:<46}{a.early_start}->{a.early_finish} '
              f'[{a.status[:11]:<11}] tf={(a.total_float or 0)/8:>5.0f}d')

    print('\nphase milestones against Holder:')
    HOLD = {'Substantial Completion (PH1)': '2027-05-28',
            'Substantial Completion (PH2)': '2027-07-12',
            'Substantial Completion (PH3)': '2027-08-23'}
    for k, his in HOLD.items():
        a = next(x for x in p.activities if (x.name or '').strip() == k)
        d = (dt.date.fromisoformat(a.early_finish) - dt.date.fromisoformat(his)).days
        print(f'  {k:<32}ours {a.early_finish}  his {his}  {abs(d)} days '
              f'{"behind" if d > 0 else "ahead"}')

    c = cycles(p)
    print(f'\ncycles: {c}')
    assert c == 0

    write_p6_xml(p, DST)
    print(f'wrote {DST}')


if __name__ == '__main__':
    main()
