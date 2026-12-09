"""MDC1: load the skid assemblies and underground telecom, then rebalance the bars.

Work that has actual dates and no hours on it was holding its burn in the
Labour Record instead of on the activity. The skid assemblies are the clear
case: nine rows, seven of them in progress right now at 62 to 95 percent, and
not one carried an hour. Underground telecom in the slab areas is the same.
Both are JER electrical and both get six men.

Site Telecomm/Power keeps its zero. It finished 2026-09-02, it feeds only the
urea tank installation, and being complete it drags nothing. 112 days of
utility coordination is not crew work.

Loading these does not add hours to the job. It moves them out of the Labour
Record and onto the activity that earned them, so the bars are recomputed
afterwards from payroll minus what the activities now record. Granularity
goes up, the total does not move.
"""

import sys, re, json, collections, copy, datetime as dt
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates, ResourceAssignment
from openpyxl import load_workbook

SRC, DST, CURVE = sys.argv[1], sys.argv[2], sys.argv[3]
LAB = re.compile(r'^MDC1\.LAB\.')
SKIP = re.compile(r'^MDC1\.(LAB|IND|UND)\.')
MON = {m: i+1 for i, m in enumerate(
    ['January','February','March','April','May','June','July','August',
     'September','October','November','December'])}

def D(x):
    try: return dt.date.fromisoformat(str(x)[:10])
    except (TypeError, ValueError): return None

def main():
    ws = load_workbook(CURVE, data_only=True)['Sheet1']
    pay = {}
    for r in list(ws.values)[3:]:
        if not r or not r[0]: continue
        try: d = dt.date(int(r[0]), MON[str(r[2])], int(r[3]))
        except Exception: continue
        if isinstance(r[5], (int, float)) and r[5]: pay[d] = float(r[5])
    WD = next(iter(pay)).weekday()
    def wk(d): return d + dt.timedelta(days=(WD - d.weekday()) % 7)
    def span(w):
        """the working days a payroll week covers, Mon-Sat"""
        return [w - dt.timedelta(days=i) for i in range(6, -1, -1)
                if (w - dt.timedelta(days=i)).weekday() < 6]

    p = load_xml(SRC)
    DDATE = D(p.data_date)
    # A payroll week that runs past the data date only belongs in the schedule
    # for the days up to it. The rest has not happened as far as the schedule
    # is concerned, and recording it as actual would put hours in the future.
    clipped = {}
    for w, v in list(pay.items()):
        d = span(w)
        inside = [x for x in d if x <= DDATE]
        if not inside:
            clipped[w] = (v, 0.0); pay.pop(w); continue
        if len(inside) < len(d):
            share = round(v * len(inside) / len(d), 1)
            clipped[w] = (v, share); pay[w] = share
    for w, (full, part) in sorted(clipped.items()):
        print(f'payroll week ending {w} straddles the {DDATE} data date: '
              f'{full:,.0f} h -> {part:,.0f} h for the days inside it')
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    fin0 = max((a.early_finish or '' for a in p.activities))


    # ---- load the JER work that has actual dates and no hours
    CREW = 6
    TARGET = re.compile(r'\.SK\.AS\.|MEP Underground Telecom', re.I)
    loaded = []
    for a in p.activities:
        if LAB.match(a.activity_id or ''): continue
        if (a.planned_labor_units or 0) > 0: continue
        if 'Milestone' in (a.activity_type or ''): continue
        nm = a.name or ''
        if not (TARGET.search(a.activity_id or '') or TARGET.search(nm)): continue
        if re.search(r'plumbing|WBO|by others', nm, re.I): continue
        d = (a.planned_duration or 0) / 10.0
        if d <= 0: continue
        h = round(CREW * 10.0 * d, 1)
        pct = (a.percent_complete or 0) / 100.0 if a.status != 'Not Started' else 0.0
        if a.actual_finish: pct = 1.0
        a.planned_labor_units = h
        a.actual_labor_units = round(h * pct, 2)
        a.remaining_labor_units = round(h - a.actual_labor_units, 2)
        a.udfs = dict(a.udfs or {})
        a.udfs['Number of Electricians'] = str(CREW)
        a.udfs['Comments'] = (
            f'Loaded at {CREW} men. This row carried actual dates and no hours, so its '
            f'burn was sitting in the Labour Record instead of here. '
            f'{a.percent_complete or 0:.0f}% complete.')[:248]
        loaded.append((a, h, pct))
    print(f'loaded {len(loaded)} rows at {CREW} men: '
          f'{sum(x[1] for x in loaded):,.0f} h planned, '
          f'{sum(x[1]*x[2] for x in loaded):,.0f} h of it already spent')
    for a, h, pct in sorted(loaded, key=lambda x: -x[1])[:12]:
        print(f'   {h:7,.0f} h  {(a.planned_duration or 0)/10:4.0f}d  '
              f'{pct*100:5.0f}%  {a.activity_id:24} {a.name[:36]}')

    # what the activities already record, week by week, in progress rows
    # spread from their actual start to the data date
    act = collections.Counter()
    for a in p.activities:
        if LAB.match(a.activity_id or ''): continue
        h = a.actual_labor_units or 0
        if h <= 0: continue
        s = D(a.actual_start)
        if not s: continue
        e = D(a.actual_finish) or DDATE
        if e < s: e = s
        days = [d for d in (s + dt.timedelta(n) for n in range((e - s).days + 1))
                if d.weekday() < 6] or [s]
        per = h / len(days)
        for d in days: act[wk(d)] += per
    on_acts = sum(act.values())
    print(f'activities already record {on_acts:,.0f} h of the {sum(pay.values()):,.0f} h '
          f'payroll  ({on_acts/sum(pay.values())*100:.0f}%)')

    # keyed on uid; Activity is not hashable
    bars = {a.uid: wk(D(a.actual_finish) or D(a.actual_start))
            for a in p.activities if LAB.match(a.activity_id or '')}
    byuid = {a.uid: a for a in p.activities}
    print(f'Labour Record bars in the file: {len(bars)}')

    # a bar for any payroll week with none, clamped to the data date
    missing = sorted(set(pay) - set(bars.values()))
    nextA = max(int(a.uid) for a in p.activities if str(a.uid).isdigit()) + 1
    tmpl = byuid[max(bars, key=lambda u: bars[u])]
    for w in missing:
        inside = [x for x in span(w) if x <= DDATE]
        s, f = inside[0], inside[-1]
        a = copy.deepcopy(tmpl); a.uid = str(nextA); nextA += 1
        a.activity_id = 'MDC1.LAB.REC.' + w.strftime('%Y%m%d')
        a.name = f'Labour Record - week of {s:%m/%d/%Y}'
        a.actual_start = s.isoformat(); a.actual_finish = f.isoformat()
        a.planned_start = s.isoformat(); a.planned_finish = f.isoformat()
        a.early_start = a.early_finish = a.late_start = a.late_finish = None
        a.status = 'Completed'; a.percent_complete = 100.0
        a.planned_duration = a.actual_duration = max(1, len(inside)) * 10.0
        a.remaining_duration = 0.0
        a.udfs = dict(a.udfs or {})
        p.activities.append(a); bars[a.uid] = w; byuid[a.uid] = a
        print(f'   added {a.activity_id} for week ending {w} '
              f'({s} to {f}, clamped to the data date)')

    # set every bar to payroll minus what the activities carry
    # Snap every bar to the working days of its own payroll week, clamped to
    # the data date. Three of them ran 7 and 8 days and straddled a week
    # boundary, which spread their hours across two payroll weeks and threw
    # the curve out by up to 2,750 h a week even though the total was right.
    snapped = 0
    for u, w in bars.items():
        a = byuid[u]
        inside = [x for x in span(w) if x <= DDATE]
        if not inside: continue
        s0, f0 = inside[0], inside[-1]
        if D(a.actual_start) != s0 or D(a.actual_finish) != f0:
            a.actual_start = s0.isoformat(); a.actual_finish = f0.isoformat()
            a.planned_start = s0.isoformat(); a.planned_finish = f0.isoformat()
            a.planned_duration = a.actual_duration = len(inside) * 10.0
            a.remaining_duration = 0.0
            snapped += 1
    print(f'bars snapped to their own payroll week: {snapped}')

    # Where the activities now record more than payroll for a week, the bar
    # floors at zero and the excess has nowhere to go, so the grand total
    # drifts above payroll. Report those weeks and settle the difference
    # across the bars that do carry hours, so the total lands on payroll.
    over = {w: act[w] - pay.get(w, 0.0) for w in act if act[w] > pay.get(w, 0.0) + 1}
    if over:
        print(f'weeks where the activities now exceed payroll: {len(over)}')
        for w, v in sorted(over.items()):
            print(f'   {w}  payroll {pay.get(w,0):>8,.0f}  activities {act[w]:>8,.0f}  '
                  f'{v:>+7,.0f}')
    want_bars = sum(pay.values()) - on_acts
    raw = {w: max(0.0, pay.get(w, 0.0) - act.get(w, 0.0)) for w in set(pay) | set(act)}
    draw = sum(raw.values())
    adj = (want_bars / draw) if draw > 0 else 1.0
    if abs(adj - 1.0) > 1e-9:
        print(f'bars scaled by {adj:.6f} so the total lands on payroll '
              f'({draw:,.0f} -> {want_bars:,.0f} h)')

    tot = 0.0; moved = []
    for u, w in sorted(bars.items(), key=lambda kv: kv[1]):
        a = byuid[u]
        need = round(max(0.0, pay.get(w, 0.0) - act.get(w, 0.0)) * adj, 1)
        old = a.actual_labor_units or 0
        a.planned_labor_units = need          # budget holds the hours up
        a.actual_labor_units = need
        a.remaining_labor_units = 0.0
        a.status = 'Completed'; a.percent_complete = 100.0
        dur = a.planned_duration or 0
        men = round(need / dur, 1) if dur > 0 else 0
        a.udfs = dict(a.udfs or {})
        a.udfs['Number of Electricians'] = str(int(round(men)))
        a.udfs['Comments'] = (
            f'Payroll for the week ending {w:%m/%d/%Y} was {pay.get(w,0):,.0f} h. '
            f'Schedule activities already record {act.get(w,0):,.0f} h of it, so this '
            f'bar carries the remaining {need:,.0f} h. Budget equals actual so the bar '
            f'holds the hours up without showing a variance.')[:248]
        tot += need; moved.append((a.activity_id, w, old, need))
    print(f'\nbars now carry {tot:,.0f} h')
    print(f'check: {on_acts:,.0f} on activities + {tot:,.0f} in bars = {on_acts+tot:,.0f}'
          f'  vs payroll {sum(pay.values()):,.0f}  '
          f'(diff {on_acts+tot-sum(pay.values()):+,.0f})')

    # rebuild assignments, with the bars' dates so P6 spreads them over the week
    res = (p.resources or [None])[0]
    p.resource_assignments = []
    n = 1; zero = 0
    for a in p.activities:
        h = a.planned_labor_units or 0
        if h <= 0: continue
        ah = a.actual_labor_units or 0
        dur = a.planned_duration or 0
        upt = round(h / dur, 4) if dur > 0 else 0.0
        remd = (a.remaining_duration if a.remaining_duration is not None else dur) or 0.0
        rupt = round(max(0.0, h - ah) / remd, 4) if remd > 0 else 0.0
        ass = ResourceAssignment(
            uid=str(800000 + n), activity_uid=a.uid, resource_uid=res.uid,
            planned_units=h, actual_units=ah,
            remaining_units=round(max(0.0, h - ah), 2),
            planned_cost=0.0, actual_cost=0.0, rate=res.rate or 0.0,
            role_uid=None, extras={})
        ass.planned_units_per_time = upt
        ass.remaining_units_per_time = rupt
        if a.actual_start: ass.actual_start_date = a.actual_start
        if a.actual_finish: ass.actual_finish_date = a.actual_finish
        p.resource_assignments.append(ass)
        if upt == 0: zero += 1
        n += 1
    print(f'\nassignments {len(p.resource_assignments):,}, Units/Time zero on {zero}')

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    plan = sum(a.planned_labor_units or 0 for a in p.activities)
    actl = sum(a.actual_labor_units or 0 for a in p.activities)
    rem = sum(a.remaining_labor_units or 0 for a in p.activities)
    ra = sum(x.planned_units or 0 for x in p.resource_assignments)
    raa = sum(x.actual_units or 0 for x in p.resource_assignments)
    print(f'planned {plan:,.0f} h   actual {actl:,.0f} h   remaining {rem:,.0f} h')
    print(f'assignments planned {ra:,.0f}  actual {raa:,.0f}   '
          f'agree {abs(plan-ra)<2 and abs(actl-raa)<2}')
    print(f'at completion = planned total = {plan:,.0f} h   '
          f'against the 750,000 ceiling {plan-750000:+,.0f}')
    bad = [a for a in p.activities if a.actual_finish and D(a.actual_finish) > DDATE]
    print(f'rows with an actual finish past the {DDATE} data date: {len(bad)}')
    assert not bad
    labmen = [int((byuid[u].udfs or {}).get('Number of Electricians') or 0)
              for u in bars]
    print(f'headcount the bars imply: min {min(labmen)} max {max(labmen)} '
          f'(workers report baseline peak was 333)')
    print(f'finish {fin0} -> {max((a.early_finish or "" for a in p.activities))}')
    mx = max((len(str(v)) for a in p.activities for v in (a.udfs or {}).values() if v), default=0)
    print(f'longest UDF {mx} (limit 255)')
    write_p6_xml(p, DST, include_resources=str(res.uid))
    print(f'wrote {DST}')

main()
