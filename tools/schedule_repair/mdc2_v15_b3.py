"""Stage 3: status at 12/7/26. Stage 4: logic. Then CPM and compare to October."""
import pickle
import b1
from b1 import *
B=pickle.load(open(S+'work/b2.pkl','rb'));p=B['p'];T=B['T'];DUR=B['DUR'];H0=B['H0'];GRP=B['GRP'];LANE=B['LANE'];ROOM=B['ROOM'];LOG=collections.defaultdict(list,B['LOG']);P=B['P'];ORIG=B['ORIG'];DEAD=B['DEAD'];OID=B['OID']
D_=D.date.fromisoformat;DD=D.date(2026,12,7);T1=D.timedelta(1)
XE={a.activity_id:a for a in load_xml(S+'mdc2_int/MDC-2_INT.xml').activities}
nat=load_xml(S+'mdc3zx/MDC-3- INT-52.xml');cal={c.uid:c for c in nat.calendars};C6=cal['649'];C5=cal['638']
hol5=set(C5.holidays);hol6=set(C6.holidays)
def wk(d,c):return d.weekday() in c.work_days and d.isoformat() not in c.holidays
def nxt(d,c):
    while not wk(d,c):d+=T1
    return d
def cnt(a,b,c):
    """working days from a to b, b excluded"""
    n=0
    while a<b:
        n+=wk(a,c);a+=T1
    return n
# drop the two February level 3 areas that October renumbered
z=[a.uid for a in p.activities if re.match(r'MDC2\.SOD\.L3\.A3[12]\.',a.activity_id)]
for u in z:LOG['removed'].append((next(a for a in p.activities if a.uid==u).activity_id,'L3 '+P[u][-1],H0[u],'February slab area renumbered 36/37 in October'))
DEAD.update(z);p.activities[:]=[a for a in p.activities if a.uid not in set(z)]
A={a.uid:a for a in p.activities}
isj=lambda u:H0.get(u,0)>0
# ---------------- status ----------------
ST={}   # uid -> (state, start, finish, pct, why)
def done(u,s=None,f=None,why='assumed'):
    s=s or T[u][0];f=min(f or T[u][1],D.date(2026,12,4));s=min(s,f);ST[u]=('C',s,f,100,why)
def prog(u,s,pct,why='field'):ST[u]=('I',min(s,D.date(2026,12,4)),None,pct,why)
rx=lambda r,room=None:[u for u,a in A.items() if re.search(r,a.name) and (room is None or ROOM.get(u)==room)]
idx={a.activity_id:u for u,a in A.items()}
export_reset=[]
for u,a in A.items():
    o=O.get(OID.get(u,''));x=XE.get(ORIG.get(u,''));q=' / '.join(P[u])
    if q.startswith('Indirect'):continue
    if o and o['fa'] and not q.startswith('Milestones'):done(u,D_(o['s']),D_(o['f']),'october');continue
    if x is not None and x.status=='Completed' and x.actual_finish:
        room_row=q.startswith('Phase') 
        if room_row and not re.search(r'High Steel|Hangers|Ladder Tray|L1\.R1\.(1000|1020|1130)',a.name+a.activity_id):export_reset.append((a.activity_id,a.name));continue
        done(u,D_(x.actual_start[:10]),D_(x.actual_finish[:10]),'export')
R_=lambda rm,pat,**k:[u for u in A if ROOM.get(u)==rm and re.search(pat,A[u].name)]
E='field'
def fdone(rm,pat,f,n=None,why=E):
    for u in R_(rm,pat):
        ff=D_(f);s=ff
        for _ in range(max(0,int(DUR[u])-1)):
            s-=T1
            while s.weekday()>4:s-=T1
        done(u,s,ff,why)
def fprog(rm,pat,s,pct):
    r=R_(rm,pat);assert r,(rm,pat)
    for u in r:prog(u,D_(s),pct)
for rm,pc,s in(('ERR 202',70,'2026-11-10'),('ER 208',70,'2026-11-10'),('ER 209',70,'2026-11-12'),('ERR 201',45,'2026-11-18'),('ER 207',45,'2026-11-20'),('ER 206',45,'2026-11-24'),('ER 210',10,'2026-12-02'),('ER 211',10,'2026-12-03'),('ER 212',10,'2026-12-04')):fprog(rm,r'^Overhead Rough In Electrical',s,pc)
for rm,f in(('ERR 202','2026-11-20'),('ER 208','2026-11-20'),('ER 207','2026-12-02')):fdone(rm,'^Drywall Framing',f);fprog(rm,'^Wall Rough','2026-11-30',50)
for n in(315,316,317,318,319,320,321,322,323,324,310):
    for pat,f in(('High Steel','2026-11-06'),('Install Hangers','2026-11-20')):
        for u in R_(f'Gen {n}',pat):
            if u not in ST:done(u,D_(f)-3*T1,D_(f),E)
for n in(315,316,317,318):fdone(f'Gen {n}','Ladder Tray','2026-11-24');fprog(f'Gen {n}','OH Branch Raceway','2026-11-16',40);fprog(f'Gen {n}','Equipment Layout','2026-12-03',50)
fdone('Gen 310','Ladder Tray','2026-11-27');fprog('Gen 310','OH Branch Raceway','2026-12-02',15)
for rm in('GL 203 East','GL 204 East'):fdone(rm,'MEP Overhead Hangers','2026-11-20');fdone(rm,'Framing Walls','2026-11-25');fprog(rm,'Install In-Wall MEP','2026-11-30',50)
for k,f in(('1060','2026-11-13'),('1070','2026-11-10'),('1080','2026-11-12')):done(idx['MDC2.ROOF.MEP.'+k],D_(f)-2*T1,D_(f),E)
def slab(l,n):return [u for u in A if ROOM.get(u)==f'L{l} Area {n}' or (P[u][-1]==f'Area {n}' and f'Level {l}' in P[u])]
for l,ns in((2,(1,2,3,4,7,8,13,14,17,18,22,23,25,26)),(3,(11,12,21,22,26,27))):
    for n in ns:
        for u in slab(l,n):
            if u not in ST:done(u,*(T.get(u) or [D_(A[u].actual_start[:10]),D_(A[u].actual_finish[:10])]),why=E)
for n,f in((28,'2026-11-20'),(29,'2026-12-01')):
    for u in slab(2,n):
        nm=A[u].name
        if re.search('Seal|Cure',nm):done(u,D_(f)+T1,D_(f)+3*T1,E) if n==28 else prog(u,D_(f)+T1,60)
        else:done(u,min(T[u][0],D_(f)-3*T1),D_(f),E)
for u in slab(2,32):
    if 'Saw' in A[u].name:done(u,D_('2026-12-01'),D_('2026-12-02'),E)
    elif 'In-slab' in A[u].name:prog(u,D_('2026-12-03'),50)
for u in slab(3,36):
    if 'Saw' in A[u].name:done(u,D_('2026-12-02'),D_('2026-12-03'),E)
    elif 'In-slab' in A[u].name:prog(u,D_('2026-12-03'),40)
LIM=D.date(2026,11,25)
# level 1 underground and site underground: October says finished before the data date, no reports since 10/27
for u,a in A.items():
    q=' / '.join(P[u])
    if u in ST or not re.search(r'Level 1|Site Utilities|Underground',q) or 'Slabs / Level 2' in q or 'Slabs / Level 3' in q or a.activity_id.startswith('MDC2.EXT') :continue
    if q.startswith('Phase') or q.startswith('Fire'):continue
    if u in T:
        if T[u][1]<=LIM:done(u)
    elif a.status=='Completed':
        m=re.search(r'Area (\d+)$',q);
        pr=[v['f'] for k,v in O.items() if m and re.match(rf'MDC2\.ST\.L1\.A{m.group(1)}[.-]',k) and v['name'].startswith('Pour Slab')]
        if not pr or min(pr)<='2026-11-27':done(u,D_(a.actual_start[:10]),min(D_(a.actual_finish[:10]),LIM))
        else:print('old L1 left open',a.activity_id,pr)
prog(idx['MDC2.UTLI.Nrth.1040'],D_('2026-09-08'),82)
for u,a in A.items():
    q=' / '.join(P[u])
    if a.activity_id.startswith('MDC2.EXT') and a.activity_id<'MDC2.EXT.SUT.1730' or a.activity_id in('MDC2.EXT.SUT.1800','MDC2.EXT.SUT.1810','MDC2.EXT.SUT.1820','MDC2.EXT.SUT.1830','MDC2.EXT.SUT.1840','MDC2.EXT.SUT.1850','MDC2.EXT.SUT.1860','MDC2.EXT.SUT.1870','MDC2.EXT.SUT.1880','MDC2.ROOF.1870'):
        if u not in ST:done(u,D_(str(a.actual_start or a.planned_start)[:10]),D_(str(a.actual_finish or a.planned_finish)[:10]))
prog(idx['MDC2.EXT.SUT.1730'],D_('2026-09-08'),48,'assumed');prog(idx['MDC2.EXT.SUT.1750'],D_('2026-10-27'),40,'assumed');prog(idx['MDC2.ROOF.1880'],D_('2026-08-26'),85,'assumed')
# precon, deliveries, milestones, VDC
for u,a in A.items():
    q=P[u][0];qq=' / '.join(P[u])
    if u in ST:continue
    if q.startswith('Precon'):
        s,f=T.get(u) or [D_(str(a.actual_start or a.planned_start)[:10]),D_(str(a.actual_finish or a.planned_finish)[:10])]
        done(u,s if s<DD else D.date(2026,9,1),f if f<DD else D.date(2026,10,30))
    elif 'LLE' in qq and 'Skids' not in qq:
        if T[u][1]<=LIM:done(u)
        else:prog(u,T[u][0],max(5,min(95,round(100*cnt(T[u][0],DD,C5)/max(1,cnt(T[u][0],T[u][1]+T1,C5))))),'assumed')
    elif q=='Milestones' and u in T:
        if T[u][1]<DD:done(u,T[u][1],T[u][1],'october')
for k,pc,s in(('MDC2.PH1.SK.AS.1030',50,'2026-11-09'),('MDC2.PH1.SK.AS.1010',20,'2026-11-23')):prog(idx[k],D_(s),pc)
if 'MDC2.FA.SCAF.1000' in idx:
    u=idx['MDC2.FA.SCAF.1000'];T[u]=[D_('2026-10-19'),D_('2027-01-29')];DUR[u]=85;ROOM[u]='FA scaffold';GRP[u]='fa';A[u].name='Fire Alarm Overhead Conduit and Scaffolding';prog(u,D_('2026-10-19'),45)
u=idx.get('MDC2.PH1.L1.R1.1010');prog(u,D_('2026-08-24'),60,'export')
# other trades inside rooms: assumed complete only where October had them done two weeks ago and our work ahead of them is not still open
byroom=collections.defaultdict(list)
for u in A:
    if u in ROOM and u in T:byroom[ROOM[u]].append(u)
ORDERED=re.compile(r'^(ER|ERR|MV|HV|HVR|Gen|DH|GL|CUP|Lineup)')
for rm,us in byroom.items():
    us.sort(key=lambda u:(T[u][0],T[u][1],A[u].activity_id));blocked=None
    for u in us:
        if ORDERED.match(rm):
            if u in ST and not(ST[u][0]=='I' and isj(u)):continue
            if isj(u):
                blocked=min(blocked or T[u][0],T[u][0]);continue
            if T[u][1]<=LIM and (blocked is None or T[u][0]<=blocked) and not re.search(r'Set|IMP|Louver|Epoxy|Leave',A[u].name):done(u)
        elif rm in('Roof MEP','Roofing','Platform'):
            if u not in ST and not isj(u) and T[u][1]<=LIM:done(u)
print('export room completes not carried',len(export_reset),export_reset[:20])
c=collections.Counter((P[u][0][:22],ST[u][0]+'/'+ST[u][4] if u in ST else 'open') for u in A);print(sorted(c.items()))
if __name__=='__main__':
    pickle.dump((ST,B,LOG),open(S+'work/b3s.pkl','wb'))
    for rm in('ER 208','ERR 201','ER 206','MV 101','HV 104','Gen 315','Gen 312','GL 203 East','DH 202 East','CUP East'):
        print(rm,[(A[u].name[:26],(ST[u][0]+str(ST[u][3])) if u in ST else '-') for u in byroom[rm]][:14])
