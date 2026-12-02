#!/usr/bin/env python3
"""
MDC1: restate durations and lags from an 8 hour day to a 10 hour day, so the
day counts hold when the calendar moves to 6 days at 10 hours.

Durations and lags are stored in HOURS in the P6 XML, not days. A 2 day
activity is held as 16 hours because the calendar says 8 hours a day. Put that
file on a 10 hour calendar untouched and P6 reads 16 hours as 1.6 days, so
every duration shrinks by a fifth and the dates pull in for no real reason.

Everything in hours is therefore multiplied by 10/8:

    planned, remaining and actual duration on every activity
    the lag on every relation, so a 1 day lag stays 1 day and not 0.8
    each calendar's hours per day, 8 to 10, and hours per week, 40 to 60

Labour units are NOT touched. They were rebuilt as men x 10 x days and the day
count is exactly what this pass preserves, so they are already right.

Three checks run, and the script stops if any fails:
  every activity's duration in days is unchanged
  every relation's lag in days is unchanged
  scaling the file back down by 10/8 reproduces the source file's dates
    exactly, which proves this is a pure restatement and nothing structural
    moved

Dates are deliberately NOT reported for the restated file. This engine assumes
8 hours a day in its own arithmetic, so it would read the new durations as 25
per cent longer. The real dates come from P6 once the 6 day 10 hour calendar
is live there, and they will IMPROVE, because the working week goes from 40
hours to 60. That gain is real and separate from this restatement.
"""
import sys, collections, copy
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
JOBS = [('v50_final', 'v50_final_10hr'), ('v55', 'v56')]
OLD_H, NEW_H = 8.0, 10.0
K = NEW_H / OLD_H
DAYS_PER_WEEK = 6


def dates_of(p):
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    return {a.activity_id: (a.early_start, a.early_finish) for a in p.activities}


def run(src, dst):
    p = load_xml(f'{SCR}/MDC1_logic_repaired_{src}.xml')
    base_dates = dates_of(p)
    old_dur = {a.activity_id: (a.planned_duration or 0) for a in p.activities}
    old_lag = {r.uid: (r.lag or 0) for r in p.relations}
    old_units = sum(a.planned_labor_units or 0 for a in p.activities)

    nd = nl = 0
    for a in p.activities:
        for f in ('planned_duration', 'remaining_duration', 'actual_duration'):
            v = getattr(a, f, None)
            if v:
                setattr(a, f, round(v * K, 4))
                if f == 'planned_duration':
                    nd += 1
    for r in p.relations:
        if r.lag:
            r.lag = round(r.lag * K, 4)
            nl += 1
    ncal = 0
    for c in (p.calendars or []):
        if getattr(c, 'hours_per_day', None):
            c.hours_per_day = NEW_H
        if getattr(c, 'hours_per_week', None):
            c.hours_per_week = NEW_H * DAYS_PER_WEEK
        if getattr(c, 'hours_per_month', None):
            c.hours_per_month = round(NEW_H * DAYS_PER_WEEK * 52 / 12, 2)
        if getattr(c, 'hours_per_year', None):
            c.hours_per_year = NEW_H * DAYS_PER_WEEK * 52
        ncal += 1

    # check 1: day counts preserved
    bad = [aid for aid, v in old_dur.items()
           if v and abs((next(a for a in p.activities if a.activity_id == aid)
                         .planned_duration / NEW_H) - (v / OLD_H)) > 1e-6]
    assert not bad, f'duration in days changed on {len(bad)} rows: {bad[:4]}'
    # check 2: lag days preserved
    badl = [r.uid for r in p.relations
            if old_lag.get(r.uid) and abs((r.lag / NEW_H) -
                                          (old_lag[r.uid] / OLD_H)) > 1e-6]
    assert not badl, f'lag in days changed on {len(badl)} ties'
    # check 3: scale back down and the dates must match the source exactly
    q = copy.deepcopy(p)
    # the calendars must come back down too, or the comparison is meaningless:
    # 8 hour durations read against a 10 hour calendar are not the source file
    for c in (q.calendars or []):
        if getattr(c, 'hours_per_day', None):
            c.hours_per_day = OLD_H
        if getattr(c, 'hours_per_week', None):
            c.hours_per_week = OLD_H * 5
        if getattr(c, 'hours_per_month', None):
            c.hours_per_month = round(OLD_H * 5 * 52 / 12, 2)
        if getattr(c, 'hours_per_year', None):
            c.hours_per_year = OLD_H * 5 * 52
    for a in q.activities:
        for f in ('planned_duration', 'remaining_duration', 'actual_duration'):
            v = getattr(a, f, None)
            if v:
                setattr(a, f, v / K)
    for r in q.relations:
        if r.lag:
            r.lag = r.lag / K
    back = dates_of(q)
    diff = [aid for aid in base_dates if back.get(aid) != base_dates[aid]]
    assert not diff, f'round trip moved {len(diff)} activities: {diff[:4]}'
    new_units = sum(a.planned_labor_units or 0 for a in p.activities)
    assert abs(new_units - old_units) < 1, 'labour units must not change here'

    print(f'\n{src} -> {dst}   data date {p.data_date}')
    print(f'   durations restated   {nd:>5} activities')
    print(f'   lags restated        {nl:>5} relations')
    print(f'   calendars set to {NEW_H:.0f} h/day, {NEW_H*DAYS_PER_WEEK:.0f} h/week'
          f'   ({ncal} calendars)')
    print(f'   labour units unchanged at {new_units:,.0f} h')
    print(f'   day counts preserved on every activity and every lag: yes')
    print(f'   scale-back round trip reproduces source dates exactly:  yes')
    write_p6_xml(p, f'{SCR}/MDC1_logic_repaired_{dst}.xml')
    print(f'   wrote {SCR}/MDC1_logic_repaired_{dst}.xml')
    # a worked example
    ex = next(a for a in p.activities
              if (a.planned_duration or 0) and old_dur.get(a.activity_id))
    print(f'   example: {(ex.name or "")[:40]}  '
          f'{old_dur[ex.activity_id]:.0f}h at 8/day = '
          f'{old_dur[ex.activity_id]/8:.2f}d  ->  '
          f'{ex.planned_duration:.0f}h at 10/day = {ex.planned_duration/10:.2f}d')


def main():
    for src, dst in JOBS:
        run(src, dst)
    print('\nWhat to expect in P6')
    print('  The working week goes from 5 x 8 = 40 hours to 6 x 10 = 60, a 50')
    print('  per cent rise in capacity per week. Day counts are unchanged, so')
    print('  the same work now spans fewer calendar weeks and the dates will')
    print('  pull in, by roughly a third on any stretch that is purely')
    print('  duration driven. That gain is real, not an artefact: it is what')
    print('  working Saturdays and ten hour days buys.')
    print('  Do not compare the restated files against the old finish dates in')
    print('  this engine. It assumes 8 hours a day, so it reads the restated')
    print('  durations as 25 per cent longer than they are.')


if __name__ == '__main__':
    main()
