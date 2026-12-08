import sys, collections, re, datetime as dt
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.schedule_model import compute_dates
p=load_xml(sys.argv[1])
compute_dates(p,hold_unlinked_dates=True,apply_dates=False)
byuid={a.uid:a for a in p.activities}
W={w.uid:w for w in p.wbs_nodes}
pre=collections.defaultdict(list); suc=collections.defaultdict(list)
for r in p.relations:
    pre[r.successor_uid].append(r); suc[r.predecessor_uid].append(r)
tasks=[a for a in p.activities]
nopre=[a for a in tasks if not pre[a.uid]]
nosuc=[a for a in tasks if not suc[a.uid]]
print(f'activities {len(tasks):,}   no predecessor {len(nopre):,}   no successor {len(nosuc):,}')
ty=collections.Counter(r.type for r in p.relations)
print('relation types:',dict(ty))
lag=[r for r in p.relations if (r.lag or 0)!=0]
print(f'ties with a lag {len(lag)}   negative lag {sum(1 for r in lag if r.lag<0)}')
con=collections.Counter(a.constraint_type for a in p.activities if a.constraint_type)
print('constraints:',dict(con))
# open ends excluding completed work and the project finish milestones
openf=[a for a in nosuc if not a.actual_finish]
opens=[a for a in nopre if not a.actual_start]
print(f'\nopen ends that still matter: {len(openf)} with no successor, {len(opens)} with no predecessor')
g=collections.Counter('.'.join((a.activity_id or '').split('.')[:3]) for a in openf)
print('  missing successor, by area:')
for k,v in g.most_common(18): print(f'    {v:4}  {k}')
g=collections.Counter('.'.join((a.activity_id or '').split('.')[:3]) for a in opens)
print('  missing predecessor, by area:')
for k,v in g.most_common(18): print(f'    {v:4}  {k}')
print('\nsample rows with no successor:')
for a in openf[:14]:
    print(f'    {a.activity_id:26} {a.name[:52]:54} {(a.planned_duration or 0)/8:5.1f}d  tf {a.total_float}')
print('\nsample rows with no predecessor:')
for a in opens[:14]:
    print(f'    {a.activity_id:26} {a.name[:52]:54} es {a.early_start}  con {a.constraint_type}')
fin=max((a.early_finish or '' for a in p.activities))
print(f'\nproject finish {fin}')
crit=[a for a in p.activities if (a.total_float or 0)<=0 and not a.actual_finish]
print(f'rows at or below zero float, not complete: {len(crit)}')
