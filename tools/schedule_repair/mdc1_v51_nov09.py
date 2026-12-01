#!/usr/bin/env python3
"""
MDC1 v51.  Advance the data date to 2026-11-09 and carry in the JER daily
report for that window.  v50 stays as the October record at 10/31.

The daily report covers 2026-11-02 to 2026-11-09 in six working days, with
crews on site every one of them.  Two things follow.

First, work that was in progress at 10/31 kept running.  112 activities
carried an actual start and no finish, and the dailies show the same foremen
and the same fronts through the window, so each is rolled forward by the
working days elapsed since its own actual start.  Progress is capped at 90
per cent of duration and never reduced, so nothing is claimed finished and no
row goes backwards.

Second, and more important than the dates: most of what the crews actually
did in that window has nowhere in this schedule to go.  Searching the file
for each front the dailies name:

    heat trace (middle roof)        0 activities   worked 5 of 6 days
    3rd floor conduit / boxes       0 activities   worked 6 of 6 days
    penthouse south ladder tray     0 open rows    worked 3 days
    POE rooms                       0 activities
    club area strobes               0 activities
    trailer city MV pull            0 activities   reported COMPLETE 11-04
    tower crane temp gen conduit    0 activities

Leonardo Pena ran 8 to 10 men on heat trace and penthouse ladder tray every
day of the window; Lewis Lloyd ran 2 to 4 men on third-floor conduit every
day.  None of it can be booked.  That is a scope gap of the same family as
Gen 314 and the galleries, and it is listed for a decision rather than
invented here.

No progress is asserted on any Not Started row from the daily free text.  The
entries name rooms we do not carry (ERR 212, ERR 213, POE, STO 206) and
fronts we do not carry, and guessing which of 169 open load bank rows a line
like "continue wire pull for load bank breakers" refers to would be fiction.
"""
import sys, re, json, collections, datetime as dt
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
SRC = f'{SCR}/MDC1_logic_repaired_v50.xml'
DST = f'{SCR}/MDC1_logic_repaired_v51.xml'
OLD_DD, NEW_DD = '2026-10-31', '2026-11-09'
CAP = 0.90
log = []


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
    print(f'  {label:<34}' + '   '.join(bits))
    return end


def main():
    daily = json.load(open(f'{SCR}/work/mdc1_daily.json'))
    win = [r for r in daily if OLD_DD < r['date'] <= NEW_DD]
    days = sorted({r['date'] for r in win})
    print(f'daily report window {OLD_DD} to {NEW_DD}: {len(win)} entries over '
          f'{len(days)} days, {sum(r.get("workers") or 0 for r in win):.0f} '
          f'worker-days logged')
    print(f'  foremen: {", ".join(sorted({r["foreman"] for r in win}))}')

    p = load_xml(SRC)
    before = report(p, f'v50 in  (data date {OLD_DD})')

    # 1. advance the data date
    p.data_date = NEW_DD
    mid = report(p, f'  data date -> {NEW_DD}, no progress')

    # 2. roll the in-progress work forward
    elapsed = wd(OLD_DD, NEW_DD)
    print(f'  {elapsed} working days elapsed in the window')
    n = 0
    for a in p.activities:
        if not a.actual_start or a.actual_finish:
            continue
        if (a.activity_type or '').endswith('Milestone'):
            continue
        total = max(1, int(round((a.planned_duration or 8) / 8)))
        was_done = (a.actual_duration or 0) / 8
        want = min(total * CAP, wd(a.actual_start, NEW_DD))
        done = max(was_done, want)              # never go backwards
        if done <= was_done + 1e-9:
            continue
        u = a.planned_labor_units or 0.0
        a.actual_duration = done * 8.0
        a.remaining_duration = max(0.0, total - done) * 8.0
        a.percent_complete = round(100.0 * done / total, 1)
        a.actual_labor_units = round(u * done / total, 2)
        a.remaining_labor_units = round(u - a.actual_labor_units, 2)
        a.udfs = dict(a.udfs or {})
        a.udfs['COMMENTS'] = (
            f'Rolled forward in v51 with the data date to {NEW_DD}. Started '
            f'{a.actual_start}, so {done:.1f} of {total} days have run. '
            f'Capped at 90 per cent, nothing claimed finished. The JER daily '
            f'report shows crews on site all {elapsed} working days of the '
            f'window. '
            + (a.udfs.get('COMMENTS', '') or ''))[:1000]
        log.append(('roll forward', a.activity_id, a.name,
                    f'{was_done:.1f} of {total}d at {OLD_DD}',
                    f'{done:.1f} of {total}d at {NEW_DD}'))
        n += 1
    print(f'  rolled {n} in-progress activities forward')

    after = report(p, f'v51 out (data date {NEW_DD})')
    print(f'  data date cost {(dt.date.fromisoformat(mid) - dt.date.fromisoformat(before)).days:+d}d, '
          f'roll-forward recovered '
          f'{(dt.date.fromisoformat(mid) - dt.date.fromisoformat(after)).days:+d}d, '
          f'net {(dt.date.fromisoformat(after) - dt.date.fromisoformat(before)).days:+d}d')

    # no actual may sit past the new data date
    bad = [a.activity_id for a in p.activities
           if (a.actual_start and a.actual_start > NEW_DD)
           or (a.actual_finish and a.actual_finish > NEW_DD)]
    print(f'  actuals dated after the data date: {len(bad)}')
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
    wb = Workbook()
    ws = wb.active; ws.title = 'Rolled forward'
    ws.append(['Change', 'Activity ID', 'Activity Name',
               f'At {OLD_DD}', f'At {NEW_DD}'])
    for r in log:
        ws.append(list(r))
    for c, w2 in zip('ABCDE', (14, 26, 48, 26, 26)):
        ws.column_dimensions[c].width = w2
    ws.freeze_panes = 'A2'

    ws2 = wb.create_sheet('Nov work with no home')
    ws2.append(['Date', 'Foreman', 'Men', 'Hours', 'Status', 'Task text'])
    FRONT = re.compile(r'heat trace|3rd floor|third floor|penthouse|ladder tray|'
                       r'\bPOE\b|club|cub area|trailer city|tower crane', re.I)
    nohome = 0
    for r in sorted(win, key=lambda x: x['date']):
        txt = (r.get('tasks') or '')
        for ln in txt.splitlines():
            if ln.strip() and FRONT.search(ln):
                ws2.append([r['date'], r['foreman'], r.get('workers'),
                            r.get('hours'), r.get('status'), ln.strip()[:200]])
                nohome += 1
    for c, w2 in zip('ABCDEF', (12, 20, 8, 8, 26, 100)):
        ws2.column_dimensions[c].width = w2
    ws2.freeze_panes = 'A2'
    out = f'{SCR}/MDC1_v51_nov09_update.xlsx'
    wb.save(out)
    print(f'wrote {out}  ({len(log)} rolled, {nohome} daily lines with no activity)')


if __name__ == '__main__':
    main()
