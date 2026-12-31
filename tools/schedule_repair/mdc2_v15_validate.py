import sys,re,collections,datetime as D
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.schedule_model import compute_dates
f=sys.argv[1];raw=open(f,encoding='utf-8').read();p=load_xml(f);A={a.uid:a for a in p.activities}
n=lambda ok,m:print('ok  ' if ok else 'FAIL',m)
b={u:(a.planned_start,a.planned_finish) for u,a in A.items()}
print('cals',[(c.uid,c.name,c.hours_per_day,len(c.holidays)) for c in p.calendars],'dd',p.data_date,p.id,p.name)
p.calendars.sort(key=lambda c:c.uid!='649')
compute_dates(p,hold_unlinked_dates=False,apply_dates=False)
mv=[(A[u].activity_id,b[u][0],A[u].early_start) for u in A if A[u].status=='Not Started' and str(b[u][0])[:10]!=str(A[u].early_start)[:10]];n(not mv,f'dates in file equal logic dates, off {len(mv)} {mv[:3]}')
ids=[a.activity_id for a in p.activities];n(len(ids)==len(set(ids)),f'{len(ids)} unique ids')
n(max(map(len,ids))<=40 and max(len(a.name) for a in p.activities)<=120 and max(len(w.name) for w in p.wbs_nodes)<=100 and max(len(str(w.code)) for w in p.wbs_nodes)<=40,'id/name/folder lengths')
n(max(len(str(v)) for a in p.activities for v in a.udfs.values())<=255,'field text under 255')
sib=collections.Counter((w.parent_uid,w.code) for w in p.wbs_nodes);n(max(sib.values())==1,'folder codes unique')
n(all(r.predecessor_uid in A and r.successor_uid in A for r in p.relations),f'{len(p.relations)} ties valid {collections.Counter(r.type for r in p.relations)}')
pr=collections.Counter(r.successor_uid for r in p.relations);su=collections.Counter(r.predecessor_uid for r in p.relations)
o=[a for a in p.activities if a.status!='Completed']
print('open rows without predecessor',len([a for a in o if not pr[a.uid]]),[(a.activity_id,a.status[:3]) for a in o if not pr[a.uid] and a.status=='Not Started'][:12]);print('without successor',[a.activity_id for a in o if not su[a.uid]])
n(all(not(a.actual_start and a.actual_start[:10]>='2026-12-07') and not(a.actual_finish and a.actual_finish[:10]>='2026-12-07') for a in p.activities),'no actual dates past the data date')
n(all((a.status=='Completed')==bool(a.actual_finish) for a in p.activities),'finish dates match status')
n(all(a.status!='Not Started' or a.early_start[:10]>='2026-12-07' for a in p.activities),'nothing open starts before data date')
print('status',collections.Counter(a.status for a in p.activities),'date gates',sum(bool(a.constraint_type) for a in p.activities),'Resource blocks',raw.count('<Resource>'),raw.count('<ResourceAssignment>'))
print('hours',sum(a.planned_labor_units or 0 for a in p.activities),sum(a.actual_labor_units or 0 for a in p.activities),sum(a.remaining_labor_units or 0 for a in p.activities))
W={w.uid:w for w in p.wbs_nodes};print('top folders',[w.name for w in p.wbs_nodes if w.parent_uid not in W or W[w.parent_uid].parent_uid not in W])
z={r.successor_uid for r in p.relations}
bad=[(A[r.predecessor_uid].activity_id,A[r.successor_uid].activity_id) for r in p.relations if A[r.successor_uid].status!='Not Started' and A[r.predecessor_uid].status!='Completed'];print('started rows waiting on open work',len(bad),bad[:4])
