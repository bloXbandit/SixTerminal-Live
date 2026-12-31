import sys;sys.path.insert(0,'/tmp/claude-0/s/872804745886/scratchpad/repair')
from roomstarts import SF,SO
import visuals as VZ
import xlsxwriter,openpyxl,glob,re,warnings,datetime as D
from collections import defaultdict
warnings.filterwarnings('ignore')
P='/tmp/claude-0/s/872804745886/scratchpad/'
OUT=P+'MDC2_Manpower_Report_DRAFT.xlsx'
BL,OR,INK,GR='#257DE0','#F47230','#191919','#D9D9D9'
Mo={m:i for i,m in enumerate('January February March April May June July August September October November December'.split(),1)}
f=lambda x: float(x) if x not in (None,'') else 0.0
rd=lambda pat: list(openpyxl.load_workbook(glob.glob(P+pat)[0],read_only=True,data_only=True).worksheets[0].iter_rows(values_only=True))
W=[(D.date(int(r[0]),Mo[r[2]],int(r[3])),f(r[4]),f(r[6])) for r in rd('mdc2_pbi/*Actual_Hours_MDC2*') if str(r[0]).isdigit()]
A={r[0].date():f(r[2]) for r in rd('mdc2_pbi/*mdc2_workers_hours*') if isinstance(r[0],D.datetime)}
assert sum(A.values())==96176 and all(k in {w[0] for w in W} for k in A)
last=max(A); n=len(W); R0=2; RN=R0+n-1; RA=R0+[w[0] for w in W].index(last)
wb=xlsxwriter.Workbook(OUT); wb.set_calc_mode('auto')
F=lambda **k: wb.add_format({'font_name':'Arial','font_size':10,'font_color':INK,'valign':'vcenter',**k})
H=F(bold=True,font_color='#FFFFFF',bg_color='#1F3A5F',align='center',text_wrap=True); HL=F(bold=True,font_color='#FFFFFF',bg_color='#1F3A5F')
T=F(border=1,border_color=GR);TB=F(bold=True,border=1,border_color=GR);TW=F(border=1,border_color=GR,text_wrap=True)
N=F(num_format='#,##0',border=1,border_color=GR,align='center');NB=F(num_format='#,##0',bold=True,border=1,border_color=GR,align='center')
S=F(num_format='+#,##0;-#,##0;0',bold=True,border=1,border_color=GR,align='center')
DT=F(num_format='m/d/yy',border=1,border_color=GR,align='center');PC=F(num_format='0%',border=1,border_color=GR,align='center')
US=F(num_format='$#,##0',border=1,border_color=GR,align='center');USB=F(num_format='$#,##0',bold=True,border=1,border_color=GR,align='center',font_size=12)
IN=F(num_format='#,##0',border=1,border_color=GR,align='center',bg_color='#FFF6CC',font_color='#0000FF');INU=F(num_format='$#,##0',border=1,border_color=GR,align='center',bg_color='#FFF6CC',font_color='#0000FF');INB=F(border=1,border_color=GR,bg_color='#FFF6CC',text_wrap=True);IND=F(border=1,border_color=GR,bg_color='#FFF6CC',num_format='m/d/yy',align='center')
RED=F(num_format='0%',bold=True,border=1,border_color=GR,align='center',font_color='#B42318',bg_color='#FDECEA');TT=F(bold=True,font_size=16);NO=F(font_size=9,font_color='#595959')
sm=wb.add_worksheet('Summary');de=wb.add_worksheet('Delays');ro=wb.add_worksheet('Rooms');co=wb.add_worksheet('Cost');cc=wb.add_worksheet('Cost Codes');fi=wb.add_worksheet('Fish');da=wb.add_worksheet('Data')
for s in(sm,de,ro,co,cc,fi): s.hide_gridlines(2)
# ---- Data
for c,h in enumerate(['Week ending','Baseline hours','October hours','Actual hours','Baseline workers','October workers','Actual workers','Baseline total','October total','Actual total']): da.write(0,c,h,H)
half={}
for k in(1,2):
    c=0;t=sum(w[k] for w in W)
    for i,w in enumerate(W):
        c+=w[k]
        if c>=t/2: half[k]=i;break
for i,(d,b,o) in enumerate(W):
    r=R0+i
    da.write_datetime(r-1,0,D.datetime(d.year,d.month,d.day),DT);da.write(r-1,1,b,N);da.write(r-1,2,o,N)
    da.write_formula(r-1,4,f'=B{r}/Cost!$B$6',N);da.write_formula(r-1,5,f'=C{r}/Cost!$B$6',N)
    da.write_formula(r-1,7,f'=SUM(B${R0}:B{r})',N);da.write_formula(r-1,8,f'=SUM(C${R0}:C{r})',N)
    if r<=RA:
        da.write_formula(r-1,9,f'=SUM(D${R0}:D{r})',N)
        if d in A: da.write(r-1,3,A[d],N);da.write_formula(r-1,6,f'=D{r}/Cost!$B$6',N)
da.freeze_panes(1,1);da.set_column(0,9,11);da.set_row(0,30)
rg=lambda c,a=R0,z=RN:f"=Data!${c}${a}:${c}${z}"
# ---- Summary
sm.set_column(0,0,31);sm.set_column(1,3,13);sm.set_column(4,20,9.5)
sm.write(0,0,'MDC-2 Manpower: Baseline vs October Plan',TT);sm.set_row(0,26)
for c,h in enumerate(['','Baseline','October plan','Change']): sm.write(1,c,h,HL if c==0 else H)
rows=[('Total hours',f'=SUM({rg("B")[1:]})',f'=SUM({rg("C")[1:]})',N,S),
('Peak workers',f'=MAX({rg("E")[1:]})',f'=MAX({rg("F")[1:]})',N,S),
('Peak week',f'=INDEX({rg("A")[1:]},MATCH(B4,{rg("E")[1:]},0))',f'=INDEX({rg("A")[1:]},MATCH(C4,{rg("F")[1:]},0))',DT,S),
('Half the hours used by',f'=INDEX({rg("A")[1:]},COUNTIF({rg("H")[1:]},"<"&B3/2)+1)',f'=INDEX({rg("A")[1:]},COUNTIF({rg("I")[1:]},"<"&C3/2)+1)',DT,S)]
for ph,a,b in((1,(2027,6,7),(2027,9,3)),(2,(2027,7,19),(2027,10,15)),(3,(2027,8,30),(2027,11,24))): rows.append((f'Substantial Completion PH{ph}',D.datetime(*a),D.datetime(*b),DT,S))
SD=F(num_format='+0" days";-0" days"',bold=True,border=1,border_color=GR,align='center')
for i,(l,a,b,fm,_) in enumerate(rows):
    r=2+i;sm.write(r,0,l,TB)
    for c,v in((1,a),(2,b)): (sm.write_formula if isinstance(v,str) else sm.write_datetime)(r,c,v,fm)
    sm.write_formula(r,3,f'=ROUND(C{r+1},0)-ROUND(B{r+1},0)',S if fm is N else SD)
for c,h in enumerate(['As of 12/6/26','Baseline','October plan','Actual']): sm.write(10,c,h,HL if c==0 else H)
sm.write(11,0,'Hours used',TB);sm.write_formula(11,1,f'=Data!H{RA}',N);sm.write_formula(11,2,f'=Data!I{RA}',N);sm.write_formula(11,3,f'=Data!J{RA}',NB)
sm.write(12,0,'Hours left',TB);sm.write_formula(12,1,'=B3-D12',N);sm.write_formula(12,2,'=C3-D12',N);sm.write(12,3,'',T)
sm.write(13,0,'Hours used 10/12 to 12/6',TB)
RS=R0+[w[0] for w in W].index(D.date(2026,10,18))
for c,k,fm in((1,'B',N),(2,'C',N),(3,'D',NB)): sm.write_formula(13,c,f'=SUM(Data!{k}{RS}:{k}{RA})',fm)
sm.write(14,0,'Average workers needed to finish',TB)
nb=sum(1 for w in W if w[0]>last and w[1]>0);no=sum(1 for w in W if w[0]>last and w[2]>0)
sm.write_formula(14,1,f'=B13/COUNTIF(Data!B{RA+1}:B{RN},">0")/Cost!B6',N);sm.write_formula(14,2,f'=C13/COUNTIF(Data!C{RA+1}:C{RN},">0")/Cost!B6',N);sm.write(14,3,'',T)
def img(s,cell,n,w):
    from PIL import Image
    W_=Image.open(VZ.V+n+'.png').size[0];s.insert_image(cell,VZ.V+n+'.png',{'x_scale':w/W_*200/96,'y_scale':w/W_*200/96,'object_position':1})
VZ.manpower(W,A,{k:W[half[k]][0] for k in half});VZ.hours(W,A)
img(sm,'F2','manpower',900);img(sm,'F25','hours',900)
MF=F(num_format='mmm yy',border=1,border_color=GR,align='center');hd=lambda k:W[half[k]][0]
# ---- Delays
de.set_column(0,0,42);de.set_column(1,3,12);de.set_column(4,4,26);de.set_column(5,5,24)
de.write(0,0,'Holder February vs October',TT);de.set_row(0,26)
for c,h in enumerate(['Item','February','October','Days moved','Delay by']): de.write(1,c,h,HL if c==0 else H)
X=[('Building pad ready','2026-02-25','2026-04-20'),('Precast start','2026-04-02','2026-06-17'),('Precast erection finish','2026-08-07','2026-12-09'),('Permanent roof finish','2026-08-27','2027-01-06'),('Underground fuel tank finish','2026-09-25','2027-01-28'),('Last slab pour','2026-10-22','2027-03-25'),('Electrical room rough-in start','2026-06-04','2026-10-07'),('Electrical room rough-in finish','2026-11-18','2027-02-19'),('Gen 315 first epoxy coat','2026-08-31','2026-11-09'),('Gen 315 engine set','2026-09-22','2026-11-20'),('First GIS set','2026-12-29','2026-10-27'),('First electrical skid set','2026-10-09','2026-12-31'),('Energization start','2027-01-14','2027-03-10'),('Level 3 commissioning start PH1','2027-01-14','2027-05-11'),('Substantial Completion PH1','2027-06-07','2027-09-03'),('Substantial Completion PH2','2027-07-19','2027-10-15'),('Substantial Completion PH3','2027-08-30','2027-11-24')]
p=D.datetime.fromisoformat;CT=F(border=1,border_color=GR,align='center')
PT={k:'WBO' for k in('Building pad ready','Precast start','Precast erection finish','Permanent roof finish','Underground fuel tank finish','Last slab pour','Gen 315 first epoxy coat','Gen 315 engine set')};PT.update({'First GIS set':'None, moved earlier','Electrical room rough-in start':'WBO (overhead trades)','Electrical room rough-in finish':'WBO (overhead trades)','First electrical skid set':'WBO (room finishes)','Energization start':'WBO (utility power)'})
for i,(l,a,b) in enumerate(X): de.write(2+i,0,l,T);de.write_datetime(2+i,1,p(a),DT);de.write_datetime(2+i,2,p(b),DT);de.write_formula(2+i,3,f'=C{i+3}-B{i+3}',S);de.write(2+i,4,PT.get(l,'TBD'),CT)
e=2+len(X)
VZ.delays(X);img(de,'G2','delays',800)
r=e+1
for c,h in enumerate(['Commissioning start to completion, days','February','October','Change']): de.write(r,c,h,HL if c==0 else H)
for i,(a,b,c,d) in enumerate((('2027-01-14','2027-06-07','2027-05-11','2027-09-03'),('2027-03-18','2027-07-19','2027-06-23','2027-10-15'),('2027-04-12','2027-08-30','2027-08-06','2027-11-24'))):
    q=r+1+i;de.write(q,0,f'PH{i+1}',T);z=lambda s:'DATE(%d,%d,%d)'%(p(s).year,p(s).month,p(s).day)
    de.write_formula(q,1,f'={z(b)}-{z(a)}',N);de.write_formula(q,2,f'={z(d)}-{z(c)}',N);de.write_formula(q,3,f'=C{q+1}-B{q+1}',S)
r=28
de.write(r-1,0,'Who Held Us Up',F(bold=True,font_size=13))
for c,h in enumerate(['Delay','Start','Finish','Calendar days','Delay by','Source']): de.write(r,c,h,HL if c==0 else H)
HU=[('Snow days','2026-01-26','2026-02-02','Weather','Holder schedule'),('Snow days','2026-02-23','2026-03-02','Weather','Holder schedule'),('MDC-1 precast finishing late','2026-06-02','2026-06-16','WBO','Holder schedule'),('Deep telecom, NW corner','2026-07-22','2026-08-05','JER scope, cause TBD','Holder schedule'),
('Layout control points not issued','2026-09-10','2026-09-14','WBO','Raheel reports'),('Rooftop scaffolding','2026-09-16','2026-10-16','Holder','Raheel reports, log'),('House power trench, plumbing inspection','2026-09-30','2026-10-05','WBO (Bowers)','Jonathan reports'),('North ER rooms, paint then studs','2026-10-09','2026-10-16','WBO (paint, drywall)','Foreman log'),('South ER rooms, prefab hangers','2026-10-09','2026-10-16','JER','Foreman log'),
('Barricades, pours 28 and 29','2026-10-30','2026-11-17','Holder','David reports'),('Rooftop ramps','2026-11-30','2026-12-15','WBO','Raheel reports'),('Road closures, no deliveries','2026-12-01','2026-12-03','WBO (site access)','David, Dashawn reports'),('Pour 32 leave-out, still open','2026-12-09','2026-12-21','Holder','David reports'),('Section F ceiling not finished','2026-12-11','2026-12-16','WBO','Dashawn reports')]
for i,(l,a,b,w_,src_) in enumerate(HU):
    q=r+1+i;de.write(q,0,l,T);de.write_datetime(q,1,p(a),DT);de.write_datetime(q,2,p(b),DT);de.write_formula(q,3,f'=C{q+1}-B{q+1}+1',N);de.write(q,4,w_,CT);de.write(q,5,src_,CT)
de.write(r+len(HU)+1,0,'WBO: work by others. TBD: needs Fish. These overlap and mostly held one area, so do not add them up.',NO)
# ---- Rooms
rs=[[(k[0],v) for k,v in sorted(S_.items(),key=lambda x:x[1]) if k!=('Gen','314')] for S_ in(SF,SO)]
assert len(rs[0])==len(rs[1])==66
for j,(h1,h2) in enumerate((('February room type','February start'),('October room type','October start'))):
    da.write(0,11+2*j,h1,H);da.write(0,12+2*j,h2,H)
    for i,(t_,v) in enumerate(rs[j]): da.write(1+i,11+2*j,t_,T);da.write_datetime(1+i,12+2*j,D.datetime(v.year,v.month,v.day),DT)
da.set_column(11,14,13)
Q=('Data!$M$2:$M$67','Data!$O$2:$O$67');Y=None
ro.set_column(0,0,34);ro.set_column(1,3,13);ro.set_column(4,4,3)
ro.write(0,0,'Room Starts: February vs October',TT);ro.set_row(0,26)
for c,h in enumerate(['66 rooms','February','October plan']): ro.write(1,c,h,HL if c==0 else H)
wkm=[max(__import__('collections').Counter(v-D.timedelta(v.weekday()) for _,v in x).values()) for x in rs]
W1=F(num_format='0',border=1,border_color=GR,align='center')
for i,(l,fx) in enumerate((('Start before 10/1/26',lambda j:f'=COUNTIF({Q[j]},"<"&DATE(2026,10,1))'),('Start October to December',lambda j:f'=COUNTIFS({Q[j]},">="&DATE(2026,10,1),{Q[j]},"<"&DATE(2027,1,1))'),('Most starting in one week',lambda j:wkm[j]),('Weeks from first to last start',lambda j:f'=(MAX({Q[j]})-MIN({Q[j]}))/7'))):
    ro.write(2+i,0,l,TB)
    for j in(0,1): ro.write(2+i,1+j,fx(j),W1)
for c,h in enumerate(['First room to start','February','October plan','Days moved']): ro.write(7,c,h,HL if c==0 else H)
for i,(l,t_) in enumerate((('Electrical rooms (24)','ER'),('MV and HV rooms (15)','MV/HV'),('Generator rooms (27)','Gen'))):
    ro.write(8+i,0,l,T)
    for j in(0,1):
        a=[k for k,(q,_) in enumerate(rs[j]) if q==t_][0]+2; ro.write_formula(8+i,1+j,f"=Data!{'MO'[j]}{a}",DT)
    ro.write_formula(8+i,3,f'=C{9+i}-B{9+i}',S)
for c,h in enumerate(['Engines set together in October','February first','February last','October plan']): ro.write(12,c,h,HL if c==0 else H)
for i,(l,a,b,c_) in enumerate((('Gen 315 to 318 (4 engines)','2026-09-22','2026-10-20','2026-11-20'),('Gen 319 to 324 (6 engines)','2026-10-27','2027-01-05','2026-12-30'),('Gen 325 to 328 (4 engines)','2026-12-18','2027-02-26','2027-02-17'))):
    ro.write(13+i,0,l,T)
    for c,v in enumerate((a,b,c_)): ro.write_datetime(13+i,1+c,p(v),DT)
ro.write(17,0,'Gen 314 left out. It is not listed by that number in October.',NO)
VZ.rooms(rs);img(ro,'F2','rooms',860)
# ---- Cost
co.set_column(0,0,44);co.set_column(1,1,16);co.set_column(2,2,3);co.set_column(3,3,44);co.set_column(4,4,16)
co.write(0,0,'Cost',TT);co.set_row(0,26);co.write(1,0,'Yellow cells can be changed',NO)
co.write(2,0,'Inputs',HL);co.write(2,1,'',H)
for i,(l,v,fm) in enumerate((('Rate per hour',124,INU),('Extra people',45,IN),('Hours per worker per week',50,IN))): co.write(3+i,0,l,T);co.write(3+i,1,v,fm)
co.write(6,0,'Days pushed (PH3 completion)',T);co.write_formula(6,1,f"=Delays!D{e}",N)
co.write(7,0,'Current hours per week (last 8 weeks)',T);co.write_formula(7,1,f'=AVERAGE(Data!D{RA-7}:D{RA})',N)
co.write(9,0,'Holding the crew through the delay',HL);co.write(9,1,'',H)
for i,(l,g,fm) in enumerate((('Hours per week with extra people','=B8+B5*B6',N),('Weeks pushed','=B7/7',F(num_format='0.0',border=1,border_color=GR,align='center')),('Hours','=B11*B12',N),('Cost','=B13*B4',USB))): co.write(10+i,0,l,TB if l=='Cost' else T);co.write_formula(10+i,1,g,fm)
co.write(2,3,'October hours over baseline',HL);co.write(2,4,'',H)
for i,(l,g,fm) in enumerate((('Baseline','=Summary!B3',N),('October','=Summary!C3',N),('Extra hours','=E5-E4',N),('Cost','=E6*B4',USB))): co.write(3+i,3,l,TB if l=='Cost' else T);co.write_formula(3+i,4,g,fm)
co.write(15,0,'These are two ways to price the same delay. Do not add them together.',F(bold=True))
# ---- Cost codes
B=[r for r in list(openpyxl.load_workbook(glob.glob(P+'mdc2_more/*budget*')[0],read_only=True,data_only=True)['hours2'].iter_rows(min_row=2,values_only=True)) if r[0]]
AC=[r for r in rd('mdc2_pbi/*cost_code*')[1:] if r[0] and r[1] is not None and 'Applied' not in str(r[0])]
cl=lambda s:re.sub(r'_x000D_',' ',' '.join(str(s).split()))
nm=lambda s:re.sub(r'\s+1 L$','',re.sub(r'^[\d.]+\s*(?:\.\s*)*(?:[A-Z0-9]+\.\s*)?','',cl(s))).strip()
key=lambda s:re.sub(r'[^A-Z0-9]','',nm(s).upper())
al={'MEDIUMVOLTAGEFEEDERS':'MV','MEDIUMVOLTAGECONDUITWIRE':'MV','LOWVOLTAGECONDUITWIRE':'LV','FOREMANTIME':'FOREMAN'}
def bk(s):
    k=key(s)
    return 'MV' if k.startswith('MEDIUMVOLTAGECONDUIT') else 'LV' if k.startswith('LOWVOLTAGECONDUIT') else al.get(k,k)
ak=lambda s: al.get(key(s),bk(s))
bd=defaultdict(float);ud=defaultdict(float);lbl={}
for r in B:
    if '360.1' in cl(r[1]) and 'DOOR SEC' in cl(r[1]): assert f(r[2])==25489;continue
    k=bk(r[1]);bd[k]+=f(r[2]);lbl.setdefault(k,nm(r[1]))
for r in AC: k=ak(r[0]);ud[k]+=f(r[1]);lbl.setdefault(k,nm(r[0]))
assert round(sum(bd.values()))==611127 and round(sum(ud.values()))==96176
nice={'MV':'Medium voltage conduit and wire','LV':'Low voltage conduit and wire'}
def pretty(k):
    s=nice.get(k) or lbl[k].title()
    for a,b in(('Qaqc','QAQC'),('Pvc','PVC'),('Sod','SOD'),('Sog','SOG'),('Mc ','MC '),('Jw','JW'),('Ri ','RI '),('480V','480V'),('Ecp','ECP'),('Osha','OSHA'),('Elec Equip - Refer To Epap','Electrical equipment'),('Das','DAS'),('Wifi','WiFi'),('Ri -','RI -'),('Distr ','Distribution '),('Sys ','System '),('& Above',''),('#1','1'),('#2','2')): s=s.replace(a,b)
    return s
both=sorted([k for k in ud if k in bd],key=lambda k:-ud[k]/bd[k]);nob=[k for k in ud if k not in bd];uns=[k for k in bd if k not in ud]
print('no budget:',[(lbl[k],ud[k]) for k in nob]);print('not started',len(uns),sum(bd[k] for k in uns))
cc.set_column(0,0,46);cc.set_column(1,3,13);cc.write(0,0,'Hours by Cost Code',TT);cc.set_row(0,26)
for c,h in enumerate(['Code','Budget','Used','% used']): cc.write(1,c,h,HL if c==0 else H)
r=2
for k in both:
    cc.write(r,0,pretty(k),T);cc.write(r,1,bd[k],N);cc.write(r,2,ud[k],N);cc.write_formula(r,3,f'=C{r+1}/B{r+1}',PC);r+=1
cc.write(r,0,f'Codes with no hours yet ({len(uns)})',T);cc.write(r,1,sum(bd[k] for k in uns),N);cc.write(r,2,0,N);cc.write_formula(r,3,f'=C{r+1}/B{r+1}',PC);r+=1
cc.write(r,0,'Used, no budget line (mostly general conditions)',T);cc.write(r,1,'',T);cc.write(r,2,sum(ud[k] for k in nob),N);cc.write(r,3,'',T);r+=1
cc.write(r,0,'Total',TB);cc.write_formula(r,1,f'=SUM(B3:B{r})',NB);cc.write_formula(r,2,f'=SUM(C3:C{r})',NB);cc.write(r,3,'',T)
cc.conditional_format(2,3,r-2,3,{'type':'cell','criteria':'>','value':1,'format':wb.add_format({'bold':True,'font_color':'#B42318','bg_color':'#FDECEA'})})
cc.write(r+1,0,'Budgets are approximate. Door Security left out, budget not confirmed.',NO);cc.freeze_panes(2,0)
top=sorted(both,key=lambda k:-bd[k])[:12];VZ.codes([(pretty(k),bd[k],ud[k]) for k in top]);img(cc,'F2','codes',780)
# ---- Fish
fi.set_column(0,0,36);fi.set_column(1,1,13);fi.set_column(2,2,44);fi.set_column(3,3,15);fi.set_column(4,4,28)
fi.write(0,0,'Questions for Fish',TT);fi.set_row(0,26);fi.write(1,0,'Fill in dates. Correct Held up by where wrong.',NO)
for c,h in enumerate(['Item','October date','What we know','Actual or new date','Held up by']): fi.write(2,c,h,HL if c in(0,2,4) else H)
HB={'Gen 315 to 318 first epoxy coat':'WBO','Gen 315 to 318 engines set':'WBO, epoxy','ERR 201 first coat paint':'WBO, painters','ER 207 first coat paint':'WBO, painters','ER 206 first coat paint':'WBO, painters','ERR 201, 206, 207 studs moved':'WBO, drywall','Precast erection finish':'WBO','Permanent roof finish':'WBO, roofers','Underground fuel tank finish':'WBO','MDC-1 precast delay':'WBO','First electrical skid set':'WBO, room finishes','Deep telecom delay, NW corner':'JER scope, cause TBD'}
for i,(l,d,k) in enumerate((('EXAMPLE: Room 100 paint','2026-10-01','Example row, delete'),('Gen 315 to 318 first epoxy coat','2026-11-09','Robert: not started'),('Gen 315 to 318 engines set','2026-11-20','Robert: now January 5'),('Gen 319 to 324 engines set','2026-12-30',''),('Gen 325 to 328 engines set','2027-02-17',''),('ERR 201 first coat paint','2026-10-26','Our crew was waiting on painters 10/9'),('ER 207 first coat paint','2026-11-02','Our crew was waiting on painters 10/9'),('ER 206 first coat paint','2026-11-09','Our crew was waiting on painters 10/9'),('ERR 201, 206, 207 studs moved',None,'Our crew was waiting on drywall 10/16'),('Precast erection finish','2026-12-09','Holder milestone says 9/25, erection rows run to 12/9'),('Permanent roof finish','2027-01-06','Rooftop conduit waited on roofers 10/9 and 10/16'),('Underground fuel tank finish','2027-01-28',''),('HV 105 GIS set','2026-11-24','GIS due on site by 10/27. Our log had it due 12/11'),('First electrical skid set','2026-12-31','Skids due 12/11, room finishes run to 12/30'),('MDC-1 precast delay','2026-06-16','Holder logged 10 work days'),('Deep telecom delay, NW corner','2026-08-05','Holder logged 11 work days. What caused it?'))):
    r=3+i;ex=i==0;t=F(border=1,border_color=GR,italic=True,font_color='#8C8C8C') if ex else T
    fi.write(r,0,l,t)
    if d: fi.write_datetime(r,1,p(d),DT)
    else: fi.write(r,1,'',T)
    fi.write(r,2,k,t);fi.write(r,3,'' if not ex else D.datetime(2026,10,8),IND);fi.write(r,4,HB.get(l,'TBD') if not ex else 'WBO, painters',INB);fi.set_row(r,20)
for s in(sm,de,ro,co,cc,fi,da): s.set_landscape();s.fit_to_pages(1,0 if s is da else 1);s.set_paper(1 if s is not sm else 17);s.set_margins(.4,.4,.4,.4)
wb.close();print('half',hd(1),hd(2),'rows',n,RA)
