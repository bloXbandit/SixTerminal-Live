"""Stage 5: hours, crews, payroll, comments. Writes the model."""
import sys;ARG=['130','30','340','12'];TOPH=float(sys.argv[1]);SHR=float(sys.argv[2]);TAG=sys.argv[3]
import openpyxl,glob,warnings,io,contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from b4 import *
    from b2 import folder as _f
warnings.filterwarnings('ignore')
Q=pickle.load(open(S+'work/b4.pkl','rb'))
p,rel,ST,T,DUR,H0,GRP,ROOM,LANE,P,ORIG,OID,CXP,IND=[Q[k] for k in'p rel ST T DUR H0 GRP ROOM LANE P ORIG OID CXP IND'.split()];LOG=collections.defaultdict(list,Q['LOG'])
A={a.uid:a for a in p.activities};idx={a.activity_id:u for u,a in A.items()}
CAL={c.uid:c for c in p.calendars};hpd=lambda u:CAL[A[u].calendar_uid].hours_per_day
st=lambda u:ST[u][0] if u in ST else 'N'
W={w.uid:w for w in p.wbs_nodes}
nu=max(int(u) for u in A)+1;nw=max(int(u) for u in W)+1
def fold(par,name):
    global nw
    for w in p.wbs_nodes:
        if w.parent_uid==par and w.name==name:return w.uid
    w=copy.deepcopy(p.wbs_nodes[-1]);w.uid=str(nw);nw+=1;w.name=name;w.parent_uid=par;w.code=re.sub(r'[^A-Za-z0-9]+','-',name)[:36].strip('-');w.sequence_num=9000+nw%900;w.id_prefix=None;p.wbs_nodes.append(w);W[w.uid]=w;return w.uid
def mk(id,name,w,cal,days,start,ms=False):
    global nu
    a=copy.deepcopy(A[idx['MDC2.SITE.LTG.1000']]);a.uid=str(nu);nu+=1;a.activity_id=id;a.name=name;a.wbs_uid=w;a.calendar_uid=cal;a.planned_duration=a.remaining_duration=days*CAL[cal].hours_per_day
    a.actual_duration=0;a.status='Not Started';a.percent_complete=0;a.actual_start=a.actual_finish=None;a.constraint_type='Start On or After';a.constraint_date=start.isoformat();a.udfs={};p.activities.append(a);A[a.uid]=a;idx[id]=a.uid;return a
# ---- groups ----
for u in A:
    if u in IND or H0.get(u,0)<=0:continue
    if u not in GRP:GRP[u]='vdc' if '.VDC.' in A[u].activity_id else 'slab'
    if GRP[u]=='grd':H0[u]=H0[u]*21700/36000
FIX={'bus','dc','shore','sec','sltg','grd'}
GC_A=9171.;IN_A=26174.;PF_A=10412.5;DI_A=50418.5;TOT=766598.
weeks=(D.date(2027,11,28)-DD).days/7;GC_F=round(224*weeks);IND_T=196636.;PF_T=45600.
RD=TOT-GC_A-GC_F-IND_T-PF_T-DI_A
GG,HG=68000.,160903.-68000.
rem=lambda u:(A[u].remaining_duration or 0)/hpd(u)
work=[u for u in A if u not in IND and H0.get(u,0)>0 and st(u)!='C' and GRP[u] not in('vdc','prefab')]
frac=lambda u:1-(ST[u][3]/100 if st(u)=='I' else 0)
base=lambda us:sum(H0[u]*frac(u) for u in us)
fx=[u for u in work if GRP[u] in FIX];gn=[u for u in work if GRP[u]=='gen'];hl=[u for u in work if GRP[u]=='hall'];ot=[u for u in work if GRP[u] not in FIX|{'gen','hall'}]
HB=32210.
m=(RD-GG-HG-base(fx))/(base(gn)+HB+base(ot))
print('direct left %.0f | base factor %.3f | base: fixed %.0f gen %.0f hall %.0f other %.0f'%(RD,m,base(fx),base(gn),HB,base(ot)))
CR={}
def fit(us,target,mincrew=1):
    lo,hi=0.05,20
    def tot(k):
        s=0
        for u in us:
            c=max(mincrew,round(H0[u]*frac(u)*k/(rem(u)*hpd(u))));CR[u]=c;s+=c*rem(u)*hpd(u)
        return s
    for _ in range(50):
        k=(lo+hi)/2
        if tot(k)<target:lo=k
        else:hi=k
    t=tot(lo);return t,lo
BUD={'Fire alarm and VESDA':('350.501 / 380.502',26981,2405.5,0),'Security':('380.505',8428,164,0),'Telecom and special systems':('380.504 / 380.506',9893,0,0),'DC power':('380.509',5859,0,0),'Bus duct':('300.114',15429,0,0),'Shore power':('300.112',5900,0,0),
 'Site lighting':('140.204',7000,0,0),'Grounding':('360.306',23000,1303,0),'Lightning protection':('360.307',1189,47,0),'Slab and site conduit':('140.1 / 141',4400,2716,0),
 'Commissioning support':('no budget code',15000,0,0),
 'Lighting and controls':('330.401-403',42333,25606,1),'Medium voltage':('360.301',12738,8516,1),'Low voltage conduit and feeders':('360.302 / 320.1 / 300.3',99600,4940,1),'Mechanical power wiring':('320.305',49000,206,1),'Branch, devices and in-wall':('300.304 / 300.1 / 200.1',36641,4000,1),'Equipment set, test and start up':('300.101-111 / 115 / 308',20500,515,1)}
def bucket(u):
    n=A[u].name;g=GRP[u];S1=lambda r:re.search(r,n,re.I)
    if g in('bus','dc','shore','sltg','grd'):return {'bus':'Bus duct','dc':'DC power','shore':'Shore power','sltg':'Site lighting','grd':'Grounding'}[g]
    if g=='sec':return 'Telecom and special systems' if 'Telecom' in n else 'Security'
    if g=='fa' or S1('vesda'):return 'Fire alarm and VESDA'
    if S1('lightning'):return 'Lightning protection'
    if S1('in-slab|saw cut|core drill|under slab') or (g=='slab' and n=='Electrical'):return 'Slab and site conduit'
    if g=='slab' or S1('fiber'):return 'Low voltage conduit and feeders'
    if S1('MV Ductbank|tie-in MV|MV Distribution|MSG to'):return 'Medium voltage'
    if g=='cx':return 'Commissioning support'
    if S1('OH Branch|Overhead Branch|Rough In Elec|Electrical OH/|OH Electrical/|Rough In/ FA') and not S1('^FA'):return 'Lighting and controls'
    if S1('testing|MEG'):return 'Low voltage conduit and feeders'
    if S1('testing|start.?up|energiz|QA/QC|^set |skids|panel ?board|layout|MEG|install equip|station batt|set equipment'):return 'Equipment set, test and start up'
    if S1('lighting|install lights') or (ROOM.get(u,'').startswith('DH') and S1('hangers|ceiling grid dev')):return 'Lighting and controls'
    if g=='hv' and S1('pull|termination'):return 'Medium voltage'
    if S1('trim|wall|rough-in - DH') or (ROOM.get(u,'').startswith('DH')) or g=='adm' or S1('Overhead Branch'):return 'Branch, devices and in-wall'
    if g in('hall','cup','roof'):return 'Mechanical power wiring'
    return 'Low voltage conduit and feeders'
BK={u:bucket(u) for u in work};LOW=2
def fitcap(us,target,cap):
    lo,hi=0.05,20
    def tot(k):
        z=0
        for u in us:
            c=min(cap,max(1 if H0[u]/(rem(u)*8)<2 else LOW,round(H0[u]*frac(u)*k/(rem(u)*hpd(u)))));CR[u]=c;z+=c*rem(u)*hpd(u)
        return z
    for _ in range(45):
        k=(lo+hi)/2
        if tot(k)<target:lo=k
        else:hi=k
    return tot(lo),lo
fixv=sum(v[1] for v in BUD.values() if not v[3]);gro=sum(v[1] for v in BUD.values() if v[3]);DT=RD+DI_A;K=(DT-fixv)/gro
print('direct total %.0f, budget %.0f, uplift on growing codes %.3f'%(DT,fixv+gro,K));r=[]
CAPN=13
from k1 import known
from known import norm
def pth(u):
    q=[];w=W.get(A[u].wbs_uid)
    while w:q.append(w.name or '');w=W.get(w.parent_uid)
    return ' / '.join(q)
STEP_={1:1,2:3,3:5,4:6,5:7,6:8,7:9,8:10,9:11,10:12}
KC,SRC,SCO={},{},{}
def units(n):
    t=0
    for x,y in re.findall(r'(\d+) (?:thru|to) (\d+)',n):t+=int(y)-int(x)+1
    if not t:
        m=re.search(r'\(([^)]*,[^)]*)\)',n);t=len(m.group(1).split(',')) if m else 0
    return t
for u in work:
    a=A[u];d=rem(u);k,w_=known(u,a,pth(u),0,d)
    if k is None:
        k=int(max(1,min(8,round(H0[u]*frac(u)/(d*hpd(u))))));w_='crew standard for the work type'
        if GRP[u] in('sec','grd','dc','shore','sltg'):k=int(max(3,min(9,round(H0[u]*frac(u)/(d*hpd(u))/1.12))))
    KC[u],SRC[u]=k,w_
    es=D_(A[u].early_start[:10]);late=max(0,cnt(T[u][0],es,C5)) if es>T[u][0] else 0;n=a.name;rm_=ROOM.get(u,'')
    sc=min(late,45)/45*.55                                   # room behind the October date
    sc+=min(d,12)/12*.20                                      # long tasks can use another person, one day tasks cannot
    if re.search(r'ERR|HVR',rm_):sc-=.20                      # single lineup rooms
    elif re.match(r'ER ',rm_):sc+=.08                         # two skid lineups
    if re.search(r'(?i)pull|feeder|raceway|overhead|OH ',n):sc+=.15
    if re.search(r'(?i)MSB|primary|backup|MSG',n):sc+=.08
    x_=units(n);sc+=min(x_,30)/30*.12
    g_=re.match(r'Gen (\d+)',rm_)
    if g_ and int(g_.group(1)) in(301,302,315,316,327,328):sc+=.07   # end rooms, longest runs from the MSBs
    if 'West' in n:sc+=.03
    if re.search(r'(?i)test|inspect|trim|layout|start',n):sc-=.12
    SCO[u]=sc
cap_=lambda u:min(CAPN,STEP_.get(KC[u],KC[u]))
B0,B1={},{}
for b in BUD:
    us=[u for u in work if BK[u]==b];B0[b]=sum(KC[u]*rem(u)*hpd(u) for u in us);B1[b]=sum(cap_(u)*rem(u)*hpd(u) for u in us)
TG={}
for b,(c,bd,us_,gr) in BUD.items():
    if not gr:TG[b]=max(B0[b],min(B1[b],bd-us_))
for b in('Low voltage conduit and feeders','Mechanical power wiring'):TG[b]=min(B0[b]+.66*(B1[b]-B0[b]),BUD[b][1]*K-BUD[b][2])
rest=[b for b in BUD if b not in TG];th=(RD-sum(TG.values())-sum(B0[b] for b in rest))/sum(B1[b]-B0[b] for b in rest);print('share of the bump used on the other codes %.2f'%th)
for b in rest:TG[b]=B0[b]+max(0,min(1,th))*(B1[b]-B0[b])
for b,(c,bd,us_,gr) in BUD.items():
    us=[u for u in work if BK[u]==b];h=B0[b]
    for u in us:CR[u]=KC[u]
    steps=sorted([(SCO[u]-(.10+.30*q)*(1.0 if KC[u]<8 else .9),str(T[u][0]),u) for u in us for q in range(int(cap_(u)-KC[u]))],key=lambda x:(-x[0],x[1]))
    for sc,_,u in steps:
        d=rem(u)*hpd(u)
        if h+d<=TG[b]+d/2:CR[u]+=1;h+=d
    r.append(h);up_=collections.Counter(f'{KC[u]}>{CR[u]}' for u in us)
    print(f'{b:34s} n{len(us):4d} budget {bd:7,.0f} used {us_:7,.0f} your counts {B0[b]:8,.0f} loaded {h:8,.0f} max {B1[b]:8,.0f} {up_.most_common(9)}')
resid=RD-sum(r)
# nudge whole crews on the largest rows until the residual is small
for u in sorted([u for u in work if BUD[BK[u]][3] and KC[u]<CR[u]<cap_(u)],key=lambda u:-rem(u)*hpd(u)) if abs(resid)<8000 else []:
    d=rem(u)*hpd(u)
    if abs(resid)>=d and (resid>0 or CR[u]>3):CR[u]+=1 if resid>0 else -1;resid-=d if resid>0 else -d
print('left over after whole crews %.0f h (goes to forward supervision)'%resid)
HRS={}  # uid -> (planned, actual, remaining, crew)
for u in work:
    rm_=CR[u]*rem(u)*hpd(u);f=frac(u);ac=round(rm_*(1-f)/f) if f<1 else 0.
    HRS[u]=[rm_+ac,ac,rm_,CR[u]]

if len(ARG)>4:sys.exit()
# ---- crew limit: ramp from today's payroll head count, crews released room to room ----
START,STEP,TOPN=[float(x) for x in ARG[:3]] if ARG else (130.,45.,460.)
def level():
    p.relations=[Relation(uid=str(500000+i),predecessor_uid=a,successor_uid=b,type=t,lag=l) for i,((a,b),(t,l)) in enumerate(rel.items()) if a in A and b in A]
    compute_dates(p,hold_unlinked_dates=False,apply_dates=True)
    pr=collections.defaultdict(list)
    for (a,b),v in rel.items():pr[b].append((a,v))
    S_,F_={},{};off={ph:(D_(A[CXP[ph]['msc']].late_finish[:10])-D_(A[CXP[ph]['msc']].early_finish[:10])).days for ph in'123'}
    def ph_(u):
        m=re.match(r'Phase (\d)',(P.get(u) or [''])[0]) or re.search(r'PH(\d)',A[u].activity_id);return m.group(1) if m else ('3' if T.get(u) and T[u][1]>D.date(2027,5,1) else '1')
    ls={u:(str(D_(A[u].late_start[:10])-off[ph_(u)]*T1) if A[u].late_start else '9999') for u in A};print('phase slack',off)
    left={};run_={};elig={}
    todo=[]
    for u in A:
        if u in IND:continue
        if st(u)=='C':S_[u]=ST[u][1];F_[u]=ST[u][2]
        elif st(u)=='I':S_[u]=ST[u][1];run_[u]=rem(u)
        else:todo.append(u)
    crew=lambda u:HRS[u][3] if u in HRS and GRP.get(u) not in('vdc','prefab') else 0
    d=DD;add=0;byf=collections.defaultdict(list)
    todo.sort(key=lambda u:ls[u])
    lagd={}
    while todo or run_:
        wk_=(d-DD).days/7
        X_=[0,4,7,14,21,24,28];Y_=[8531,12000,15400,17350,18700,20841,TOPH];q_=next((i for i in range(1,7) if wk_<X_[i]),None)
        toth=min(TOPH,Y_[q_-1]+(Y_[q_]-Y_[q_-1])*(wk_-X_[q_-1])/(X_[q_]-X_[q_-1])) if q_ else TOPH
        cap=toth*SHR/60;use=sum(crew(u) for u in run_ if wk(d,CAL[A[u].calendar_uid]))
        again=True
        while again:
            again=False;nt=[]
            for u in todo:
                c=CAL[A[u].calendar_uid];ok=wk(d,c) or not DUR.get(u,1)
                if ok and A[u].constraint_date and D_(A[u].constraint_date[:10])>d:ok=False
                if ok:
                    for a,(t,l) in pr[u]:
                        if a in IND:continue
                        if t=='Finish to Start':
                            if a not in F_ or F_[a]>=d and not(F_[a]==d and rem(a)==0):ok=False;break
                        elif t=='Start to Start':
                            if a not in S_ or S_[a]>d or (l and cnt(S_[a],d,C6)<l/10):ok=False;break
                        elif a not in F_:ok=False;break
                if not ok:nt.append(u);continue
                elig.setdefault(u,d);k=crew(u)
                if k>2 and use+k>cap and use>0:nt.append(u);continue
                if k and elig[u]<d:
                    c_=[a for q in range(1,12) for a in byf[d-q*T1] if d-q*T1>=elig[u]-T1*3]
                    if c_:
                        fam=lambda a:(GRP.get(a)==GRP.get(u),str(LANE.get(a,('',))[0])==str(LANE.get(u,('',))[0]),F_[a])
                        b_=max(c_,key=fam)
                        if (b_,u) not in rel:rel[(b_,u)]=('Finish to Start',0.);CREWT.append((A[b_].activity_id,A[u].activity_id));add+=1
                    else:A[u].constraint_type='Start On or After';A[u].constraint_date=d.isoformat();HOLD.append(u)
                S_[u]=d;use+=k;again=True
                if rem(u)<=0:F_[u]=d
                else:run_[u]=rem(u)
            todo=nt
        for u in list(run_):
            if wk(d,CAL[A[u].calendar_uid]):
                run_[u]-=1
                if run_[u]<=0:
                    F_[u]=d;run_.pop(u)
                    if crew(u):byf[d].append(u)
        d+=T1
        if d>D.date(2029,6,30):print('ran out',len(todo));break
    print('crew limit ties',add,'held by date',len(HOLD));return S_,F_
CREWT=[];HOLD=[]
if TOPN<9000:S_,F_=level()
run2_=[Relation(uid=str(500000+i),predecessor_uid=a,successor_uid=b,type=t,lag=l) for i,((a,b),(t,l)) in enumerate(rel.items()) if a in A and b in A]
p.relations=run2_;compute_dates(p,hold_unlinked_dates=False,apply_dates=True)
print({ph:(A[CXP[ph]['m3s']].early_start[:10],A[CXP[ph]['msc']].early_finish[:10],'sim',str(S_[CXP[ph]['m3s']]),str(F_.get(CXP[ph]['msc']))) for ph in'123'})
# ---- completed direct rows, held inside what payroll coded ----
ug=[u for u in A if u not in IND and H0.get(u,0)>0 and st(u)=='C' and GRP[u] in('ug','slab')];oc=[u for u in A if u not in IND and H0.get(u,0)>0 and st(u)=='C' and GRP[u] not in('ug','slab','vdc','prefab')]
prug=sum(HRS[u][1] for u in work if GRP[u] in('ug','slab'));cap=(780+7736+4940+1303+2676+40)*.95
k=min(1,(cap-prug)/sum(H0[u] for u in ug));print('underground/slab done rows',len(ug),round(sum(H0[u] for u in ug)),'scaled',round(k,2),'| other done',len(oc),round(sum(H0[u] for u in oc)))
for us,kk in((ug,k),(oc,m)):
    for u in us:
        h=max(5,round(H0[u]*kk/5)*5);HRS[u]=[h,h,0.,max(1,round(h/(DUR.get(u,(A[u].planned_duration or 10)/hpd(u)) or 1)/10))]
tied=sum(v[1] for v in HRS.values());print('tied direct actual %.0f of %.0f payroll'%(tied,DI_A))
# ---- payroll by month ----
M={x:i for i,x in enumerate('January February March April May June July August September October November December'.split(),1)}
fl=lambda x:float(x) if x not in(None,'') else 0
dw={}
for r_ in openpyxl.load_workbook(glob.glob(S+'mdc2_pbi/*Actual_Hours_MDC2*')[0]).active.iter_rows(values_only=True):
    if str(r_[0]).isdigit():
        d=D.date(int(r_[0]),M[r_[2]],int(r_[3]))
        if d<DD:dw[d]=fl(r_[5])
tw={r_[0].date():fl(r_[2]) for r_ in openpyxl.load_workbook(glob.glob(S+'mdc2_pbi/*workers_hours*')[0]).active.iter_rows(values_only=True) if isinstance(r_[0],D.datetime)}
mon=lambda d:d.strftime('%Y-%m');DM=collections.Counter();OM=collections.Counter()
for d in tw:DM[mon(d)]+=dw.get(d,0);OM[mon(d)]+=tw[d]-dw.get(d,0)
print('payroll total',sum(tw.values()),'direct by week',sum(DM.values()),dict(DM))
sc=DI_A/sum(DM.values())
TM=collections.Counter()
for u,v in HRS.items():
    if v[1]>0:
        a=D_(A[u].actual_start[:10]);b=D_(A[u].actual_finish[:10]) if A[u].actual_finish else DD-3*T1;ds=[a+i*T1 for i in range((b-a).days+1) if (a+i*T1).weekday()<6] or [a]
        for x in ds:TM[mon(x)]+=v[1]/len(ds)
print('tied by month',{k:round(v) for k,v in sorted(TM.items())})
unt={k:max(0,DM[k]*sc-TM[k]) for k in DM};U=DI_A-tied;s_=sum(unt.values());unt={k:v*U/s_ for k,v in unt.items()}
root=[w.uid for w in p.wbs_nodes if w.name.startswith('Indirect')][0]
rec=fold(root,'Recorded Labour (payroll thru 12-6-26)');last={}
def recbar(id,name,h,k):
    y,mo=map(int,k.split('-'));s=D.date(y,mo,1);e=(D.date(y+(mo==12),mo%12+1,1)-T1);e=min(e,D.date(2026,12,5));s=nxt(s,C6)
    while not wk(e,C6):e-=T1
    a=mk(id,name,rec,'649',cnt(s,e+T1,C6),s);a.constraint_type=a.constraint_date=None;a.status='Completed';a.percent_complete=100.;a.actual_start=s.isoformat();a.actual_finish=e.isoformat();a.actual_duration=a.planned_duration;a.remaining_duration=0
    HRS[a.uid]=[h,h,0.,max(1,round(h/(a.planned_duration or 10)))];rel[(idx['MDC2.MIL.1000'],a.uid)]=('Finish to Start',0.);T[a.uid]=[s,e];ST[a.uid]=('C',s,e,100,'payroll');return a
ks=sorted(DM);pfa=None
SK=[u for u in A if GRP.get(u)=='prefab']
# prefab
pf_open=PF_T-PF_A;skr=[u for u in SK]
for u in skr:
    r0=rem(u)*hpd(u);A[u].calendar_uid='649'
sk_t=sum(H0[u]*frac(u) for u in skr)*.95;fit(skr,sk_t)
for u in skr:
    rm_=CR[u]*rem(u)*10;f=frac(u);ac=round(rm_*(1-f)/f) if f<1 else 0;HRS[u]=[rm_+ac,ac,rm_,CR[u]]
left=pf_open-sum(HRS[u][2] for u in skr);pw={'1':(D.date(2026,12,7),50),'2':(D.date(2027,1,11),50),'3':(D.date(2027,2,8),50)};nn=0
for ph,(s,d) in pw.items():
    w=W[A[[u for u in skr if f'.PH{ph}.' in A[u].activity_id][0]].wbs_uid].uid
    for q,(nm,sh) in enumerate((('Prefab - Lighting, Branch and Device Assemblies',.55),('Prefab - Ladder Tray, Hangers and Feeder Racks',.45))):
        nn+=1;a=mk(f'MDC2.PH{ph}.PREFAB.{1000+10*q}',f'{nm} (PH{ph})',w,'649',d,s);c=max(1,round(left*sh/3/(d*10)));h=c*d*10
        HRS[a.uid]=[h,0.,h,c];T[a.uid]=[s,s+D.timedelta(65)];GRP[a.uid]='prefab';LOG['added'].append((a.activity_id,a.name,c));rel[(idx['MDC2.MIL.1000'],a.uid)]=('Finish to Start',0.)
        tgt=[u for u in A if LANE.get(u,('',))[0]==('ER-trim' if q==0 else 'ER-pull') and f'.PH{ph}.' in A[u].activity_id and st(u)=='N'];tg=max(tgt,key=lambda u:T[u][0]);rel[(a.uid,tg)]=('Start to Start',200.)
pfres=pf_open-sum(v[2] for u,v in HRS.items() if GRP.get(u)=='prefab');PF_REC=PF_A-sum(HRS[u][1] for u in skr)
OS=sum(OM.values());q_=lambda tot:{k:tot*OM[k]/OS for k in ks}
for i,(nm,d) in enumerate((('Recorded Direct Labour not tied to an activity',unt),('Recorded Indirect Labour',q_(IN_A)),('Recorded Prefab Labour',q_(PF_REC)),('Recorded General Conditions',q_(GC_A)))):
    vals={k:round(v) for k,v in d.items() if round(v)>0};tot=round(sum(d.values()),1);lk=max(vals,key=vals.get);vals[lk]=round(vals[lk]+tot-sum(vals.values()),1)
    for k,h in sorted(vals.items()):recbar(f'MDC2.REC.{i+1}{k[2:4]}{k[5:]}',f'{nm} - {k}',h,k)
# ---- forward indirect, shaped by the direct work ----
SH=collections.Counter()
def spread(u,h,cc):
    a=max(D_(A[u].early_start[:10]),DD);b=D_(A[u].early_finish[:10]);ds=[a+i*T1 for i in range((b-a).days+1) if wk(a+i*T1,cc)] or [a];return ds,h/len(ds)
for u in work:
    ds,x=spread(u,HRS[u][2],CAL[A[u].calendar_uid])
    for d in ds:SH[mon(d)]+=x
if SHR>.7:pass
print('direct left by month',{k:round(v) for k,v in sorted(SH.items())})
_e=A[CXP['3']['msc']].early_finish[:7];months=[];_y,_m=2026,12
while f'{_y}-{_m:02d}'<=_e:
    months.append(f'{_y}-{_m:02d}');_m+=1
    if _m>12:_y+=1;_m=1

tt=sum(SH[k] for k in months);wt={k:.75*SH[k]/tt+.25/len(months) for k in months};wt['2026-12']=max(wt['2026-12'],.04);z_=sum(wt.values());wt={k:v/z_ for k,v in wt.items()}
CATS=[('1','Field Supervision (Foreman, General Foreman, PM)',35000+4936+3500+3291-10310-1836),('2','Material Handling and Safety',3960+2730+4878+4936+4936+12480+8205+4936+20510+12480+6973+6582-281-2472.5-597-111-4-139-48-1220),('3','QA / QC',15291-2669.5),('4','New Hire Training and Onboarding',1555+1576+10260+11800-50),('5','BIM / VDC Support',9821)]
IF=IND_T-IN_A+resid+pfres;zs=sum(c[2] for c in CATS)
for u in list(IND):
    if A[u].activity_id!='MDC2.IND.9999':p.activities.remove(A[u]);A.pop(u)
def mspan(k):
    y,mo=map(int,k.split('-'));s=max(D.date(y,mo,1),DD);e=D.date(y+(mo==12),mo%12+1,1)-T1;s=nxt(s,C6)
    while not wk(e,C6):e-=T1
    return s,cnt(s,e+T1,C6)
z9=[u for u in A if A[u].activity_id=='MDC2.IND.9999'][0];A[z9].calendar_uid='638';A[z9].name='Indirect Labour Complete';acc=0;allr=[]
for c,nm,b in CATS+[('6','General Conditions',None)]:
    w=fold(root,nm)
    for k in months:
        s,d=mspan(k);h=round((IF*b/zs*wt[k]) if b else GC_F/len(months));a=mk(f'MDC2.IND.{c}{k[3:4]}{k[5:]}' if False else f'MDC2.IND.{c}{k[2:4]}{k[5:]}',f'{nm} - {k}',w,'649',d,s)
        HRS[a.uid]=[h,0.,h,max(1,round(h/(d*10)))];T[a.uid]=[s,s];allr.append(a.uid)
        rel[(idx['MDC2.MIL.1000'],a.uid)]=('Finish to Start',0.);rel[(a.uid,z9)]=('Finish to Start',0.)
rel[(z9,idx['MDC2.MIL.1150'])]=('Finish to Start',0.)
fix=TOT-sum(v[0] for v in HRS.values());HRS[allr[0]][0]+=fix;HRS[allr[0]][2]+=fix;print('rounding put on supervision',round(fix,1))
# recorded bars need a successor: they sit behind the indirect complete milestone
for u in A:
    if A[u].activity_id.startswith('MDC2.REC.'):rel[(u,z9)]=('Finish to Start',0.)
# ---- write onto the activities ----
bg=base(gn)*m/(base(gn)*m+GG);bh=HB*m/(HB*m+HG);grow=0
WHY={'assumed':'Assumed done from the October schedule. Confirm in field.','field':'Per field reports.','export':'','october':'','payroll':'Payroll thru 12/6/26.'}
for u,a in A.items():
    v=HRS.get(u);a.planned_labor_units=a.actual_labor_units=a.remaining_labor_units=0.;c=[]
    if v:
        a.planned_labor_units,a.actual_labor_units,a.remaining_labor_units=v[0],v[1],v[2];a.udfs['Number of Electricians']=str(int(v[3]))
        g=GRP.get(u)
        if g in('gen','hall') and v[2]>0:x=round(v[2]*(1-(bg if g=='gen' else bh)));grow+=x;c.append('Includes October growth.')
    if u in ST and a.activity_id[:8]!='MDC2.REC':
        w=WHY[ST[u][4]]
        if ST[u][4]=='assumed' and ST[u][0]=='I':w='Progress assumed from the October schedule. Confirm in field.'
        if w and not P.get(u,[''])[0].startswith('Precon'):c.insert(0,w)
    if u in BK:c.append(f'Cost code {BUD[BK[u]][0]}.')
    if ORIG.get(u) and ORIG[u]!=a.activity_id:c.append(f'Was {ORIG[u]}.')
    if c:a.udfs['COMMENTS']=' '.join(c)
print('growth tagged',grow)
p.udf_types=[t for t in p.udf_types if t.title in('COMMENTS','Number of Electricians')]
# empty folders out, one unused id check
while True:
    par={w.parent_uid for w in p.wbs_nodes}|{a.wbs_uid for a in p.activities};d=[w for w in p.wbs_nodes if w.uid not in par]
    if not d:break
    p.wbs_nodes[:]=[w for w in p.wbs_nodes if w not in d]
p.resource_assignments=[];p.resources=[]
def run2():
    p.relations=[Relation(uid=str(500000+i),predecessor_uid=a,successor_uid=b,type=t,lag=l) for i,((a,b),(t,l)) in enumerate(rel.items()) if a in A and b in A]
    compute_dates(p,hold_unlinked_dates=False,apply_dates=True)
run2()
print('total',sum(a.planned_labor_units for a in p.activities),'actual',sum(a.actual_labor_units for a in p.activities),'left',sum(a.remaining_labor_units for a in p.activities),'acts',len(p.activities),'ties',len(p.relations),'folders',len(p.wbs_nodes))
wkh=collections.Counter();dirw=collections.Counter()
for u,v in HRS.items():
    if v[2]>0:
        ds,x=spread(u,v[2],CAL[A[u].calendar_uid])
        for d in ds:
            e=d+D.timedelta(6-d.weekday());wkh[e]+=x
            if u in set() or GRP.get(u) not in(None,'prefab'):dirw[e]+=x
pj={}
for r_ in openpyxl.load_workbook(glob.glob(S+'mdc2_pbi/*Actual_Hours_MDC2*')[0]).active.iter_rows(values_only=True):
    if str(r_[0]).isdigit():
        d=D.date(int(r_[0]),M[r_[2]],int(r_[3]));pj[d]=fl(r_[6]) if d<DD or fl(r_[6]) else fl(r_[5])
print('week: ours all / direct / workers at 50h / Power BI projection')
for e in sorted(wkh):print(e,round(wkh[e]),round(dirw[e]),round(wkh[e]/50),round(pj.get(e,0)))
print({ph:(A[CXP[ph]['m3s']].early_start[:10],A[CXP[ph]['msc']].early_finish[:10]) for ph in'123'})
pickle.dump(dict(p=p,HRS=HRS,LOG=dict(LOG),ST=ST,T=T,GRP=GRP,ROOM=ROOM,ORIG=ORIG,CXP=CXP,P=P,LANE=LANE,H0=H0,CREWT=CREWT,BK=BK,BUD=BUD,K=K,KC=KC,SRC=SRC),open(S+'work/b5_'+TAG+'.pkl','wb'))
