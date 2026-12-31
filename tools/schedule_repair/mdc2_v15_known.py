import sys,re,collections,json;sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
S='/tmp/claude-0/s/872804745886/scratchpad/'
def fam(s):
    for pat,f in ((r'\bHVR?\s*1\d\d|HV Rooms','HV'),(r'\bMV\s*1\d\d|MV Rooms','MV'),(r'\bERR?\s*[12]\d\d|Electrical Rooms','ER'),(r'Data Hall|\b(DH|GL)\s*\d{3}','HALL'),(r'\bCUP\b|Lineup','CUP'),(r'Gen\s*3\d\d|Generator','GEN')):
        if re.search(pat,s,re.I):return f
    return 'X'
def norm(n):
    n=re.sub(r'\*+|\bWBO\b|\bWBS\b',' ',n);n=re.sub(r'\b(ERR?|MV|HVR?|Gen|GL|DH) ?\d+(-R)?\b|\(.*?\)|[A-Z]+-CUP-\d+',' ',n).lower();n=re.sub(r'[^a-z0-9]+',' ',n).replace('overhead','oh').replace('penatration','penetration');n=re.sub(r'\brough ins?\b|\brough in s\b','rough in',n);n=re.sub(r'\b(east|west|\d+)\b',' ',n);return re.sub(r'\s+',' ',n).strip()
if __name__=='__main__':
    out={}
    for t,f in(('M1','MDC1_v64_final.xml'),('M3','MDC3_INT52_v5_native.xml')):
        p=load_xml(S+f);W={w.uid:w for w in p.wbs_nodes};c=collections.defaultdict(collections.Counter);d=collections.defaultdict(list)
        for a in p.activities:
            v=a.udfs.get('Number of Electricians')
            if not v or not str(v).replace('.','').isdigit() or not float(v):continue
            q=[];w=W.get(a.wbs_uid)
            while w:q.append(w.name or '');w=W.get(w.parent_uid)
            q=' / '.join(q)
            if 'Labour Record' in q or 'Indirect' in q:continue
            k=fam(a.name) if fam(a.name)!='X' else fam(q);c[k,norm(a.name)][int(float(v))]+=1;d[k,norm(a.name)].append((a.planned_duration or 0)/10)
        out[t]={f'{k}|{n}':dict(v) for (k,n),v in c.items()}
        print('==',t);[print('  ',k,n[:58],dict(v.most_common(5)),'d',round(sorted(d[k,n])[len(d[k,n])//2],1)) for (k,n),v in sorted(c.items()) if sum(v.values())>=(3 if t=='M1' else 4)]
    json.dump(out,open(S+'work/known.json','w'))
