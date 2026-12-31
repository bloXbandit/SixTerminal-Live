import sys;sys.path.insert(0,"/tmp/claude-0/s/872804745886/scratchpad/repair")
from rooms import RF,RO,D
from collections import Counter,defaultdict
def starts(R):
    o={}
    for (t,k),v in R.items():
        kk=(t,k[:3] if t=='Gen' else k);s=min(x[1] for x in v);o[kk]=min(o.get(kk,s),s)
    return o
SF,SO=starts(RF),starts(RO)
def summ(S,t):
    x=sorted(v for k,v in S.items() if t is None or k[0]==t);w=Counter(v-D.timedelta(v.weekday()) for v in x)
    return dict(n=len(x),first=x[0],p90=x[int(round(.9*len(x)))-1],last=x[-1],mx=max(w.values()),wk=max(w,key=w.get))
if __name__=='__main__':
    for t in('ER','MV/HV','Gen',None):print(t,'\n ',summ(SF,t),'\n ',summ(SO,t))
    for l,S in(('F',SF),('O',SO)):print(l,sorted(Counter(v.strftime('%Y-%m') for v in S.values()).items()), 'before 10/1',sum(v<D.date(2026,10,1) for v in S.values()),'10/1-12/31',sum(D.date(2026,10,1)<=v<=D.date(2026,12,31) for v in S.values()))
    print(set(k for k in SF if k[0]=='Gen')-set(k for k in SO if k[0]=='Gen'))
