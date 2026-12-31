"""Stage 1: load v14, map to October rows (OCTMAP[uid]=list of oct ids or explicit window)."""
import sys,re,json,collections,copy,datetime as D
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.schedule_model import *
S='/tmp/claude-0/s/872804745886/scratchpad/'
O=json.load(open(S+'work/oct.json'))
FIX=[(r'\bWal s\b','Walls'),(r'\bWall s\b','Walls'),(r'Pipin g','Piping'),(r'Fin ish','Finish'),(r'Inspectio ns','Inspections'),(r'Testin g','Testing'),(r'Suports','Supports'),(r'thro?u\b','thru'),(r'Leavout','Leave-out'),(r"Rough In's","Rough Ins"),(r'\(,','('),(r'Tie-in Fib er','Tie-in Fiber'),(r'Buil ding|Build in g|Buildin g','Building'),(r'Gen Rooms\)','Gen Rooms)'),(r'\s+\)',')'),(r'\s{2,}',' ')]
def clean(n):
    for a,b in FIX:n=re.sub(a,b,n)
    return n.strip()
for o in O.values():o['name']=clean(o['name'])
p=load_xml(S+'work/MDC2_v14_pending_resource.xml')
W={w.uid:w for w in p.wbs_nodes}
def path(u):
    r=[]
    while u in W:r.append(W[u].name);u=W[u].parent_uid
    return r[::-1][1:]
P={a.uid:path(a.wbs_uid) for a in p.activities}
ERM={'1':dict(zip('209 212 213 214 215 216 217 218'.split(),'ERR202 208 209 210 211 212 213 214'.split())),
     '2':dict(zip('201 202 203 204 205 206 207 208'.split(),'ERR201 201 202 203 204 205 206 207'.split())),
     '3':dict(zip('101 102 103 104 105 106 107 108'.split(),'ERR101 101 102 103 104 105 106 107'.split()))}
MVM={'107':'101','108':'102','109':'103','110':'104','111':'105','112':'106','113':'107','114':'108','115':'109'}
MVPH={**{str(i):'1' for i in range(101,106)},'106':'2','107':'2','108':'3','109':'3'}
MVHV={'101':'HV 101','102':'HV 104','105':'HV 105','106':'HVR 101-R','104':'HV 103','103':'HV 102'}
if __name__=='__main__':
    un=collections.defaultdict(list)
    for a in p.activities:
        q=' / '.join(P[a.uid])
        if re.search(r'^Phase \d.*(ER \d|ERR|MV|Gen \d|Data Hall|HV|LLE|Mech.*Line)|^Fire|^Indirect|^Precon|Slabs|Precast|Deep|Grade',q):continue
        o=O.get(a.activity_id)
        un[q].append((a.activity_id,a.name[:60],a.status[:4],str(a.planned_start)[:10],str(a.planned_finish)[:10],(o['name'][:40],o['s'],o['f'],'A' if o['fa'] else '') if o else None))
    for k,v in un.items():
        print('##',k)
        for x in v:print('   ',x)
    print(p.calendars,p.udf_types if hasattr(p,'udf_types') else '',[ (r.id,r.uid) for r in p.resources]);print(p.activities[500]);print(p.relations[5]);print(p.resource_assignments[0]);print({k:v for k,v in vars(p).items() if not isinstance(v,(list,dict))})
