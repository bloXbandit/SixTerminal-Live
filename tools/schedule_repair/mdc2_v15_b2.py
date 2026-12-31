"""Stage 2: rows. Dedupe, renumber, add October rows, target windows, status. Pickles model + targets."""
import pickle
from b1 import *
d_=D.date.fromisoformat; T1=D.timedelta(1)
def wadd(d,n):
    n=int(round(n));s=1 if n>=0 else -1
    while d.weekday()>4:d+=T1
    for _ in range(abs(n)):
        d+=s*T1
        while d.weekday()>4:d+=s*T1
    return d
DD=D.date(2026,12,7)
LOG=collections.defaultdict(list)      # change log for the user
T={}                                   # uid -> [start,finish] October target
OID={}                                 # uid -> october id
JER=set(); BASE={}                     # uid -> base hours
GRP={}                                 # uid -> hours group
LANE={}                                # uid -> (trade key, phase)
ROOM={}                                # uid -> room key
uid_a=max(int(a.uid) for a in p.activities)+1000
uid_w=max(int(w.uid) for w in p.wbs_nodes)+1000
A={a.uid:a for a in p.activities}
for a in p.activities:
    a.udfs=dict(a.udfs or {})
ORIG={a.uid:a.activity_id for a in p.activities}
H0={a.uid:(a.planned_labor_units or 0) for a in p.activities}

# ---- October lookup by room group ----
for k,o in O.items():
    m=re.match(r'MDC2\.PH1\.CUP\.(0\d)\.',k)
    if m:o['name']=re.sub(r'(HX|WCC)-CUP-\d\d',r'\1-CUP-'+m.group(1),o['name'])
OG=collections.defaultdict(dict)
for k,o in O.items():
    m=re.match(r'(.+)\.(\w+)$',k)
    if m:OG[m.group(1)][k]=o
    else:pass
for k in [k for k in OG['MDC2.GN.PH2.324'] if int(k[-4:])>=1880]:
    o=OG['MDC2.GN.PH2.324'].pop(k);o['name']=o['name'].replace('Gen 324','Gen 314');OG['MDC2.GN.PH2.314'][k]=o
def find(g,pat,neg=None):
    r=[(k,o) for k,o in sorted(OG[g].items()) if re.search(pat,o['name'],re.I) and not(neg and re.search(neg,o['name'],re.I))]
    return r[0] if r else None
def win(o):return [d_(o['s']),d_(o['f'])]
KEY=[('fp',r'Fire Protection|Fire Suppression',None),('mech',r'OH Rough In Mech|Install Hangers and Supp',None),('elec',r'OH Rough In Elec|Install Electrical OH',None),
 ('frame',r'Drywall Framing|Frame Walls',None),('wall',r'^Wall Rough In|InWall MEP|^In-wall Rough',None),('htf',r'Hang/Tape',r'Leave'),('paint1',r'First Coat',None),('floor',r'Floor Fin',None),
 ('trim',r'Device Trim',None),('crah',r'Set CRA',None),('skid',r'Set Elec|Set GIS',None),('pull',r'Pulls',None),('mfin',r'Mechanical Final|Tie-In Mech',None),
 ('lof',r'Frame Drywall Leave',None),('low',r'MEP In-wall',None),('loh',r'Drywall Leave-Out|Leave-Out',r'^Frame'),('pf',r'Final Paint',None),('clean',r'Final Clean',None),('term',r'Terminations',None),('test',r'Testing and',None),('start',r'Start ups|Ready to Energize',None)]
def room(g):return {k:find(g,a,b) for k,a,b in KEY}

# ---- WBS helpers ----
kids=collections.defaultdict(list)
def rekids():
    kids.clear()
    for w in p.wbs_nodes:kids[w.parent_uid].append(w)
rekids()
def folder(parent,name):
    global uid_w
    for w in kids[parent]:
        if w.name==name:return w.uid
    w=copy.deepcopy(p.wbs_nodes[-1]);w.uid=str(uid_w);uid_w+=1;w.name=name;w.parent_uid=parent
    w.code=re.sub(r'[^A-Za-z0-9]+','-',name)[:36].strip('-');w.sequence_num=max([k.sequence_num or 0 for k in kids[parent]]+[0])+10;w.id_prefix=None
    sib={k.code for k in kids[parent]};n=2;c=w.code
    while w.code in sib:w.code=f'{c[:33]}-{n}';n+=1
    p.wbs_nodes.append(w);W[w.uid]=w;kids[parent].append(w);return w.uid
def byp(*names):
    u=root
    for n in names:u=folder(u,n)
    return u
root=[w for w in p.wbs_nodes if not w.parent_uid or w.parent_uid not in W][0].uid
T0=next(a for a in p.activities if a.activity_type=='Task Dependent')
def new(id,name,w,days,ms=False):
    global uid_a
    a=copy.deepcopy(T0);a.uid=str(uid_a);uid_a+=1;a.activity_id=id;a.name=name[:120];a.wbs_uid=w
    a.activity_type='Finish Milestone' if ms else 'Task Dependent';a.planned_duration=days;a.udfs={}
    a.actual_start=a.actual_finish=None;a.status='Not Started';a.constraint_type=a.constraint_date=None;a.notes=None
    p.activities.append(a);A[a.uid]=a;H0[a.uid]=0;P[a.uid]=path(w);DUR[a.uid]=days
    return a
DUR={a.uid:(a.planned_duration or 0)/8 for a in p.activities}
def dead(us,why):
    us=set(us)
    for u in us:LOG['removed'].append((A[u].activity_id,A[u].name,H0[u],why));A.pop(u)
    p.activities[:]=[a for a in p.activities if a.uid not in us]
    DEAD.update(us)
DEAD=set()
CREW=[(r'set fan wal|set cdus',4),(r'electrical oh/fire|oh rough in electrical|oh branch electrical|install electrical overhead|oh electrical',8),
 (r'pull control|term control|terminate wire for controls|pull wire for controls',4),(r'electrical pulls|pulls electrical',8),(r'pull from edp.*fan',8),(r'term from edp.*fan',6),(r'pull from edp.*cdu|pull from skid',6),(r'term from edp.*cdu|term from skid',4),
 (r'terminations and controls',6),(r'mep overhead hangers|hangers and double strut',6),(r'cable tray',6),(r'lighting',6),(r'ductbank|tie-in mv|tie-in fiber',6),(r'feeders to adc',6),(r'lightning',4),
 (r'in-?wall mep|mep in-wall|electrical rough-in|in wall rough|wall rough',4),(r'ceiling grid devices',6),(r'set edps|set gis|set msb|set lb-|set cb-|set cp-|electrical skids',4),(r'trim out(?! mech)',4),(r'core drill',3),(r'testing and inspec',3),(r'start ups',3),(r'ready to energize',2),(r'punchlist',2),
 (r'vesda',3)]
def crew(n):
    n=n.lower()
    if re.search(r'inspection of|plumbing|hang ?/|paint|mechanical|drywall leave|mep in-wall inspection|above ceiling',n):return 0
    for a,c in CREW:
        if re.search(a,n):return c
    return 0
def fromoct(k,w,grp,rm,name=None):
    o=O[k];a=new(k,name or o['name'],w,max(1,round(o['dur'] or 1)))
    T[a.uid]=win(o);OID[a.uid]=k;ROOM[a.uid]=rm;c=crew(a.name)
    if c:H0[a.uid]=c*8*DUR[a.uid];GRP[a.uid]=grp
    LOG['added'].append((k,a.name,c));return a

PHN={i:f'Phase {i} (Build-Out)' for i in '123'}
rows=lambda rx:[a for a in p.activities if re.search(rx,' / '.join(P[a.uid]))]

# ---- 1. duplicates out ----
dead([a.uid for a in rows(r'ERR (201|101)$')],'Duplicate of the reserve electrical room already carried under its February number')
dead([a.uid for a in rows(r'^Phase.*(MV|WBO MV) (101|102|103|104|105|106)$')],'February MV room that October renamed as an HV room, already in the HV folders')
dead([a.uid for a in p.activities if '.DA.HA.' in a.activity_id],'Broad data hall row replaced by the detailed hall and gallery rows')

# ---- 2. electrical rooms ----
ERK=['fp','mech','elec','frame','wall','htf','paint1','floor','trim','skid','crah','pull','mfin','term','test','start']
def renamew(old,newn):
    for w in p.wbs_nodes:
        if w.uid==old:w.name=newn;w.code=newn.replace(' ','-')
seenw=set()
for ph in '123':
    for old,nw in ERM[ph].items():
        g=f'MDC2.PH{ph}.{"ER."+nw if nw.isdigit() else nw}'
        if g not in OG:g=f'MDC2.PH{ph}.ER.{nw[-3:]}'
        assert g in OG,(ph,nw)
        rm='ER '+nw if nw.isdigit() else 'ERR '+nw[-3:]
        R=room(g);rr=sorted(rows(rf'^Phase {ph}.*/ ER {old}$'),key=lambda a:a.activity_id);assert len(rr)==16,(old,len(rr))
        for a,k in zip(rr,ERK):
            ido,o=R[k];LOG['renumbered'].append((a.activity_id,ido,rm));a.activity_id=ido
            a.name=f'{a.name} ({rm})';T[a.uid]=win(o);OID[a.uid]=ido;DUR[a.uid]=max(1,round(o['dur']) if k!='elec' else 5);ROOM[a.uid]=rm;LANE[a.uid]=('ER-'+k,ph)
            if H0[a.uid]:GRP[a.uid]='er'
        w=rr[0].wbs_uid;seenw.add((w,rm))
        for k in('lof','low','loh','pf','clean'):
            if R[k]:a=fromoct(R[k][0],w,'er',rm);LANE[a.uid]=('ER-'+k,ph)
        bd=new(f'{g}.2100',f'Install Bus Duct ({rm})',w,10);s=T[next(a.uid for a,k in zip(rr,ERK) if k=='skid')][1];T[bd.uid]=[wadd(s,1),wadd(s,5)];ROOM[bd.uid]=rm;LANE[bd.uid]=('ER-bus',ph)
        GRP[bd.uid]='bus';H0[bd.uid]=15429/24;LOG['added'].append((bd.activity_id,bd.name,1))
        for a in rows(rf'^Fire Alarm.*/ ER {old}$'):
            if a.uid in ROOM or a.activity_id.startswith('MDC2.FA.X'):continue
            f=T[next(x.uid for x,k in zip(rr,ERK) if k=='paint1')][1]
            LOG['renumbered'].append((a.activity_id,'MDC2.FA.'+rm.replace(' ','.')+'.1000',rm));a.activity_id='MDC2.FA.'+rm.replace(' ','.')+'.1000';a.name=f'Install VESDA Rack ({rm})'
            T[a.uid]=[wadd(f,1),wadd(f,3)];ROOM[a.uid]=rm;LANE[a.uid]=('FA-er',ph);GRP[a.uid]='fa';seenw.add((a.wbs_uid,rm))
for w,n in seenw:renamew(w,n)
# ---- 3. MV rooms: keep the JER breakdown, October windows ----
seenw=set()
for old,nw in MVM.items():
    ph=MVPH[nw];g=f'MDC2.PH{ph}.MV.{nw}';R=room(g);rm='MV '+nw
    rr={a.activity_id[-4:]:a for a in rows(rf'^Phase {ph}.*/ (WBO )?MV {old}$')};assert len(rr)==26,(old,len(rr))
    wn=lambda k:win(R[k][1]);e0=wn('elec')[0]
    S1={'1010':'fp','1030':'mech','1060':'elec','1090':'frame','1110':'wall','1120':'htf','1140':'paint1','1150':'floor','1160':'crah','1130':'pull','1180':'skid','1220':'mfin','1210':'trim','1230':'term','1250':'test','1260':'start'}
    sp={'1020':lambda:[wadd(wn('fp')[1],1),wadd(wn('fp')[1],2)],'1040':lambda:[wadd(e0,-3),wadd(e0,-1)],'1050':lambda:[wadd(e0,-1),wadd(e0,2)],'1070':lambda:[wadd(e0,1),wadd(e0,4)],'1080':lambda:[wadd(e0,2),wadd(e0,5)],
        '1100':lambda:[wn('wall')[0]]*2,'1170':lambda:[wadd(wn('skid')[1],1),wadd(wn('skid')[1],5)],'1190':lambda:[wadd(wn('pull')[0],3),wadd(wn('pull')[0],6)],'1200':lambda:[wadd(wn('pull')[0],7),wadd(wn('pull')[0],9)],'1240':lambda:[wadd(wn('trim')[1],1),wadd(wn('trim')[1],2)]}
    dd={'1010':2,'1020':2,'1030':5,'1090':2,'1120':5,'1140':2,'1150':2,'1160':2,'1250':10}
    for n,a in rr.items():
        T[a.uid]=wn(S1[n]) if n in S1 else sp[n]();ROOM[a.uid]=rm;LANE[a.uid]=('MV-'+n,ph)
        if n=='1060':T[a.uid]=[wadd(e0,4),wadd(e0,6)]
        if n in S1 and n!='1060':nid=R[S1[n]][0];OID[a.uid]=nid;
        else:nid=f'{g}.2{n[1:]}'
        LOG['renumbered'].append((a.activity_id,nid,rm));a.activity_id=nid
        a.name=a.name.replace(f'MV {old}',rm).replace('Penatration','Penetration').replace("Rough In's",'Rough Ins');DUR[a.uid]=dd.get(n,max(1,round(DUR[a.uid])))
        if H0[a.uid]:GRP[a.uid]='mv'
        seenw.add((a.wbs_uid,('WBO ' if a.name.find('WBO')>=0 or n in('1010','1030','1090','1120','1140','1150','1160','1220') else '')+rm))
    wj=rr['1040'].wbs_uid;ww=rr['1010'].wbs_uid
    for k in('lof','low','loh','pf','clean'):
        if R[k]:a=fromoct(R[k][0],wj if k=='low' else ww,'mv',rm);LANE[a.uid]=('MV-'+k,ph)
    for a in rows(rf'^Fire Alarm.*/ MV {old}$'):
        n=a.activity_id[-4:];f=wn('paint1')[1];tt=wn('test')
        T[a.uid]={'1000':[wadd(f,1),wadd(f,10)],'1010':[wadd(f,11),wadd(f,15)],'1020':[wadd(tt[0],0),wadd(tt[0],4)]}[n];ROOM[a.uid]=rm;LANE[a.uid]=('FA-mv'+n,ph);GRP[a.uid]='fa'
        a.activity_id=f'MDC2.FA.X{rm.replace(" ",".")}.{n}';a.name=re.sub(r'MV \d+',rm,a.name);seenw.add((a.wbs_uid,rm))
# ---- 4. HV rooms: October rows in full; old MV fire alarm moves here ----
HVG={'HV 101':('1','MDC2.PH1.HV.101'),'HV 104':('1','MDC2.PH1.HV.104'),'HV 105':('1','MDC2.PH1.HV.105'),'HVR 101-R':('1','MDC2.PH1.HVR101'),'HV 103':('2','MDC2.PH2.HV.103'),'HV 102':('3','MDC2.PH3.HV.102')}
for rm,(ph,g) in HVG.items():
    ex={a.activity_id:a for a in rows(rf'^Phase {ph}.*/ {re.escape(rm)}$')};w=next(iter(ex.values())).wbs_uid;names=set()
    for k,o in sorted(OG[g].items()):
        if g.endswith('HVR101') and re.search(r'Overhead (Caulking|Paint)|HV10\d-',o['name']):continue
        if not o['dur'] or re.search(r'Overhead (Caulking|Paint)',o['name']):continue
        nm=o['name'].replace('Level 2 - ','')
        if nm in names:continue
        names.add(nm)
        if k in ex:
            a=ex[k];a.name=nm;T[a.uid]=win(o);OID[a.uid]=k;ROOM[a.uid]=rm;DUR[a.uid]=max(1,round(o['dur']));GRP[a.uid]='hv'
        else:a=fromoct(k,w,'hv',rm,nm)
        for kk,pa,ne in KEY:
            if re.search(pa,nm,re.I) and not(ne and re.search(ne,nm,re.I)):LANE[a.uid]=('HV-'+kk,ph);break
    R=room(g);f=win(R['trim'][1])[1]
    a=new(f'{g}.2100',f'Install DC Power Plant and Batteries ({rm})',w,10);s=win(R['skid'][1])[1];T[a.uid]=[wadd(s,1),wadd(s,5)];ROOM[a.uid]=rm;LANE[a.uid]=('HV-dc',ph);GRP[a.uid]='dc';H0[a.uid]=5859/6;LOG['added'].append((a.activity_id,a.name,1))
    old=[o for o,n in MVHV.items() if n==rm][0]
    for a in [x for x in rows(rf'^Fire Alarm.*/ MV {old}$') if x.uid not in T]:
        n=a.activity_id[-4:];f=win(R['paint1'][1])[1];tt=win(R['test'][1])
        T[a.uid]={'1000':[wadd(f,1),wadd(f,10)],'1010':[wadd(f,11),wadd(f,15)],'1020':[tt[0],wadd(tt[0],4)]}[n];ROOM[a.uid]=rm;LANE[a.uid]=('FA-mv'+n,ph);GRP[a.uid]='fa'
        a.activity_id=f'MDC2.FA.{rm.replace(" ",".")}.{n}';a.name=re.sub(r'MV \d+',rm,a.name);seenw.add((a.wbs_uid,rm))
for w,n in seenw:renamew(w,n)
for a in p.activities:a.activity_id=a.activity_id.replace('MDC2.FA.XMV','MDC2.FA.MV')
for w in p.wbs_nodes:
    if w.name=='MV Rooms' and W[w.parent_uid].name=='Fire Alarm':w.name='MV / HV Rooms'
# ---- 5. generators ----
for ph in '123':
    for n in sorted({int(m.group(1)) for a in rows(rf'^Phase {ph}.*Gen \d+ - ') for m in [re.search(r'GEN\.(\d+)\.',a.activity_id)]}):
        g=f'MDC2.GN.PH{ph}.{n}';assert g in OG,g
        x=lambda pat,neg=None:win(find(g,pat,neg)[1])
        rr={a.activity_id[-4:]:a for a in rows(rf'^Phase {ph}.*Gen {n} - ')};assert len(rr)==23
        h=x('Hangers and Supp');e=x('OH/Fire Alarm');wj=rr['1010'].wbs_uid;ww=rr['1050'].wbs_uid;rm=f'Gen {n}'
        ep=x('Initial Coat of Epoxy');fr=x('^Frame Walls');pr=x('1st Coat of Paint -');lbb=x('Set Gen LB');pm=x('From MSB to LBB');tl=x('Term Feeders at LBB');pg=x('from LBB to Gen');tg=x('Term Feeders at Gen');pn=x('LBB to Next Gen LBB','Term');tn=x('Term Feeders from LBB to Next');li=x('Install Lighting')
        TT={'1010':[wadd(h[0],-1),wadd(h[0],1)],'1020':[wadd(h[0],1),wadd(h[0],4)],'1030':[e[0],wadd(e[0],1)],'1040':[wadd(e[0],2),e[1]],'1050':x("Set SCR"),'1060':ep,'1070':[wadd(ep[1],1)]*2,'1080':[fr[0]]*2,
            '1090':x('Install IMP'),'1100':lbb,'1130':x('Set Engine'),'1110':pm,'1140':tl,'1120':pn,'1150':[fr[0],wadd(fr[0],3)],'1160':[wadd(pg[0],1),wadd(pg[0],2)],'1170':li,'1180':[wadd(pr[1],1),wadd(pr[1],4)],
            '1190':pg,'1200':[wadd(pg[1],1)]*2,'1220':[wadd(tg[0],1),wadd(tg[0],3)],'1210':[wadd(tn[0],0),wadd(tn[0],3)],'1230':x('Engine Start Up')}
        for s,a in rr.items():
            T[a.uid]=TT[s];ROOM[a.uid]=rm;LANE[a.uid]=('GEN-'+s,ph);a.name=a.name.replace('Penatration','Penetration');DUR[a.uid]=max(1,round(DUR[a.uid]))
            if s=='1040':DUR[a.uid]=12
            if s in('1050',):DUR[a.uid]=1
            if H0[a.uid]:GRP[a.uid]='gen'
        for pat,neg in ((r'Fire Suppression',None),('Pour Curbs',None),('^Frame Walls',None),('Hang/Tape/Finish Drywall -',None),('1st Coat of Paint -',None),('Fuel Oil Piping',None),('Exhaust Louvers -',None),('Sound Att',None),('Set Day Tanks',None),('Gen Flues',None),('Final Coat of Floor',None),('Final Paint',None),('Final Clean',None)):
            k,o=find(g,pat,neg);nm=re.sub(r' - \(',' (',o['name']).replace(' (',' **WBO (',1) if '**' not in o['name'] else o['name']
            a=fromoct(k,ww,'gen',rm,nm);LANE[a.uid]=('GEN-'+pat[:8],ph)
        for a in rows(rf'^Fire Alarm.*/ Gen {n}$'):T[a.uid]=[wadd(li[1],1),wadd(li[1],5)];ROOM[a.uid]=rm;LANE[a.uid]=('FA-gen',ph);GRP[a.uid]='fa'
    a=new(f'MDC2.PH{ph}.GEN.SHORE.1000',f'Install Generator Shore Power (PH{ph} Generators)',byp(PHN[ph],'Generator Rooms'),20)
    tg=[T[x.uid] for x in p.activities if LANE.get(x.uid)==('GEN-1220',ph)];s=sorted(tg)[len(tg)//2][1];T[a.uid]=[wadd(s,1),wadd(s,20)];GRP[a.uid]='shore';H0[a.uid]=5900/3;LANE[a.uid]=('SHORE','x');ROOM[a.uid]=f'shore{ph}';LOG['added'].append((a.activity_id,a.name,1))
# ---- 6. halls and galleries ----
HALL={'1':'Data Hall (DH 202)','2':'Data Hall (DH 201)','3':'Data Hall (DH 101)'}
for ph in '123':
    ex={a.activity_id:a for a in p.activities if re.match(rf'MDC2\.PH{ph}\.(DH|GL|GAL)\d',a.activity_id)};hw=byp(PHN[ph],HALL[ph]);seen=set()
    for g in sorted(k for k in OG if re.match(rf'MDC2\.PH{ph}\.(DH|GL|GAL)\d',k)):
        for k,o in sorted(OG[g].items()):
            nm=o['name'];m=re.search(r'(DH|GL)[ -]?(\d+)\s*\(?\s*(East|West)?',nm[max(0,nm.rfind('(EQP')):] if '(EQP' in nm else nm[-26:])
            side=None
            m2=re.findall(r'(DH|GL) ?(\d{3}) ?\(?(East|West)?',nm)
            if m2:side=m2[-1]
            else:
                q=re.search(r'(DH|GL|GAL)(\d+)([EW])?$',g);side=('GL' if q.group(1)!='DH' else 'DH',q.group(2),{'E':'East','W':'West',None:''}[q.group(3)])
            q=re.search(r'(DH|GL)(\d+)([EW])$',g)
            if q and '(EQP' not in nm:side=(q.group(1),q.group(2),{'E':'East','W':'West'}[q.group(3)])
            rm=f'{side[0]} {side[1]} {side[2]}'.strip()
            if (rm,nm) in seen or re.search(r'Inspection|Install DFH',nm) and k not in ex:continue
            seen.add((rm,nm));w=folder(hw,rm)
            ms=not o['dur']
            if k in ex:
                a=ex.pop(k);a.name=nm[:120];a.wbs_uid=w;P[a.uid]=path(w);T[a.uid]=win(o);OID[a.uid]=k;ROOM[a.uid]=rm;DUR[a.uid]=max(1,round(o['dur']))
                if H0[a.uid]:GRP[a.uid]='hall'
            else:a=fromoct(k,w,'hall',rm,nm)
            if ms:a.activity_type='Finish Milestone';DUR[a.uid]=0;H0[a.uid]=0;GRP.pop(a.uid,None)
            LANE[a.uid]=('H-'+re.sub(r'EDP-GL\d+|\(.*?\)|[-,\d]|GL|DH|East|West|Primary Source|Backup Source|thru|\s','',nm)[:22]+side[0],'x')
    print('hall leftovers',ph,[(a.activity_id,a.name,H0[a.uid]) for a in ex.values()])
    for a in rows(rf'^Fire Alarm.*Data Hall PH{ph}$'):
        z=[T[x] for x in T if re.search(rf'PH{ph}\.DH\d+[EW]\.',A[x].activity_id) and 'Grid Devices' in A[x].name]
        T[a.uid]=[min(z)[0],wadd(min(z)[0],19)] if a.activity_id.endswith('1000') else [wadd(max(z)[1],1),wadd(max(z)[1],10)];ROOM[a.uid]=f'FADH{ph}';GRP[a.uid]='fa';LANE[a.uid]=('FA-dh'+a.activity_id[-4:],'x')
    # security / low voltage
    ref={'DH':[T[x] for x in T if re.search(rf'PH{ph}\.DH\d+[EW]\.',A[x].activity_id) and 'OH Branch Elec' in A[x].name],'RM':[T[x] for x in T if LANE.get(x)==('ER-trim',ph)]}
    for q,(nm,wn_) in enumerate((('data hall and galleries','DH'),('electrical and generator rooms','RM'))):
        z=sorted(ref[wn_]);a=new(f'MDC2.PH{ph}.SEC.{1000+10*q}',f'Security, WiFi and DAS Rough In - PH{ph} {nm}',byp(PHN[ph],'Security and Low Voltage'),20);T[a.uid]=[z[0][0],wadd(z[0][0],19)];ROOM[a.uid]=f'SEC{ph}{q}';LANE[a.uid]=('SEC','x');GRP[a.uid]='sec';H0[a.uid]=8428/8;LOG['added'].append((a.activity_id,a.name,1))
        t0=T[a.uid];a=new(f'MDC2.PH{ph}.SEC.{1100+10*q}',f'Telecom and Special Systems Rough In - PH{ph} {nm}',a.wbs_uid,20);T[a.uid]=[wadd(t0[0],10),wadd(t0[0],29)];ROOM[a.uid]=f'SPC{ph}{q}';LANE[a.uid]=('SPC','x');GRP[a.uid]='sec';H0[a.uid]=9893/6;LOG['added'].append((a.activity_id,a.name,1))
    for q,(nm,kk,hh) in enumerate((('electrical, MV and HV rooms','ER-wall',5000),('generators','GEN-1150',3500),('data hall and galleries','H',3500))):
        z=sorted(T[x] for x in T if (LANE.get(x)==(kk,ph) if kk!='H' else re.search(rf'PH{ph}\.GL\d+[EW]\.',A[x].activity_id) and 'Wall MEP' in A[x].name))
        a=new(f'MDC2.PH{ph}.GRD.{1000+10*q}',f'Grounding and Bonding - PH{ph} {nm}',byp(PHN[ph],'Grounding'),30);T[a.uid]=[z[0][0],wadd(z[0][0],29)];ROOM[a.uid]=f'GRD{ph}{q}';LANE[a.uid]=('GRD'+kk,'x');GRP[a.uid]='grd';H0[a.uid]=hh;LOG['added'].append((a.activity_id,a.name,1))
# ---- 7. CUP ----
def add_group(g,w,grp,rm,lane=None,ph='x',skip=None):
    ex={a.activity_id:a for a in p.activities}
    for k,o in sorted(OG[g].items()):
        if skip and re.search(skip,o['name']):continue
        if k in ex:
            a=ex[k];a.name=o['name'][:120];T[a.uid]=win(o);OID[a.uid]=k;ROOM[a.uid]=rm;DUR[a.uid]=max(1,round(o['dur']))
            if H0[a.uid]:GRP[a.uid]=grp
        else:a=fromoct(k,w,grp,rm)
        if lane:LANE[a.uid]=(lane+k[-4:],ph)
add_group('MDC2.PH1.CUP.EH',next(a.wbs_uid for a in p.activities if a.activity_id=='MDC2.PH1.CUP.EH.1030'),'cup','CUP East')
add_group('MDC2.PH2.CUP.WH',next(a.wbs_uid for a in p.activities if a.activity_id=='MDC2.PH2.CUP.WH.1030'),'cup','CUP West')
E_=lambda n:win(O['MDC2.PH1.CUP.EH.'+n]);W_=lambda n:win(O['MDC2.PH2.CUP.WH.'+n])
aft=lambda t,a,b:[wadd(t[1],a),wadd(t[1],b)]
R1={'1000':E_('1000'),'1010':E_('1030'),'1020':E_('1020'),'1030':E_('1200'),'1040':E_('1130'),'1050':aft(E_('1130'),1,5),'1060':E_('1060'),'1070':[wadd(E_('1040')[0],0),wadd(E_('1040')[0],4)],'1080':[wadd(E_('1040')[0],5),wadd(E_('1040')[0],9)],'1090':E_('1050'),'1100':aft(E_('1150'),1,5),'1110':aft(E_('1150'),6,10),'1120':aft(E_('1150'),11,15),
    '1130':W_('1000'),'1140':W_('1030'),'1150':W_('1020'),'1160':W_('1200'),'1170':W_('1130'),'1260':aft(W_('1130'),1,5),'1190':W_('1060'),'1200':[wadd(W_('1040')[0],0),wadd(W_('1040')[0],4)],'1210':[wadd(W_('1040')[0],5),wadd(W_('1040')[0],9)],'1220':W_('1050'),'1230':aft(W_('1170'),1,5),'1240':aft(W_('1170'),6,10),'1250':aft(W_('1170'),11,15)}
for a in p.activities:
    m=re.match(r'MDC2\.PH1\.L1\.R1\.(\d+)',a.activity_id)
    if m:
        T[a.uid]=R1[m.group(1)];ROOM[a.uid]='CUP East' if int(m.group(1))<1130 else 'CUP West'
        if H0[a.uid]:GRP[a.uid]='cup'
        if ROOM[a.uid]=='CUP West':a.wbs_uid=byp(PHN['2'],'CUP','Level 1 -Rough-Ins / Room Builds');P[a.uid]=path(a.wbs_uid)
LUPW=collections.defaultdict(list)
for a in p.activities:
    m=re.search(r'Lineup (\d)$',P[a.uid][-1]) if P[a.uid] else None
    if m:LUPW[int(m.group(1))].append(a)
for n in range(1,10):
    add_group(f'MDC2.PH1.CUP.0{n}',next(a.wbs_uid for a in LUPW[n] if a.activity_id.startswith('MDC2.PH1.CUP')),'cup',f'Lineup {n}',lane='LU-')
    g=lambda s:win(O[f'MDC2.PH1.CUP.0{n}.{s}'])
    ls=sorted([a for a in LUPW[n] if '.L.UP' in a.activity_id],key=lambda a:a.activity_id);end=g('1120')[1];ph='1' if n<6 else '2' if n<8 else '3'
    qi=ei=si=ri=0
    for a in ls:
        nm=a.name;ROOM[a.uid]=f'Lineup {n}';DUR[a.uid]=max(1,round(DUR[a.uid]))
        if 'Set Equip' in nm:T[a.uid]=[g('1000')[0],wadd(g('1000')[0],2)];
        elif 'Tie-In' in nm:T[a.uid]=[g('1030')[0],wadd(g('1030')[0],5)]
        elif 'Pull' in nm:T[a.uid]=[g('1060')[0],wadd(g('1060')[0],3)]
        elif 'QA' in nm:T[a.uid]=[wadd(end,1+qi),wadd(end,5+qi)];qi+=1
        elif 'Ready' in nm:T[a.uid]=[wadd(end,9+ri)]*2;ri+=1
        elif 'Energiz' in nm:T[a.uid]=[wadd(end,10+ei)]*2;ei+=1
        elif 'Start' in nm:T[a.uid]=[wadd(end,11+si)]*2;si+=1
        else:print('lineup?',a.activity_id,nm)
        LANE[a.uid]=('LUP-'+a.activity_id[-3:] if False else 'LUP-'+re.sub(r'\d','',nm)[:26],'x')
        if H0[a.uid]:GRP[a.uid]='cup'
# ---- 8. admin ----
w1=next(a.wbs_uid for a in p.activities if a.activity_id=='MDC2.PH1.1ST.FL.1050');w2=next(a.wbs_uid for a in p.activities if a.activity_id=='MDC2.PH1.2ND.FL.1040')
hh={'1ST.FL':H0[next(a.uid for a in p.activities if a.activity_id=='MDC2.PH1.1ST.FL.1050')],'2ND.FL':H0[next(a.uid for a in p.activities if a.activity_id=='MDC2.PH1.2ND.FL.1040')]}
for f,w in(('1ST.FL',w1),('2ND.FL',w2)):
    add_group(f'MDC2.PH1.{f}',w,'adm','Admin '+f)
    for a in p.activities:
        if a.activity_id.startswith(f'MDC2.PH1.{f}.'):H0[a.uid]=hh[f]/2;GRP[a.uid]='adm';T[a.uid]=win(O[a.activity_id]);DUR[a.uid]=40
add_group('MDC2.PH1.ADM.OB',w1,'adm','Admin offices')
# ---- 9. roof, site, slabs ----
rw=byp('Building Construction (Core & Shell)','Roof')
add_group('MDC2.ROOF.MEP',byp('Building Construction (Core & Shell)','Roof','MEP'),'roof','Roof MEP')
add_group('MDC2.ROOF.SYS',byp('Building Construction (Core & Shell)','Roof','Roofing'),'roof','Roofing')
add_group('MDC2.ROOF.PLAT',byp('Building Construction (Core & Shell)','Roof','Steel Platform and Dry Coolers'),'roof','Platform')
ser={'MDC2.ROOF.1880':('2026-08-26','2026-12-14'),'MDC2.ROOF.1890':('2026-11-04','2027-02-26'),'MDC2.ROOF.1900':('2026-11-16','2027-01-26'),'MDC2.ROOF.1910':('2026-12-02','2027-03-12'),'MDC2.ROOF.1920':('2027-01-07','2027-03-05'),'MDC2.ROOF.1930':('2027-03-08','2027-04-30'),
 'MDC2.EXT.SUT.1730':('2026-09-04','2027-03-12'),'MDC2.EXT.SUT.1740':('2026-12-11','2027-02-25'),'MDC2.EXT.SUT.1750':('2026-10-15','2027-01-28'),'MDC2.EXT.SUT.1760':('2027-01-08','2027-03-11'),'MDC2.EXT.SUT.1770':('2027-01-29','2027-02-25'),'MDC2.EXT.SUT.1780':('2027-03-12','2027-04-15'),'MDC2.EXT.SUT.1790':('2027-04-16','2027-05-13'),
 'MDC2.PH1.CHLR.4000':('2027-01-07','2027-02-16'),'MDC2.PH2.CHLR.3000':('2027-01-07','2027-02-02')}
for a in p.activities:
    if a.activity_id in ser:
        T[a.uid]=[d_(x) for x in ser[a.activity_id]];n=sum(1 for i in range((T[a.uid][1]-T[a.uid][0]).days+1) if (T[a.uid][0]+i*T1).weekday()<5);DUR[a.uid]=n;ROOM[a.uid]='site '+a.activity_id[-4:]
        if H0[a.uid]:GRP[a.uid]='roof'
    if re.search(r'PH3\.CH',a.activity_id):T[a.uid]=[D.date(2027,1,26),D.date(2027,2,16)];DUR[a.uid]=16;ROOM[a.uid]='dc3'
for k,w,q in [(k,'Ductbanks North','n') for k in('MDC2.UTLI.Nrth.1050','MDC2.UTLI.Nrth.1090','MDC2.UTLI.Nrth.1100')]+[(k,'Ductbanks South','s') for k in('MDC2.UTLI.Sth.1080','MDC2.UTLI.Sth.1090')]+[(k,'Ductbanks East','e') for k in('MDC2.UTLI.Est.1060','MDC2.UTLI.Est.1070','MDC2.UTLI.Est.1080','MDC2.UTLI.Est.1110')]:
    fromoct(k,byp('Building Construction (Core & Shell)','Exterior/Site Utilities',w),'ug',w)
for a in p.activities:
    if a.uid not in T and a.activity_id in O and re.search(r'UTLI',a.activity_id):T[a.uid]=win(O[a.activity_id]);OID[a.uid]=a.activity_id;ROOM[a.uid]='UTLI '+a.activity_id[10:13];GRP[a.uid]='ug';DUR[a.uid]=max(1,round(O[a.activity_id]['dur']));a.name=O[a.activity_id]['name'][:120]
for q,(nm,s,f) in enumerate((('North and East','2027-02-26','2027-03-25'),('South and West','2027-03-26','2027-04-22'))):
    a=new(f'MDC2.SITE.LTG.{1000+10*q}',f'Site Lighting and Branch Circuits - {nm}',byp('Building Construction (Core & Shell)','Exterior/Site Utilities','Site Lighting'),35);T[a.uid]=[d_(s),d_(f)];ROOM[a.uid]='site ltg';GRP[a.uid]='sltg';H0[a.uid]=3500;LANE[a.uid]=('SLTG','x');LOG['added'].append((a.activity_id,a.name,1))
for a in list(p.activities):
    m=re.match(r'MDC2\.ST\.L(\d)\.A(\d+)\.',a.activity_id)
    if m and a.activity_id in O:
        o=O[a.activity_id];T[a.uid]=win(o);OID[a.uid]=a.activity_id;ROOM[a.uid]=f'L{m.group(1)} Area {m.group(2)}';DUR[a.uid]=max(1,round(o['dur']))
        if H0[a.uid]:GRP[a.uid]='slab'
have={(m.group(1),m.group(2)) for a in p.activities for m in [re.match(r'MDC2\.S\w*\.\w+\.L(\d)\.A(\d+)\.',a.activity_id)] if m}
for l,n in sorted({tuple(re.findall(r'\d+',ROOM[u])) for u in ROOM if re.match(r'L\d Area',ROOM[u])}):
    ar=f'L{l} Area {n}'
    if any(re.search(r'(?i)pour slab',a.name) and P[a.uid][-1]==f'Area {n}' and f'Level {l}' in P[a.uid] for a in p.activities):continue
    g=f'MDC2.ST.L{l}.A{n}';w=next(A[u].wbs_uid for u in ROOM if ROOM[u]==ar)
    for pat in('Form & Tie Rebar','Pour Slab','Seal|Cure'):
        r=find(g,pat,'Pads')
        if r:fromoct(r[0],w,'slab',ar)
# ---- 10. precon, LLE, Cx, milestones ----
LN={}
for k,o in O.items():
    m=re.match(r'MDC2\.PH(\d)\.LLE\.',k)
    if m:LN[(m.group(1),re.sub(r'\bER{1,2}\d{3}\s*-?\s*|\s+',' ',o['name'].replace('LLE)','')).strip().lower().replace(' ',''))]=k
def lk(ph,n):
    n=n.replace('CSB','CDB').lower()
    q=[(k,v) for k,v in LN.items() if k[0]==ph]
    if 'transformer' in n:
        c=re.search(r'transformer (\w+) \((\d+)',n);r=[O[v] for k,v in q if re.search(rf'transformer.*{c.group(1)}\({c.group(2)}',k[1])]
    else:
        t={'msb':'msb/edp','ups':"ups's",'cooling towers':'adiabatic','adiabatic':'adiabatic',"crah":"crah's",'gis (se)':'gis(se)','chillers':'chillers','fcw':'fcwunits','mvs':'mvs(msg)','mv switchgear':'mvswitchgear','3mw':'generators(3mw)','4mw':'generators(4mw)','cdus':'cdus'}
        s=next(v for k,v in t.items() if k in n);r=[O[v] for k,v in q if k[1].startswith(s) or s in k[1] and len(k[1])<len(s)+12]
    return r[0] if r else None
for a in p.activities:
    q=' / '.join(P[a.uid]);m=re.search(r'^Phase (\d).*LLE(?! / Skids)',q)
    if m:
        o=lk(m.group(1),a.name)
        if not o and 'hiller' in a.name:o=O['MDC2.PH2.LLE.1300'] if m.group(1)=='2' else dict(s='2026-02-10',f={'1':'2026-12-15','3':'2027-02-19'}[m.group(1)])
        if not o:print('LLE?',a.activity_id,a.name);continue
        T[a.uid]=win(o);ROOM[a.uid]=a.activity_id;DUR[a.uid]=max(1,sum(1 for i in range((T[a.uid][1]-T[a.uid][0]).days+1) if (T[a.uid][0]+i*T1).weekday()<5))
SK={'1':[('2026-11-16','2027-01-14'),('2026-11-30','2027-01-29'),('2026-11-09','2027-01-13')],'2':[('2027-01-04','2027-02-12'),('2027-01-11','2027-02-26'),('2026-12-14','2027-01-22')],'3':[('2027-01-18','2027-03-05'),('2027-01-25','2027-03-26'),('2027-01-11','2027-03-05')]}
for ph in '123':
    for a,(s,f) in zip(sorted(rows(rf'^Phase {ph}.*Skids Assem'),key=lambda a:a.activity_id),SK[ph]):T[a.uid]=[d_(s),d_(f)];ROOM[a.uid]=a.activity_id;GRP[a.uid]='prefab';DUR[a.uid]=sum(1 for i in range((d_(f)-d_(s)).days+1) if (d_(s)+i*T1).weekday()<6)
CXN=[('Permanent Power','Permanent Power'),('Exhaust Cx','Exhaust Cx'),('Fuel Cx','Fuel Cx'),('Piping Testing','Piping Testing'),('Energize Equip','Energize Equip'),('Piping Flush','Piping Flush'),('Level 3','Level 3 Cx'),('Level 4','Level 4 Cx'),('Level 5','Level 5 Cx'),('Building Finals','Building Finals'),('Substantial','Substantial'),('Punchlist','Punchlist')]
for a in p.activities:
    m=re.search(r'^Phase (\d).*(Commissioning|Close-Out)',' / '.join(P[a.uid]))
    if m:
        ph=m.group(1);pat=next(v for k,v in CXN if k in a.name);r=[(k,o) for k,o in O.items() if re.match(rf'MDC2\.PH{ph}\.(CX|CLOUT)',k) and pat in o['name']]
        k,o=r[0];T[a.uid]=win(o);ROOM[a.uid]=f'CX{ph}';DUR[a.uid]=round(o['dur']) or (10 if 'Testing' in a.name else 0);OID[a.uid]=k
        if H0[a.uid]:GRP[a.uid]='cx'
for ph in '123':
    w=byp(PHN[ph],'Commissioning / Closeout');k,o=[(k,o) for k,o in O.items() if re.match(rf'MDC2\.PH{ph}\.CX',k) and 'TAB' in o['name']][0];fromoct(k,w,'cx',f'CX{ph}')
    if ph!='3':k,o=[(k,o) for k,o in O.items() if re.match(rf'MDC2\.PH{ph}\.CLOUT',k) and 'Punch' in o['name']][0];fromoct(k,byp(PHN[ph],'Close-Out'),'cx',f'CX{ph}')
for a in p.activities:
    if a.uid in T:continue
    o=O.get(a.activity_id);q=P[a.uid][0]
    if a.activity_id=='MDC2.MIL.1400':o=O['MDC2.MIL.1250']
    m=re.match(r'MDC2\.MIL\.PH(\d)',a.activity_id)
    if m:
        kw=a.name.replace('Commissioning','Cx').split(' (')[0];r=[x for k,x in O.items() if k.startswith(f'MDC2.MIL.PH{m.group(1)}') and kw in x['name']];o=r[0] if r else o
    if o and q in('Milestones','Preconstruction / Procurement'):T[a.uid]=win(o);OID[a.uid]=a.activity_id;ROOM[a.uid]=a.activity_id
    fp={'GEN.RM.19':'GEN','EL.RM':'ER','MVR':'MV'}
    if re.search(r'GEN\.RM|EL\.RM|MVR|MV\.RM|GN\.RM',a.activity_id) or re.search(r'(Generator|Electrical|MV) Rooms$',' / '.join(P[a.uid])):
        ph=P[a.uid][0][6];fam={'G':'GEN-Final Pa','E':'ER-pf','M':'MV-pf'}[P[a.uid][-1][0]];z=[T[u][1] for u in T if LANE.get(u)==(fam,ph)]
        if z:
            s=max(z);T[a.uid]=[wadd(s,-DUR[a.uid]+1),s] if 'Paint' in a.name else [wadd(s,1),wadd(s,DUR[a.uid])];ROOM[a.uid]=f'{fam}{ph}'
if __name__=='__main__':
    left=[a for a in p.activities if a.uid not in T];c=collections.Counter((' / '.join(P[a.uid])[:60],a.status[:4]) for a in left)
    for k,v in c.items():print('no window',v,k)
    print([(a.activity_id,a.name[:40],a.status) for a in left if a.status!='Completed' and not P[a.uid][0].startswith('Indir')])
    ids=collections.Counter(a.activity_id for a in p.activities);print('dup ids',[k for k,v in ids.items() if v>1][:20]);print(len(p.activities),len(LOG['added']),len(LOG['removed']),sum(x[2] for x in LOG['removed']))
    g=collections.Counter()
    for u,k in GRP.items():
        if u in A:g[k]+=H0[u]
    print({k:round(v) for k,v in g.items()});print('hours no group',[(a.activity_id,a.name[:40],H0[a.uid]) for a in p.activities if H0[a.uid] and a.uid not in GRP and not P[a.uid][0].startswith('Ind')][:60])
    pickle.dump(dict(p=p,T=T,OID=OID,DUR=DUR,H0=H0,GRP=GRP,LANE=LANE,ROOM=ROOM,LOG=dict(LOG),P=P,DEAD=DEAD,ORIG=ORIG),open(S+'work/b2.pkl','wb'))
