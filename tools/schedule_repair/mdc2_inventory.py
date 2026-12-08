import sys, collections, datetime as dt
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.schedule_model import compute_dates

SRC=sys.argv[1]
p=load_xml(SRC)
print(f'activities {len(p.activities):,}  relations {len(p.relations):,}  '
      f'wbs {len(p.wbs_nodes):,}  resources {len(p.resources or []):,}  '
      f'assignments {len(p.resource_assignments or []):,}')
print('data date', p.data_date)
print('calendars', [(c.name, c.hours_per_day) for c in (p.calendars or [])])

st=collections.Counter(a.status for a in p.activities)
ty=collections.Counter(a.activity_type for a in p.activities)
print('\nstatus     ', dict(st))
print('type       ', dict(ty))

done=[a for a in p.activities if a.actual_finish]
started=[a for a in p.activities if a.actual_start and not a.actual_finish]
print(f'\nactual finish recorded {len(done):,}   actual start only {len(started):,}')
if done:
    d=sorted(str(a.actual_finish)[:10] for a in done)
    print(f'  actual finishes run {d[0]} to {d[-1]}')
if started:
    d=sorted(str(a.actual_start)[:10] for a in started)
    print(f'  open actual starts run {d[0]} to {d[-1]}')

hrs=sum(a.planned_labor_units or 0 for a in p.activities)
ah=sum(a.actual_labor_units or 0 for a in p.activities)
ra=sum(x.planned_units or 0 for x in (p.resource_assignments or []))
loaded=[a for a in p.activities if (a.planned_labor_units or 0)>0]
print(f'\nplanned labor units {hrs:,.0f} h   actual {ah:,.0f} h   assignments {ra:,.0f} h')
print(f'activities carrying hours {len(loaded):,} of {len(p.activities):,}')
tasks=[a for a in p.activities if 'Milestone' not in (a.activity_type or '')]
zero=[a for a in tasks if (a.planned_labor_units or 0)<=0]
print(f'task rows with no hours {len(zero):,}')
dur=sum((a.planned_duration or 0)/8 for a in zero)
print(f'  their duration totals {dur:,.0f} activity-days')

# man-day rate on loaded rows
r=[]
for a in loaded:
    d=(a.planned_duration or 0)/8
    men=(a.udfs or {}).get('Number of Electricians')
    if d>0 and men:
        try: m=float(men)
        except Exception: continue
        if m>0: r.append(a.planned_labor_units/(m*d))
if r:
    print(f'implied hours per man-day on {len(r)} rows: min {min(r):.2f} max {max(r):.2f} '
          f'median {sorted(r)[len(r)//2]:.2f}')
udf=collections.Counter(k for a in p.activities for k in (a.udfs or {}))
print('\nUDF fields in use:', dict(udf))

# WBS tree, top two levels
W={w.uid:w for w in p.wbs_nodes}
roots=[w for w in p.wbs_nodes if w.parent_uid is None or w.parent_uid not in W]
cnt=collections.Counter()
for a in p.activities:
    w=W.get(a.wbs_uid); 
    while w is not None and w.parent_uid in W and W[w.parent_uid] not in roots:
        w=W[w.parent_uid]
    if w is not None: cnt[(w.code, w.name)]+=1
print(f'\nroots: {[(w.code,w.name) for w in roots]}')
print('\ntop level WBS by activity count:')
for k,v in cnt.most_common(25): print(f'  {v:6,}  {str(k[0])[:22]:24} {str(k[1])[:52]}')

# fire alarm presence
fa=[a for a in p.activities if 'fire alarm' in (a.name or '').lower()
    or ' fa ' in f' {(a.name or "").lower()} '
    or (a.activity_id or '').find('.FA.')>=0]
print(f'\nfire alarm looking rows: {len(fa)}')
for a in fa[:25]: print(f'  {a.activity_id:28} {a.name[:62]}')
