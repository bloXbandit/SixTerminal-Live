import json,re,datetime as D
from collections import defaultdict,Counter
S='/tmp/claude-0/s/872804745886/scratchpad/work/'
F=json.load(open(S+'feb.json'));O=json.load(open(S+'oct.json'));d=D.date.fromisoformat
EL=r'(?i)electrical|electric|feeder|install lighting|lb breakers|^set gis|start ups of equipment|testing and terminate'
def rooms(X,oct):
    R=defaultdict(list)
    for i,v in X.items():
        if not re.search(EL,v['name']):continue
        q=i.split('.')
        if oct:
            m=re.search(r'\((Gen|ERR|ER|MV|HVR|HV)\s*-?\s*(\d{3})',v['name'])
            if q[1]=='GN' and m: k=('Gen',m.group(2)+(q[2] if m.group(2) in('324','307','326','327','328') else ''))
            elif m and q[1].startswith('PH') and q[1]!='x': k=({'ERR':'ER','ER':'ER','MV':'MV/HV','HV':'MV/HV','HVR':'MV/HV'}.get(m.group(1)),m.group(1)+m.group(2))
            else:continue
        else:
            if q[1]=='GEN' and q[2].isdigit():k=('Gen',q[2])
            elif q[1].startswith('PH') and q[2] in('ER','MV') and q[3].isdigit():k=({'ER':'ER','MV':'MV/HV'}[q[2]],q[1]+q[2]+q[3])
            else:continue
        R[k].append((v['name'],d(v['s']),d(v['f'])))
    return R
RF,RO=rooms(F,0),rooms(O,1)
if __name__=='__main__':
    for l,R in(('FEB',RF),('OCT',RO)):print(l,Counter(k[0] for k in R),sorted(k[1] for k in R if k[0]!='ER'))
    wk=[D.date(2026,5,31)+D.timedelta(7*i) for i in range(58)]
    act=lambda R,t,w:sum(1 for k,v in R.items() if (t is None or k[0]==t) and any(s<=w and f>w-D.timedelta(7) for _,s,f in v))
    for t in('Gen','ER','MV/HV',None):
        a=[act(RF,t,w) for w in wk];b=[act(RO,t,w) for w in wk]
        print(t,'peak FEB',max(a),wk[a.index(max(a))],'OCT',max(b),wk[b.index(max(b))],'weeks>=15',sum(x>=15 for x in a),sum(x>=15 for x in b),'room-weeks',sum(a),sum(b))
    for w,x,y in zip(wk,[act(RF,None,w) for w in wk],[act(RO,None,w) for w in wk]):print(w,x,y,end=' | ')
    print()
    for t in('Gen','ER','MV/HV'):
        for l,R in(('FEB',RF),('OCT',RO)):
            st=sorted(min(s for _,s,f in v) for k,v in R.items() if k[0]==t);en=sorted(max(f for _,s,f in v) for k,v in R.items() if k[0]==t)
            print(t,l,'starts',[f'{x.month}/{x.day}' for x in st],'first',st[0],'last start',st[-1],'last end',en[-1])
    print([ (k,sorted(v,key=lambda x:x[1])) for k,v in RF.items() if k[1] in('PH2ER205',)],[(k,sorted(v,key=lambda x:x[1])) for k,v in RO.items() if k[1]=='ER205'])
