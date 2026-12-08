"""MDC2 v11: put electrician counts on the CUP line-up rows, matching MDC3.

MDC2 and MDC3 carry the same four CUP line-up row types, 36 of each, at the
same durations. MDC3's counts are taken as given:

  QA/QC Inspections and Checklists   2 men over 5 days
  Ready to Energize                  1 man  over 1 day
  Energization                       1 man  over 1 day
  Start-Up                           1 man  over 1 day
  MSG to CUP Feeder Pulls            6 men  over 4 days
  MSG to MSG pull / Load Bank Loop   5 men  over 3 days

MDC3 costs those rows at 8 hours a man-day because its CUP rows were never
re-rated. MDC2 is on a 10 hour man-day throughout, so the counts carry over
and the hours follow MDC2's own basis. The MSG to MSG pull rows already had a
crew of 6 here from the general pull rule; they come down to MDC3's 5, since a
load bank loop is the lighter of the two pulls.

Whatever this adds comes back out of the Direct Scope Not Yet Detailed
placeholder, so the total holds on the 605,446 h baseline.
"""
import sys, re, collections
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates, ResourceAssignment

SRC, DST = sys.argv[1], sys.argv[2]
H = 10.0; RATE = 98.07

# taken from MDC3, not chosen here
MDC3 = [
    (r'qa ?/ ?qc inspections and checklists', 2),
    (r'ready to energize',                    1),
    (r'energization',                         1),
    (r'start-?up',                            1),
    (r'msg to cup feeder pulls',              6),
    (r'msg to msg pull|load bank loop',       5),
]

def main():
    p = load_xml(SRC)
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    tot0 = sum(a.planned_labor_units or 0 for a in p.activities)
    fin0 = max((a.early_finish or '' for a in p.activities))

    cup = [a for a in p.activities
           if 'CUP' in (a.name or '') or '.CUP' in (a.activity_id or '')
           or re.search(r'msg to msg pull|load bank loop', (a.name or ''), re.I)]
    print(f'CUP and line-up rows in MDC2: {len(cup)}   '
          f'hours before {sum(a.planned_labor_units or 0 for a in cup):,.0f}')

    hit = collections.Counter(); hrs = collections.Counter(); miss = []
    for a in cup:
        n = (a.name or '').lower()
        c = next((v for k, v in MDC3 if re.search(k, n)), None)
        if c is None:
            miss.append(a); continue
        d = (a.planned_duration or 0) / 8.0
        if d <= 0: continue
        h = round(c * H * d, 1)
        if a.actual_finish: pct = 1.0
        elif a.actual_start: pct = min(1.0, (a.percent_complete or 0) / 100.0)
        else: pct = 0.0
        a.udfs = dict(a.udfs or {}); a.udfs['Number of Electricians'] = str(c)
        a.planned_labor_units = h
        a.actual_labor_units = round(h * pct, 2)
        a.remaining_labor_units = round(h - a.actual_labor_units, 2)
        hit[c] += 1; hrs[c] += h
    print(f'\n{"crew":>5} {"rows":>5} {"hours":>10}  (crew taken from MDC3)')
    for c in sorted(hit, reverse=True):
        print(f'{c:>5} {hit[c]:>5} {hrs[c]:>10,.0f}')
    print(f'rows in the CUP branch with no MDC3 counterpart, left as they are: {len(miss)}')
    g = collections.Counter(re.sub(r'\s*\([^)]*\)', '', a.name or '').strip() for a in miss)
    for k, v in g.most_common(10): print(f'   {v:4}  {k[:60]}')

    after = sum(a.planned_labor_units or 0 for a in cup)
    print(f'\nCUP hours now {after:,.0f}')
    tot = sum(a.planned_labor_units or 0 for a in p.activities)
    delta = tot - tot0
    print(f'schedule total moved {delta:+,.0f} h')

    und = [a for a in p.activities if (a.activity_id or '').startswith('MDC2.UND.')
           and (a.planned_labor_units or 0) > 0]
    und_h = sum(a.planned_labor_units for a in und)
    if abs(delta) > 1 and und_h > delta:
        keep = (und_h - delta) / und_h
        for a in und:
            a.planned_labor_units = round(a.planned_labor_units * keep, 1)
            a.actual_labor_units = 0.0
            a.remaining_labor_units = a.planned_labor_units
            dd = max(1, (a.planned_duration or 8) / 8)
            a.udfs = dict(a.udfs or {})
            a.udfs['Number of Electricians'] = str(max(1, round(a.planned_labor_units / (H * dd))))
        print(f'placeholder {und_h:,.0f} -> '
              f'{sum(a.planned_labor_units for a in und):,.0f} h to absorb it')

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

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    tot = sum(a.planned_labor_units or 0 for a in p.activities)
    ra = sum(x.planned_units or 0 for x in p.resource_assignments)
    print(f'\nhours {tot0:,.0f} -> {tot:,.0f}   assignments {ra:,.0f}   agree {abs(tot-ra)<2}')
    print(f'rows carrying hours {sum(1 for a in p.activities if (a.planned_labor_units or 0)>0):,}')
    print(f'finish {fin0} -> {max((a.early_finish or "" for a in p.activities))}')
    write_p6_xml(p, DST)
    print(f'wrote {DST}')

main()
