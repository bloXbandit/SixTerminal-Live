import sys, collections, re, datetime as dt
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.schedule_model import compute_dates
p=load_xml(sys.argv[1])
compute_dates(p,hold_unlinked_dates=True,apply_dates=False)
fail=[]
def chk(ok,msg):
    print(('  ok   ' if ok else '  FAIL ')+msg)
    if not ok: fail.append(msg)
# P6 import limits
mx=max((len(str(v)) for a in p.activities for v in (a.udfs or {}).values() if v),default=0)
chk(mx<=255, f'longest UDF text {mx} <= 255')
chk(max(len(a.activity_id or '') for a in p.activities)<=40,
    f'longest activity id {max(len(a.activity_id or "") for a in p.activities)} <= 40')
chk(max(len(a.name or '') for a in p.activities)<=120,
    f'longest activity name {max(len(a.name or "") for a in p.activities)} <= 120')
chk(max(len(w.name or '') for w in p.wbs_nodes)<=100,
    f'longest WBS name {max(len(w.name or "") for w in p.wbs_nodes)} <= 100')
chk(max(len(str(w.code or "")) for w in p.wbs_nodes)<=40,
    f'longest WBS code {max(len(str(w.code or "")) for w in p.wbs_nodes)} <= 40')
chk(not any('\n' in str(v) for a in p.activities for v in (a.udfs or {}).values() if v),
    'no newlines in UDF text')
# ids unique
ids=[a.activity_id for a in p.activities]
chk(len(ids)==len(set(ids)), f'activity ids unique ({len(ids)} rows)')
uids=[a.uid for a in p.activities]
chk(len(uids)==len(set(uids)), 'activity uids unique')
# relations point at real rows
byuid={a.uid for a in p.activities}
bad=[r for r in p.relations if r.predecessor_uid not in byuid or r.successor_uid not in byuid]
chk(not bad, f'all {len(p.relations)} relations point at real activities')
chk(not any(r.predecessor_uid==r.successor_uid for r in p.relations), 'no self ties')
# cycles
g=collections.defaultdict(list)
for r in p.relations: g[r.predecessor_uid].append(r.successor_uid)
idx={};low={};on={};st=[];cnt=[0];cyc=[]
for root in list(g):
    if root in idx: continue
    work=[(root,iter(g[root]))]; idx[root]=low[root]=cnt[0]; cnt[0]+=1; st.append(root); on[root]=True
    while work:
        x,it=work[-1]; adv=False
        for w in it:
            if w not in idx:
                idx[w]=low[w]=cnt[0]; cnt[0]+=1; st.append(w); on[w]=True
                work.append((w,iter(g[w]))); adv=True; break
            elif on.get(w): low[x]=min(low[x],idx[w])
        if adv: continue
        work.pop()
        if work: low[work[-1][0]]=min(low[work[-1][0]],low[x])
        if low[x]==idx[x]:
            comp=[]
            while True:
                w=st.pop(); on[w]=False; comp.append(w)
                if w==x: break
            if len(comp)>1: cyc.append(comp)
chk(not cyc, f'no cycles')
# hours in sync
tot=sum(a.planned_labor_units or 0 for a in p.activities)
ra=sum(x.planned_units or 0 for x in (p.resource_assignments or []))
chk(abs(tot-ra)<2, f'activity hours {tot:,.0f} match assignment hours {ra:,.0f}')
nass={x.activity_uid for x in (p.resource_assignments or [])}
withh={a.uid for a in p.activities if (a.planned_labor_units or 0)>0}
chk(nass==withh, f'every row with hours has an assignment ({len(withh)} rows)')
# actuals consistency
badst=[a for a in p.activities if a.actual_finish and a.status!='Completed']
chk(not badst, f'every row with an actual finish is Completed ({len(badst)} bad)')
over=[a for a in p.activities if (a.actual_labor_units or 0) > (a.planned_labor_units or 0)+0.5]
chk(not over, f'no row has actual hours above planned ({len(over)} bad)')
nf=[a for a in p.activities if a.actual_finish and (a.planned_labor_units or 0)>0
    and abs((a.actual_labor_units or 0)-(a.planned_labor_units or 0))>0.5]
chk(not nf, f'complete rows carry their full hours as actual ({len(nf)} bad)')
# open ends
pre=collections.defaultdict(int); suc=collections.defaultdict(int)
for r in p.relations: pre[r.successor_uid]+=1; suc[r.predecessor_uid]+=1
no_s=[a for a in p.activities if not suc[a.uid] and not a.actual_finish]
no_p=[a for a in p.activities if not pre[a.uid] and not a.actual_start]
print(f'\n  open ends: {len(no_s)} with no successor, {len(no_p)} with no predecessor')
ty=collections.Counter(r.type for r in p.relations)
print(f'  relations {len(p.relations):,}  {dict(ty)}')
print(f'  activities {len(p.activities):,}  wbs {len(p.wbs_nodes):,}  '
      f'assignments {len(p.resource_assignments or []):,}')
print(f'  hours {tot:,.0f}   actual {sum(a.actual_labor_units or 0 for a in p.activities):,.0f}')
print(f'  finish {max((a.early_finish or "" for a in p.activities))}')
print(f'\n{"ALL CHECKS PASSED" if not fail else str(len(fail))+" CHECKS FAILED"}')
sys.exit(1 if fail else 0)
