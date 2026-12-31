"""Stage 4: calendars, logic, gates, CPM."""
import sys
sys.argv=[sys.argv[0]]
from b3 import *
import itertools
for a in p.activities:
    u=a.uid;j=isj(u)
    six=j and GRP.get(u)!='cx';a.calendar_uid='649' if six else '638';h=10. if six else 8.
    if u in DUR:a.planned_duration=DUR[u]*h
    a.udfs={};a.constraint_type=a.constraint_date=None
    if P[u][0].startswith('Indirect'):continue
    st=ST.get(u)
    if st and st[0]=='C':
        a.status='Completed';a.percent_complete=100.;a.actual_start=st[1].isoformat();a.actual_finish=st[2].isoformat();a.actual_duration=a.planned_duration;a.remaining_duration=0.
        if a.activity_type.endswith('Milestone'):a.actual_start=a.actual_finish
    elif st:
        c=C6 if j else C5;a.status='In Progress';a.percent_complete=float(st[3]);a.actual_start=st[1].isoformat();a.actual_finish=None
        rem=max(1,round(DUR[u]*(1-st[3]/100)))
        if 'LLE' in ' / '.join(P[u]) and 'Skids' not in ' / '.join(P[u]):rem=max(1,cnt(DD,T[u][1]+T1,C5))
        a.remaining_duration=rem*h;el=cnt(st[1],DD,c);a.actual_duration=el*h;a.planned_duration=(el+rem)*h if el+rem>DUR[u] else DUR[u]*h
        if a.planned_duration<a.remaining_duration:a.planned_duration=a.remaining_duration
    else:
        a.status='Not Started';a.percent_complete=0.;a.actual_start=a.actual_finish=None;a.actual_duration=0.;a.remaining_duration=a.planned_duration
    a.planned_start=a.planned_finish=None
    for f in('early_start','early_finish','late_start','late_finish','total_float','free_float'):setattr(a,f,None)
p.calendars=[C6,C5];p.data_date=DD.isoformat()
state=lambda u:ST[u][0] if u in ST else 'N'
IND={u for u in A if P[u][0].startswith('Indirect')}
# ---------- existing ties through the window rule ----------
rel={};kept=conv=0
def put(a,b,t='Finish to Start',lag=0.):
    if a==b or (a,b) in rel or a not in A or b not in A:return False
    if reach(b,a):SKIP.append((A[a].activity_id,A[b].activity_id));return False
    rel[(a,b)]=(t,float(lag));ADJ[a].append(b)
    if t=='Finish to Start' and not lag:FSA[a].append(b)
    return True
ADJ=collections.defaultdict(list);FSA=collections.defaultdict(list);SKIP=[]
def reach(a,b,g=None,cap=10**9):
    g=ADJ if g is None else g;seen={a};q=[a]
    while q:
        x=q.pop()
        if x==b:return True
        for y in g[x]:
            if y not in seen:seen.add(y);q.append(y)
        if len(seen)>cap:return False
    return False
def ssl(a,b):return cnt(T[a][0],T[b][0],C6)*10. if isj(a) and GRP.get(a)!='cx' else 0.
for r in p.relations:
    a,b=r.predecessor_uid,r.successor_uid
    if a in DEAD or b in DEAD:continue
    if a in IND or b in IND:continue
    na,nb=ORIG.get(a),ORIG.get(b)
    if a not in T or b not in T:
        if state(b)=='C' and state(a)!='C':LOG['tie_dropped'].append((A[a].activity_id,A[b].activity_id,'Successor already done'));continue
        put(a,b,r.type,r.lag);kept+=1;continue
    if state(a)=='C':put(a,b,r.type,r.lag);kept+=1;continue
    if state(b)!='N':LOG['tie_dropped'].append((A[a].activity_id,A[b].activity_id,'Successor already started or done, predecessor still open'));continue
    if r.type=='Finish to Start':
        if T[a][1]<=T[b][0]+T1:put(a,b,r.type,0);kept+=1
        elif T[a][0]<=T[b][0]:put(a,b,'Start to Start',ssl(a,b));conv+=1;LOG['tie_changed'].append((A[a].activity_id,A[b].activity_id,f'Finish to Start changed to Start to Start, {ssl(a,b)/10:.0f} days, October overlaps them'))
        else:LOG['tie_dropped'].append((A[a].activity_id,A[b].activity_id,'October runs these the other way round'))
    else:
        if T[a][0]<=T[b][0]:put(a,b,r.type,r.lag);kept+=1
        else:LOG['tie_dropped'].append((A[a].activity_id,A[b].activity_id,'October runs these the other way round'))
print('existing ties kept',kept,'overlapped',conv,'dropped',len(LOG['tie_dropped']))
def preds():
    q=collections.defaultdict(list)
    for (a,b),v in rel.items():q[b].append((a,v))
    return q
def succs():
    q=collections.defaultdict(list)
    for (a,b),v in rel.items():q[a].append((b,v))
    return q
phase=lambda u:(re.search(r'Phase (\d)',P[u][0]) or [None,None])[1]
# ---------- in-room drivers ----------
n0=len(rel);pr=preds()
for rm,us in byroom.items():
    if len(us)<2 or rm.startswith('CX') or re.match(r'UTLI|MDC2',rm):continue
    for s in us:
        if state(s)!='N':continue
        cand=[q for q in us if q!=s and T[q][1]<=T[s][0] and (T[q][0],T[q][1],A[q].activity_id)<(T[s][0],T[s][1],A[s].activity_id)]
        if isj(s):cand=[q for q in cand if not re.search(r'Final (Paint|Clean)|Floor Fin|Final Coat|Louver|Sound|Glazing|Millwork|Furniture',A[q].name) or re.search('Device|Set',A[s].name) and 'Floor' in A[q].name]
        got=[q for q,_ in pr[s] if ROOM.get(q)==rm]
        for grp in(True,False):
            c=[q for q in cand if isj(q)==grp and state(q)!='C'] or ([] if any(state(q)!='C' for q in cand) else [q for q in cand if isj(q)==grp])
            if not c:continue
            m=max(T[q][1] for q in c)
            if any(isj(q)==grp and T[q][1]>=m for q in got):continue
            for q in [q for q in c if T[q][1]==m][:2]:
                if not reach(q,s,FSA):put(q,s)
        if not cand and not got:
            c=[q for q in us if q!=s and T[q][0]<=T[s][0] and (T[q][0],T[q][1],A[q].activity_id)<(T[s][0],T[s][1],A[s].activity_id) and state(q)!='C']
            if c:q=max(c,key=lambda q:T[q][0]);put(q,s,'Start to Start',ssl(q,s))
print('in-room ties added',len(rel)-n0);n1=len(rel)
# ---------- crew flow ----------
LA=collections.defaultdict(list)
for u,k in LANE.items():
    if u in A and u in T:LA[k].append(u)
nl={}
for k,us in LA.items():
    lanes=[]
    for u in sorted(us,key=lambda u:(state(u)!='C',state(u)!='I',T[u][0],T[u][1],ROOM[u])):
        if state(u)=='C':continue
        fit=[l for l in lanes if T[l[-1]][1]<=T[u][0] ]
        if state(u)=='I':lanes.append([u]);continue
        if fit:l=max(fit,key=lambda l:T[l[-1]][1]);put(l[-1],u);l.append(u)
        else:lanes.append([u])
    nl[k]=len(lanes)
print('crew flow ties added',len(rel)-n1,'| crews running at once (largest)',sorted(((v,k) for k,v in nl.items()),reverse=True)[:12])
# ---------- commissioning, milestones, site ----------
def I(x):return idx[x]
bx=lambda ph,pat:[u for u in A if ROOM.get(u)==f'CX{ph}' and re.search(pat,A[u].name)][0]
mil=lambda ph,pat:[u for u in A if re.match(rf'MDC2\.MIL\.PH{ph}',A[u].activity_id) and re.search(pat,A[u].name)][0]
def rm_between(us):
    for k in [k for k in rel if k[0] in us and k[1] in us]:
        LOG['tie_dropped'].append((A[k[0]].activity_id,A[k[1]].activity_id,'Commissioning chain retied to the October order'));del rel[k];ADJ[k[0]].remove(k[1]);FSA[k[0]]=[z for z in FSA[k[0]] if z!=k[1]]
cxall={u for u in A if str(ROOM.get(u,'')).startswith('CX') or re.match(r'MDC2\.MIL\.PH',A[u].activity_id)}
rm_between(cxall)
CXP={}
for ph in '123':
    g=dict(pp=bx(ph,'Permanent Power'),ex=bx(ph,'Exhaust'),en=bx(ph,'Energize'),pt=bx(ph,'Piping Testing'),fl=bx(ph,'Flush'),l3=bx(ph,'Level 3'),l4=bx(ph,'Level 4'),l5=bx(ph,'Level 5'),tab=bx(ph,'TAB'),fin=bx(ph,'Finals'),sc=bx(ph,'Substantial'),pu=bx(ph,'Punchlist'),
      m3s=mil(ph,'Level 3 .*Start'),m3f=mil(ph,'Level 3 .*Finish'),m4s=mil(ph,'Level 4 .*Start'),m4f=mil(ph,'Level 4 .*Finish'),m5=mil(ph,'Level 5 .*Finish'),tco=mil(ph,'Temporary'),msc=mil(ph,'Substantial'));CXP[ph]=g
    for a,b in(('pp','en'),('en','m3s'),('m3s','l3'),('l3','m3f'),('l3','l4'),('l3','m4s'),('tab','l4'),('tab','m4s'),('l4','m4f'),('l4','l5'),('l5','m5'),('l5','fin'),('fin','tco'),('fin','sc'),('fin','msc'),('pt','fl'),('fl','m3s'),('ex','m3s'),('pu','fin')):put(g[a],g[b])
    put(g['l3'],g['tab'],'Start to Start',0);put(g['l4'],g['pu'],'Start to Start',0)
    for u in [u for u in A if LANE.get(u)==('GEN-1230',ph) and T[u][1]<=T[g['ex']][0]]:put(u,g['ex'])
for a,b in('12','23'):
    put(CXP[a]['l3'],CXP[b]['m3s']);put(CXP[a]['l4'],CXP[b]['l4']);put(CXP[a]['l4'],CXP[b]['m4s'])
put(I('MDC2.EXT.SUT.1750'),bx('1','Fuel Cx'));put(bx('1','Fuel Cx'),CXP['1']['m3s'])
for x in('1250','1260','1400'):
    if f'MDC2.MIL.{x}' in idx:put(I(f'MDC2.MIL.{x}'),CXP['1']['pp'])
for a,b in(('MDC2.EXT.SUT.1730','MDC2.EXT.SUT.1760'),('MDC2.EXT.SUT.1760','MDC2.EXT.SUT.1780'),('MDC2.EXT.SUT.1770','MDC2.EXT.SUT.1780'),('MDC2.EXT.SUT.1780','MDC2.EXT.SUT.1790'),('MDC2.EXT.SUT.1780','MDC2.SITE.LTG.1010'),('MDC2.EXT.SUT.1770','MDC2.SITE.LTG.1000'),('MDC2.SITE.LTG.1000','MDC2.SITE.LTG.1010')):
    b_=idx.get(b);
    if b_ and T[idx[a]][1]<=T[b_][0]+T1*2:put(idx[a],b_)
for x in('1070','1140','1150','1320'):put(CXP['3']['msc'],I(f'MDC2.MIL.{x}'))
put(CXP['1']['pp'],I('MDC2.MIL.1270'));put(I('MDC2.MIL.1270'),I('MDC2.MIL.1410'));put(I('MDC2.MIL.1410'),CXP['1']['en']);put(CXP['1']['tab'],I('MDC2.MIL.1280'),'Start to Start')
# roof: segment order then ADC feeders; room dry in
seg=lambda n:re.findall(r'Seg(?:ment)?s?\.?\s*([A-H](?:\s*(?:&|and)\s*[A-H])?)',n)
ro=sorted([u for u in A if ROOM.get(u) in('Roof MEP','Roofing','Platform')],key=lambda u:(T[u][0],T[u][1]))
def segs(u):return set(re.findall(r'\b[C-H]\b',' '.join(seg(A[u].name)))) 
pr=preds()
for s in ro:
    if state(s)!='N':continue
    c=[q for q in ro if q!=s and T[q][1]<T[s][0] and (segs(q)&segs(s) or not segs(s))]
    if c:
        m=max(T[q][1] for q in c)
        for q in [q for q in c if T[q][1]==m][:2]:put(q,s)
# ---------- close open ends ----------
def cyc():
    g=collections.defaultdict(list);ind=collections.Counter()
    for a,b in rel:g[a].append(b);ind[b]+=1
    q=[u for u in A if not ind[u]];n=0
    while q:
        x=q.pop();n+=1
        for y in g[x]:
            ind[y]-=1
            if not ind[y]:q.append(y)
    return [u for u in A if ind[u]>0]
print('cycles',[(A[u].activity_id) for u in cyc()][:20])
sc=succs()
for u in A:
    if sc[u] or u in IND or u not in T or state(u)=='C':continue
    ph=phase(u) or ('1' if T[u][1]<D.date(2027,5,1) else '3');rm=ROOM.get(u)
    nx=[q for q in byroom.get(rm,[]) if state(q)=='N' and T[q][0]>=T[u][1] and q!=u and T[q][0]>T[u][0]] if rm and not rm.startswith('CX') else []
    g=CXP.get(ph)
    m=re.match(r'Gen (\d+)',rm or '')
    if P[u][0]=='Fire Alarm':
        q=re.search(r'(ERR|ER|MV|HVR|HV|Gen) (\d+)',' '.join(P[u]));n=int(q.group(2)) if q else 0;g=CXP[(byroom and next((phase(x) for x in byroom.get(rm,[]) if phase(x)),None)) or (re.search(r'PH(\d)',' '.join(P[u])+A[u].activity_id) or [0,'1'])[1]]
    if nx:put(u,min(nx,key=lambda q:T[q][0]));continue
    if re.search(r'(?i)start.?up|ready|energiz|test|term|pull|connect|set |install|tie|FA |feeder|raceway|bus|shore|secur|ground',A[u].name) and u not in cxall and T[u][1]<=T[g['m3s']][0]:put(u,g['m3s'])
    elif u!=g['fin'] and T[u][1]<=T[g['fin']][0]:put(u,g['fin'])
    elif u!=g['msc']:put(u,I('MDC2.MIL.1150')) if A[u].activity_id!='MDC2.MIL.1150' else None
print('cycles',[(A[u].activity_id) for u in cyc()][:20])
_pr=preds();_fp=idx['MDC2.MIL.1390']
for u in A:
    if u in IND or _pr[u] or state(u)=='C' or u==_fp:continue
    put(_fp,u)
def run():
    p.relations=[Relation(uid=str(500000+i),predecessor_uid=a,successor_uid=b,type=t,lag=l) for i,((a,b),(t,l)) in enumerate(rel.items())]
    compute_dates(p,hold_unlinked_dates=False,apply_dates=True)
ES=lambda u:D_(A[u].early_start[:10]);EF=lambda u:D_(A[u].early_finish[:10])
def snap(u):return C6 if A[u].calendar_uid=='649' else C5
GATE=re.compile(r'(?i)permanent power|^set |skid|GIS|pulls|^pull|engine|start.?up|IMP|epoxy|framing|frame|fire protection|suppression|paving|grading|landscap|wet util|delivery|core drill|erect|exhaust cx|excavat|underground|deep|shallow|install in-slab|saw cut|permanent roof|temp dry|admin|office|caulking|piping testing')
def snet(u,d):A[u].constraint_type='Start On or After';A[u].constraint_date=nxt(d,snap(u)).isoformat()
if __name__=='__main__':
    run();late=[];n=0
    pq=preds()
    for u in A:
        if state(u)=='N' and u in T and T[u][0]>DD and (GATE.search(A[u].name) or 'TAB' in A[u].name or not pq[u]) and cnt(ES(u),T[u][0],C5)>1:snet(u,T[u][0]);n+=1
    run()
    # second pass: any of our own rows still floating more than two weeks ahead of October
    for u in A:
        if state(u)=='N' and u in T and not A[u].constraint_type and T[u][0]>DD and cnt(ES(u),T[u][0],C5)>10:snet(u,T[u][0]);n+=1
    run();print('date gates',n,'ties',len(rel),'skipped to avoid loops',len(SKIP))
    for ph in '123':
        g=CXP[ph];print('PH'+ph,{k:(ES(g[k]).isoformat()[2:],T[g[k]][0].isoformat()[2:]) for k in('pp','en','m3s','l3','l4','l5','msc')})
    d=collections.defaultdict(list)
    for u in A:
        if state(u)=='N' and u in T:d[re.sub(r'[\d-].*','',str(ROOM.get(u))).strip()+' '+str(phase(u) or '')].append((cnt(T[u][1],EF(u),C5) if EF(u)>T[u][1] else -cnt(EF(u),T[u][1],C5)))
    for k,v in sorted(d.items()):v.sort();print(f'{k:22s} n{len(v):4d} median {v[len(v)//2]:4d} p90 {v[int(len(v)*.9)]:4d} min {v[0]} max {v[-1]}')
    # drivers of each L3 start
    def trace(u,k=40):
        pq=preds();out=[]
        while u and len(out)<k:
            out.append((A[u].activity_id,A[u].name[:40],str(ES(u)),str(EF(u)),str(T[u][0]) if u in T else '',A[u].constraint_date or ''));c=[(EF(a) if t=='Finish to Start' else ES(a),a) for a,(t,l) in pq[u] if state(a)!='C'];
            if A[u].constraint_date and ES(u)<=D_(A[u].constraint_date[:10]):break
            u=max(c)[1] if c else None
        return out
    for ph in '123':
        print('--- PH',ph)
        for x in trace(CXP[ph]['m3s']):print('  ',x)
    pickle.dump(dict(p=p,rel=rel,ST=ST,T=T,DUR=DUR,H0=H0,GRP=GRP,ROOM=ROOM,LANE=LANE,LOG=dict(LOG),P=P,ORIG=ORIG,OID=OID,CXP=CXP,IND=IND),open(S+'work/b4.pkl','wb'))
