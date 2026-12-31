import sys,re,json,pickle,collections
sys.path.insert(0,'/home/user/SixTerminal-Live');sys.path.insert(0,'/tmp/claude-0/s/872804745886/scratchpad/repair')
from known import fam,norm,S
KN=json.load(open(S+'work/known.json'))
def table():
    t={}
    for src in('M3','M1'):   # MDC-1 (the workbook itself) wins
        for k,v in KN[src].items():
            f,n=k.split('|');n=re.sub(r' (mech line up )?data center.*$','',n);t[(f,n)]=int(max(v,key=lambda x:(v[x],int(x))))
    return t
TB=table()
EX=[ # (family regex, name regex, count, source) checked first
 ('ER|MV|HV',r'oh rough in elec|electrical oh fire|oh rough in fa',8,'your 8 for overhead electrical/FA'),
 ('HALL',r'install electrical oh|oh branch elec',10,'MDC-3'),('HALL',r'hangers and double|mep oh hangers',3,'MDC-3'),('HALL',r'pull control|term control',4,'workbook, controls connection'),('HALL',r'cable tray',4,'MDC-3'),
 ('HALL',r'pull from edp|pull from skid',8,'MDC-3'),('HALL',r'term from',4,'MDC-3'),('HALL',r'in wall mep|electrical rough in',7,'workbook'),('HALL',r'install lighting',6,'workbook'),('HALL',r'ceiling grid devices',8,'workbook'),('HALL',r'set cp|set edp',3,'MDC-3'),('HALL',r'set cdu',5,'MDC-3'),('HALL',r'set fan',4,'MDC-3'),('HALL',r'vesda',4,'workbook'),('HALL',r'energize',2,'v14'),
 ('HV',r'pulls',8,'workbook'),('HV',r'terminations',4,'workbook'),('HV',r'wall|in wall',4,'workbook'),('HV',r'gis',3,'workbook'),('HV',r'test',4,'workbook'),('HV',r'start ups|ready',3,'workbook'),('HV',r'trim',2,'workbook'),
 ('MV',r'pulls and final',8,'workbook'),('MV',r'station batt',4,'MDC-3'),('MV',r'wall rough|in wall',5,'workbook'),
 ('ER|MV|HV|HALL',r'mep in wall|wall rough',3,'workbook'),
 ('.',r'bus duct',5,'workbook'),('CUP',r'pull wire',4,'v14'),('CUP',r'terminate wire',3,'v14'),('CUP',r'chiller lineup',4,'workbook'),('CUP',r'oh branch|oh electrical',8,'workbook'),('CUP',r'oh mv',6,'workbook'),('CUP',r'install lights',4,'workbook'),('CUP',r'hangers|pipe supp',6,'v14'),
]
def known(u,a,path,h0,days):
    s=a.name;f=fam(s)
    if f=='X':f=fam(path)
    n=norm(s)
    for fr,nr,c,w in EX:
        if re.search(fr,f) and re.search(nr,n):return c,w
    if (f,n) in TB:return TB[(f,n)],'workbook'
    if ('X',n) in TB:return TB[('X',n)],'workbook'
    return None,None
if __name__=='__main__':
    Q=pickle.load(open(S+'work/b5.pkl','rb'));p=Q['p'];A={a.uid:a for a in p.activities};W={w.uid:w for w in p.wbs_nodes};BK=Q['BK'];HR=Q['HRS'];BUD=Q['BUD']
    C={c.uid:c.hours_per_day for c in p.calendars}
    z=collections.defaultdict(lambda:[0,0,0]);mi=collections.Counter()
    up=lambda k:{1:1,2:3,3:5,4:6,5:7,6:8,7:9,8:10,9:11,10:12}.get(k,k)
    for u,b in BK.items():
        a=A[u];q=[];w=W.get(a.wbs_uid)
        while w:q.append(w.name);w=W.get(w.parent_uid)
        d=a.remaining_duration/C[a.calendar_uid];k,_=known(u,a,' / '.join(q),0,d)
        if k is None:mi[re.sub(r'\(.*|\d','',a.name)[:44]]+=1;k=int(max(1,round(Q['H0'][u]/8/(Q['H0'][u] and d or 1)))) if d else 1;k=min(k,8)
        x=C[a.calendar_uid]*d;z[b][0]+=k*x;z[b][1]+=up(k)*x;z[b][2]+=HR[u][2]
    for b,v in z.items():print(f'{b:34s} at your counts {v[0]:8,.0f}  boosted max {v[1]:8,.0f}  needed {v[2]:8,.0f}')
    print([round(sum(v[i] for v in z.values())) for i in range(3)]);print('no known count',mi.most_common(70))
