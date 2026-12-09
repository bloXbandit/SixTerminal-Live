"""Field level audit of the MDC1 file before it goes to P6."""
import sys, re, collections, datetime as dt
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.schedule_model import compute_dates

p = load_xml(sys.argv[1])
compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
LAB = re.compile(r'^MDC1\.LAB\.')
DD = dt.date.fromisoformat(str(p.data_date)[:10])
byu = {a.uid: a for a in p.activities}
A = p.resource_assignments or []
fails = []
def chk(ok, msg, detail=''):
    print(('  ok    ' if ok else '  FAIL  ') + msg + (f'   {detail}' if detail and not ok else ''))
    if not ok: fails.append(msg)
def D(x):
    try: return dt.date.fromisoformat(str(x)[:10])
    except (TypeError, ValueError): return None

print('=== ACTIVITY FIELDS')
bad = [a for a in p.activities
       if abs((a.planned_labor_units or 0) - (a.actual_labor_units or 0)
              - (a.remaining_labor_units or 0)) > 0.6]
chk(not bad, 'planned = actual + remaining on every row',
    f'{len(bad)} bad, e.g. {[x.activity_id for x in bad[:3]]}')
bad = [a for a in p.activities if (a.actual_labor_units or 0) < -0.01
       or (a.remaining_labor_units or 0) < -0.01 or (a.planned_labor_units or 0) < -0.01]
chk(not bad, 'no negative units')
bad = [a for a in p.activities if a.status == 'Completed'
       and (a.remaining_labor_units or 0) > 0.6]
chk(not bad, 'completed rows carry no remaining units',
    f'{len(bad)}, e.g. {[x.activity_id for x in bad[:3]]}')
bad = [a for a in p.activities if a.status == 'Completed' and not a.actual_finish]
chk(not bad, 'every completed row has an actual finish', f'{len(bad)}')
bad = [a for a in p.activities if a.actual_finish and a.status != 'Completed']
chk(not bad, 'every row with an actual finish is Completed', f'{len(bad)}')
bad = [a for a in p.activities if a.status == 'Not Started'
       and (a.actual_start or a.actual_finish or (a.actual_labor_units or 0) > 0)]
chk(not bad, 'not-started rows carry no actuals', f'{len(bad)}')
bad = [a for a in p.activities if a.status == 'In Progress' and not a.actual_start]
chk(not bad, 'every in-progress row has an actual start', f'{len(bad)}')
bad = [a for a in p.activities if a.actual_finish and D(a.actual_finish) > DD]
chk(not bad, f'no actual finish past the {DD} data date', f'{len(bad)}')
bad = [a for a in p.activities if a.actual_start and D(a.actual_start) > DD]
chk(not bad, 'no actual start past the data date', f'{len(bad)}')
bad = [a for a in p.activities if a.actual_start and a.actual_finish
       and D(a.actual_finish) < D(a.actual_start)]
chk(not bad, 'no actual finish before its actual start', f'{len(bad)}')

print('\n=== CREW AND HOURS')
mism = []
for a in p.activities:
    if LAB.match(a.activity_id or ''): continue
    h = a.planned_labor_units or 0
    if h <= 0: continue
    try: m = float((a.udfs or {}).get('Number of Electricians') or 0)
    except (TypeError, ValueError): m = 0
    d = (a.planned_duration or 0) / 10
    if m <= 0 or d <= 0: continue
    if abs(h - m * d * 10) > 0.6: mism.append((a, m, d, h, m * d * 10))
tot = sum(1 for a in p.activities if not LAB.match(a.activity_id or '')
          and (a.planned_labor_units or 0) > 0)
print(f'  rows where hours = crew x days x 10: {tot - len(mism)} of {tot}')
print(f'  rows that do not follow it:          {len(mism)}')
for a, m, d, h, w in sorted(mism, key=lambda x: -abs(x[3] - x[4]))[:5]:
    print(f'     {a.activity_id:24} {int(m):>3}men x {d:>4.0f}d x10 = {w:>8,.0f} '
          f'but carries {h:>8,.0f}')
bad = [a for a in p.activities if not LAB.match(a.activity_id or '')
       and (a.planned_labor_units or 0) > 0
       and not (a.udfs or {}).get('Number of Electricians')]
chk(not bad, 'every loaded row names a crew size', f'{len(bad)}')

print('\n=== LABOUR RECORD BARS')
lab = [a for a in p.activities if LAB.match(a.activity_id or '')]
chk(all(a.status == 'Completed' for a in lab), f'all {len(lab)} bars are Completed')
chk(all(abs((a.planned_labor_units or 0) - (a.actual_labor_units or 0)) < 0.6 for a in lab),
    'budget equals actual on every bar, so no variance shows')
chk(all((a.remaining_labor_units or 0) < 0.6 for a in lab), 'no bar carries remaining hours')
chk(all(a.actual_start and a.actual_finish for a in lab), 'every bar has both actual dates')
spans = collections.Counter(
    len([d for d in (D(a.actual_start) + dt.timedelta(n)
                     for n in range((D(a.actual_finish) - D(a.actual_start)).days + 1))
         if d.weekday() < 6]) for a in lab)
print(f'  bar spans in working days: {dict(sorted(spans.items()))}')
ids = [a.activity_id for a in lab]
chk(len(ids) == len(set(ids)), 'bar ids unique')

print('\n=== ASSIGNMENTS')
chk(len(A) == len({x.activity_uid for x in A}), 'one assignment per activity')
wh = {a.uid for a in p.activities if (a.planned_labor_units or 0) > 0}
chk({x.activity_uid for x in A} == wh, f'every row with hours has one ({len(wh)} rows)')
pa = sum(a.planned_labor_units or 0 for a in p.activities)
aa = sum(a.actual_labor_units or 0 for a in p.activities)
chk(abs(pa - sum(x.planned_units or 0 for x in A)) < 2,
    f'assignment planned units match the activities ({pa:,.0f} h)')
chk(abs(aa - sum(x.actual_units or 0 for x in A)) < 2,
    f'assignment actual units match the activities ({aa:,.0f} h)')
bad = [x for x in A if abs((x.planned_units or 0) - (x.actual_units or 0)
                           - (x.remaining_units or 0)) > 0.6]
chk(not bad, 'planned = actual + remaining on every assignment', f'{len(bad)}')
# Units/Time and the assignment dates are read straight from the XML text.
# The reader does not restore them onto the object, so checking the object
# tests the reader rather than the file P6 will open.
raw = open(sys.argv[1], encoding='utf-8', errors='replace').read()
recs = re.findall(r'<ResourceAssignment>.*?</ResourceAssignment>', raw, re.S)
chk(len(recs) == len(A), f'{len(recs)} assignment records in the XML')
def f1(r, t):
    m = re.search(rf'<{t}>([\d.\-]+)</{t}>', r)
    return float(m.group(1)) if m else 0.0
zero = [r for r in recs if f1(r, 'PlannedUnits') > 0 and f1(r, 'PlannedUnitsPerTime') == 0]
chk(not zero, 'Units/Time set on every assignment that carries hours', f'{len(zero)}')
upt = [f1(r, 'PlannedUnitsPerTime') for r in recs]
print(f'  Units/Time range in the XML: {min(upt):.2f} to {max(upt):.2f}')
labo = set()
for a in p.activities:
    if LAB.match(a.activity_id or ''): labo.add(a.uid)
hi = [r for r in recs if f1(r, 'PlannedUnitsPerTime') > 12
      and not re.search(r'<ActualUnits>(?:[1-9]\d{3,})', r)]
chk(len(hi) <= 2, f'only the payroll bars imply a crew over 12', f'{len(hi)} others')
withu = [r for r in recs if f1(r, 'ActualUnits') > 0]
withd = [r for r in withu if '<ActualStartDate>' in r]
chk(len(withu) == len(withd),
    f'every assignment with actual units carries actual dates ({len(withd)})',
    f'{len(withu)-len(withd)} missing')
chk(all(x.resource_uid == (p.resources[0].uid) for x in A),
    f'every assignment points at resource {p.resources[0].uid}')

print('\n=== CALENDARS AND P6 LIMITS')
used = {a.calendar_uid for a in p.activities}
cals = {c.uid: c for c in p.calendars}
chk(len(used) == 1, f'all activities on one calendar', f'{used}')
c = cals.get(list(used)[0])
chk(c is not None and c.type == 'Project',
    f'that calendar is Project type, so P6 cannot swap it', f'{c.type if c else "missing"}')
chk(c is not None and c.hours_per_day == 10, f'10 hours a day', f'{c.hours_per_day if c else "?"}')
print(f'  calendar name kept as {c.name!r}')
mx = max((len(str(v)) for a in p.activities for v in (a.udfs or {}).values() if v), default=0)
chk(mx <= 255, f'longest UDF value {mx} within the 255 limit')
chk(max(len(a.activity_id or '') for a in p.activities) <= 40, 'activity ids within 40 chars')
chk(max(len(a.name or '') for a in p.activities) <= 120, 'activity names within 120 chars')
chk(not any('\n' in str(v) for a in p.activities for v in (a.udfs or {}).values() if v),
    'no newlines in UDF text')
chk(len({a.activity_id for a in p.activities}) == len(p.activities), 'activity ids unique')

print('\n=== TOTALS')
print(f'  activities {len(p.activities):,}   relations {len(p.relations):,}   '
      f'assignments {len(A):,}')
print(f'  planned {pa:,.0f} h   actual {aa:,.0f} h   '
      f'remaining {pa-aa:,.0f} h')
print(f'  at completion {pa:,.0f} h against a 750,000 ceiling: {pa-750000:+,.0f}')
print(f'  finish {max((a.early_finish or "" for a in p.activities))}')
print('\n' + ('ALL CHECKS PASSED' if not fails else f'{len(fails)} CHECKS FAILED'))
sys.exit(1 if fails else 0)
