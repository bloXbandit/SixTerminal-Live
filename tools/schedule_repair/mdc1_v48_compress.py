#!/usr/bin/env python3
"""
MDC1 v48.  The three compression changes that rest on Holder's own numbers,
plus the last two actuals he reports and we had open.

Every lever on the remaining critical path was measured first.  Most bought
nothing, and they are recorded here rather than applied:

    skid -> pulls crew walk, FS to SS+0 (8 ties)     2 days, and SS+3 was worse
    PH2 Level 4 Functional Testing 44d -> 24d        0 days
    PH3 L4 Cx Finish <- TCO (PH2), FS to SS          1 day

Applied, because each is Holder's own figure or a real overlap:

  B  Mechanical Piping Testing 12d -> 10d.  His duration for the same work.
  C  Mechanical Piping Flush / Full now SS+5d behind Mechanical Piping
     Testing instead of FS+0.  Flushing a section can begin while testing
     continues on others; this is the single biggest remaining lever at
     10 days on Phase 1.
  D  Building Finals 12d and 7d -> 5d.  His duration.
  E  ER 203's Drywall Framing and Wall Rough In's closed on his actuals.
     These were the last two rows in the 508 we match by room and name where
     he reports complete before our data date and we still had the row open.

What this version does not claim: the remaining gap to Holder is not a
modelling artifact.  After the actuals reconciliation in v40, v41, v46 and
here, and the logic repairs in v45 and v47, only two unrecorded actuals were
left in the matched set and the logic levers are worth about a fortnight in
total.  What remains is a genuine difference in forecast duration and
sequence between our build-out and his targets, and it should be carried to
the GC as that rather than compressed away in the file.
"""
import sys, re, collections, datetime as dt
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
SRC = f'{SCR}/MDC1_logic_repaired_v47.xml'
DST = f'{SCR}/MDC1_logic_repaired_v48.xml'
RX = re.compile(r'\(([A-Za-z]{2,4}\s*\d{3}[A-Za-z]?)\)\s*$')
ER203 = {'Drywall Framing **WBO': ('2026-07-13', '2026-07-16'),
         "Wall Rough In's":       ('2026-08-06', '2026-08-11')}
log = []


def finish_of(p):
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    return max((a.early_finish or '' for a in p.activities))


def report(p, label):
    end = finish_of(p)
    out = [f'{label}  end {end}']
    for ph, his in (('PH1', '2027-05-28'), ('PH2', '2027-07-12'), ('PH3', '2027-08-23')):
        a = next(x for x in p.activities
                 if (x.name or '').strip() == f'Substantial Completion ({ph})')
        d = (dt.date.fromisoformat(a.early_finish) - dt.date.fromisoformat(his)).days
        out.append(f'{ph} {a.early_finish} ({d:+d}d)')
    print('  ' + '   '.join(out))
    return end


def main():
    p = load_xml(SRC)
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

    before = report(p, 'v47 in ')
    byuid = {a.uid: a for a in p.activities}

    # B
    n = 0
    for a in p.activities:
        if (a.name or '').strip() == 'Mechanical Piping Testing' and not a.actual_finish:
            old = (a.planned_duration or 0) / 8
            a.planned_duration = a.remaining_duration = 10 * 8.0
            log.append(('duration to Holder', '-', a.activity_id, a.name,
                        f'{old:.0f}d', '10d, his figure for the same work'))
            n += 1
    print(f'  B  Mechanical Piping Testing -> 10d on {n} rows')

    # C
    n = 0
    for r in p.relations:
        q, s = byuid.get(r.predecessor_uid), byuid.get(r.successor_uid)
        if (q is not None and s is not None
                and (q.name or '').strip() == 'Mechanical Piping Testing'
                and 'Flush' in (s.name or '') and r.type == 'Finish to Start'):
            r.type, r.lag = 'Start to Start', 5 * 8.0
            log.append(('tie to SS', '-', s.activity_id, s.name,
                        'FS+0 behind Mechanical Piping Testing',
                        'SS+5d, flushing a section can begin while testing '
                        'continues on others'))
            n += 1
    print(f'  C  Piping Flush now SS+5d behind Testing on {n} ties')

    # D
    n = 0
    for a in p.activities:
        if (a.name or '').strip() == 'Building Finals' and not a.actual_finish:
            old = (a.planned_duration or 0) / 8
            if old != 5:
                a.planned_duration = a.remaining_duration = 5 * 8.0
                log.append(('duration to Holder', '-', a.activity_id, a.name,
                            f'{old:.0f}d', '5d, his figure'))
                n += 1
    print(f'  D  Building Finals -> 5d on {n} rows')

    # E
    n = 0
    for a in p.activities:
        if ro(a) != 'ER 203':
            continue
        key = (a.name or '').strip()
        if key in ER203 and not a.actual_finish:
            s, f = ER203[key]
            a.status = 'Completed'
            a.actual_start, a.actual_finish = s, f
            a.percent_complete = 100.0
            a.actual_duration = a.planned_duration
            a.remaining_duration = 0.0
            a.actual_labor_units = a.planned_labor_units
            a.remaining_labor_units = 0.0
            log.append(('close on Holder actuals', 'ER 203', a.activity_id,
                        a.name, 'was open', f'Completed {s} to {f} per Holder'))
            n += 1
    print(f'  E  ER 203: closed {n} rows on Holder\'s actuals')

    after = report(p, 'v48 out')
    gain = (dt.date.fromisoformat(before) - dt.date.fromisoformat(after)).days
    print(f'  net {gain} days on the project finish')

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
    wb = Workbook(); ws = wb.active; ws.title = 'v48'
    ws.append(['Change', 'Room', 'Activity ID', 'Activity Name', 'Before', 'After'])
    for row in log:
        ws.append(list(row))
    for c, wd in zip('ABCDEF', (22, 9, 26, 44, 36, 62)):
        ws.column_dimensions[c].width = wd
    out = f'{SCR}/MDC1_v48_compression.xlsx'
    wb.save(out)
    print(f'wrote {out}  ({len(log)} rows)')


if __name__ == '__main__':
    main()
