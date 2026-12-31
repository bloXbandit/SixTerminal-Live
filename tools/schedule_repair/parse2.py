import re,json,datetime as D
from collections import Counter
S='/tmp/claude-0/s/872804745886/scratchpad/work/'
dt=re.compile(r'\d{2}-[A-Z][a-z]{2}-\d{2}(?!\d)')
def pd(s): return D.datetime.strptime(s,'%d-%b-%y').date().isoformat()
def parse(f):
    out={};bad=[];tot=0;dup=0
    for ln in open(S+f,encoding='utf-8',errors='replace'):
        m=re.match(r'^\s*(MDC2\.\S+)\s+(.*)$',ln.rstrip())
        if not m: continue
        tot+=1;i,rest=m.groups();ds=list(dt.finditer(rest))[:2]
        n=re.match(r'(.*?)\s{2,}(\d+)\b',rest[:ds[0].start()] if ds else rest) or (re.match(r'(.*\S)\s+(\d+)\s*$',rest[:ds[0].start()]) if ds else None)
        if not ds or not n: bad.append(ln.strip()[:200]);continue
        a=pd(ds[0].group());b=pd(ds[1].group()) if len(ds)>1 else a
        if i in out: dup+=1
        if b<a: bad.append('REV '+ln.strip()[:200]);continue
        out[i]=dict(name=re.sub(r'\s+',' ',n.group(1)).strip(),dur=int(n.group(2)),s=a,f=b,sa=rest[ds[0].end():ds[0].end()+3].strip().startswith('A'),fa=len(ds)>1 and rest[ds[1].end():ds[1].end()+3].strip().startswith('A'))
    return out,bad,tot,dup
for f,o in(('exhS.txt','feb'),('exhS_oct.txt','oct')):
    a,b,t,d=parse(f);json.dump(a,open(S+o+'.json','w'));print(o,'lines',t,'parsed',len(a),'dup',d,'bad',len(b));[print('   ',x) for x in b[:5]]
