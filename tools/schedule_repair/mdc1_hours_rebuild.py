#!/usr/bin/env python3
"""
MDC1 hours rebuilt from the electrician counts at 10 hours per man-day.

    planned labor units = electricians x 10 x duration in days

Applied to v50_counts (the October baseline) and v54 (current).  Only the
labour unit fields change.  Durations, logic, actuals, dates and the counts
themselves are untouched, and both files assert the finish date did not move.

Duration in days is taken as the stored hours divided by 8, which is what the
current calendar says.  See the note printed at the end about restating
durations if the calendar moves to 6 days at 10 hours.

Progress is preserved: the actual and remaining split follows each activity's
own percent complete, so a row that was 40 per cent done stays 40 per cent
done on the new total rather than losing or gaining earned hours.

Left alone, matching how the counts were handled:
  the CUP, whatever it says
  WBO rows, another trade's hours
  milestones, which carry no labour
  the JER payroll records
  any row with no electrician count, since there is nothing to compute from
"""
import sys, re, collections
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
JOBS = [('v50_counts', 'v50_final'), ('v54', 'v55')]
H = 10.0                      # hours per man-day, per the field
CAL_HOURS_PER_DAY = 8.0       # what the current calendar says
log = []


def run(src, dst):
    p = load_xml(f'{SCR}/MDC1_logic_repaired_{src}.xml')
    W = {w.uid: w for w in p.wbs_nodes}

    def pth(a):
        o, w = [], W.get(a.wbs_uid)
        while w:
            o.append(w.name or '')
            w = W.get(w.parent_uid)
        return ' / '.join(reversed(o))

    def cnt(a):
        v = (a.udfs or {}).get('Number of Electricians')
        try:
            return int(str(v).strip())
        except Exception:
            return None

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    before_fin = max((a.early_finish or '' for a in p.activities))
    tot_before = sum(a.planned_labor_units or 0 for a in p.activities)

    skip = collections.Counter()
    changed = 0
    moved_hours = 0.0
    for a in p.activities:
        path = pth(a)
        name = a.name or ''
        if 'Labour Record' in path:
            skip['payroll record'] += 1
            continue
        if (a.activity_type or '').endswith('Milestone'):
            skip['milestone'] += 1
            continue
        if re.search(r'\*+\s*WBO|\bWBO\b', name):
            skip['WBO, another trade'] += 1
            continue
        if re.search(r'\bCUP\b', path + ' ' + name, re.I):
            skip['CUP, left alone'] += 1
            continue
        men = cnt(a)
        if men is None:
            skip['no electrician count'] += 1
            continue
        if men == 0:
            skip['count is zero, office work'] += 1
            continue
        days = (a.planned_duration or 0) / CAL_HOURS_PER_DAY
        if days <= 0:
            skip['no duration'] += 1
            continue
        old = a.planned_labor_units or 0.0
        new = round(men * H * days, 1)
        if abs(new - old) < 0.05:
            skip['already correct'] += 1
            continue
        # keep the earned share where there is one
        pct = (a.percent_complete or 0) / 100.0
        if a.actual_finish:
            pct = 1.0
        elif old > 0 and (a.actual_labor_units or 0) > 0:
            pct = min(1.0, (a.actual_labor_units or 0) / old)
        a.planned_labor_units = new
        a.actual_labor_units = round(new * pct, 2)
        a.remaining_labor_units = round(new - a.actual_labor_units, 2)
        log.append((dst, pth(a).split(' / ')[-1], a.activity_id, name, men,
                    round(days, 2), round(old, 1), new,
                    round(old / (days * men), 2) if (days and men) else '',
                    H, round(a.percent_complete or 0, 1)))
        moved_hours += new - old
        changed += 1

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    after_fin = max((a.early_finish or '' for a in p.activities))
    assert after_fin == before_fin, f'dates moved {before_fin} -> {after_fin}'
    tot_after = sum(a.planned_labor_units or 0 for a in p.activities)

    print(f'\n{src} -> {dst}   data date {p.data_date}, finish {after_fin} (unchanged)')
    print(f'   rebuilt {changed} rows at {H:.0f} h per man-day')
    for k in sorted(skip):
        print(f'   skipped, {k:<34}{skip[k]:>5}')
    print(f'   planned labour units  {tot_before:>12,.0f} h  ->  {tot_after:>12,.0f} h'
          f'   ({tot_after - tot_before:+,.0f} h)')
    write_p6_xml(p, f'{SCR}/MDC1_logic_repaired_{dst}.xml')
    print(f'   wrote {SCR}/MDC1_logic_repaired_{dst}.xml')
    return tot_before, tot_after


def main():
    res = {}
    for src, dst in JOBS:
        res[dst] = run(src, dst)

    from openpyxl import Workbook
    wb = Workbook()
    first = True
    for dst in [d for _, d in JOBS]:
        rows = [r for r in log if r[0] == dst]
        ws = wb.active if first else wb.create_sheet(dst)
        ws.title = dst
        first = False
        ws.append(['Area', 'Activity ID', 'Activity Name', 'Electricians',
                   'Duration (d)', 'Hours before', 'Hours after',
                   'Old hours per man-day', 'New hours per man-day',
                   'Percent complete'])
        for r in sorted(rows, key=lambda x: (x[1], x[3])):
            ws.append(list(r[1:]))
        ws.freeze_panes = 'A2'
        for c, w in zip('ABCDEFGHIJ', (24, 26, 50, 13, 13, 14, 13, 21, 21, 17)):
            ws.column_dimensions[c].width = w
    out = f'{SCR}/MDC1_hours_rebuilt.xlsx'
    wb.save(out)
    print(f'\nwrote {out}  ({len([r for r in log if r[0] == "v55"])} rows per file)')

    print('\nNOTE ON THE CALENDAR, worth reading before you switch it.')
    print('  Durations are stored in HOURS in the XML, not days. A 2 day')
    print('  activity is held as 16 hours because the calendar is 8 h/day.')
    print('  Put that same file on a 6 day, 10 hour calendar and P6 reads')
    print('  16 hours as 1.6 days, so every duration shrinks by a fifth and')
    print('  the dates pull in on their own.')
    print('  If you want the day counts preserved, the stored hours have to be')
    print('  restated from 8 to 10 per day as well, which is a separate pass.')
    print('  Say the word and I will do it; the hours rebuilt here do not')
    print('  depend on it, because they are men x 10 x days either way.')


if __name__ == '__main__':
    main()
