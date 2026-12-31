import sys;sys.path.insert(0,'/tmp/claude-0/s/872804745886/scratchpad/repair')
from roomstarts import SF,SO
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
for c,h in enumerate(['Week ending','Baseline hours','October hours','Actual hours','Baseline workers','October workers','Actual workers','Baseline total','October total','Actual total','Baseline curve','October curve','Baseline halfway','October halfway']): da.write(0,c,h,H)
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
    a,z=max(R0,r-2),min(RN,r+2)
    da.write_formula(r-1,10,f'=AVERAGE(E{a}:E{z})',N);da.write_formula(r-1,11,f'=AVERAGE(F{a}:F{z})',N)
da.write(R0-1+half[1],12,640,N);da.write(R0-1+half[2],13,640,N)
da.freeze_panes(1,1);da.set_column(0,13,11);da.set_row(0,30)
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
fnt={'name':'Arial','size':9,'color':'#595959'};tf={'name':'Arial','size':13,'bold':True,'color':INK}
xax={'num_format':'mmm yy','text_axis':True,'interval_unit':9,'interval_tick':9,'num_font':fnt,'line':{'color':'#BFBFBF'},'major_tick_mark':'none'}
yax=lambda **k:{'num_font':fnt,'major_gridlines':{'visible':True,'line':{'color':'#EDEDED','width':.75}},'line':{'none':True},**k}
def frame(c,t,w,h,leg='top'):
    c.set_title({'name':t,'name_font':tf,'overlay':False,'layout':{'x':.015,'y':.02}});c.set_size({'width':w,'height':h});c.set_chartarea({'border':{'color':'#E3E3E3'},'fill':{'color':'#FFFFFF'}});c.set_plotarea({'fill':{'none':True}})
    c.set_legend({'none':True} if leg is None else {'position':leg,'font':{'name':'Arial','size':10,'color':INK},'delete_series':leg_del})
leg_del=[]
# chart 1
c1=wb.add_chart({'type':'column'})
for nm,col,k in(('Baseline','E',BL),('October plan','F',OR)): c1.add_series({'name':nm,'categories':rg('A'),'values':rg(col),'fill':{'color':k,'transparency':62},'border':{'color':'#FFFFFF','width':.25},'gap':3,'overlap':100})
l1=wb.add_chart({'type':'line'})
for nm,col,k in(('Baseline curve','K',BL),('October curve','L',OR)): l1.add_series({'name':nm,'categories':rg('A'),'values':rg(col),'line':{'color':k,'width':2.25},'smooth':True})
l1.add_series({'name':'Actual through 12/6/26','categories':rg('A'),'values':rg('G'),'line':{'color':INK,'width':2.75},'smooth':False})
def lab(col,txt,k,i,pos): 
    l1.add_series({'name':txt,'categories':rg('A'),'values':rg(col),'line':{'none':True},'marker':{'type':'none'},'y_error_bars':{'type':'percentage','value':100,'direction':'minus','end_style':0,'line':{'color':k,'width':1.5,'dash_type':'dash'}},
     'data_labels':{'custom':[({'value':txt} if j==i else {'delete':True}) for j in range(n)],'value':True,'position':pos,'font':{'name':'Arial','size':9,'bold':True,'color':INK}}})
hd=lambda k:W[half[k]][0]; fd=lambda d:f'{d.month}/{d.day}/{d:%y}'
lab('M',f'Halfway {fd(hd(1))}',BL,half[1],'left');lab('N',f'Halfway {fd(hd(2))}',OR,half[2],'right')
c1.combine(l1);leg_del=[2,3,5,6];c1.set_x_axis(xax);c1.set_y_axis(yax(min=0,max=700,major_unit=100,num_format='#,##0'))
frame(c1,'Workers per week',900,400);sm.insert_chart('F2',c1,{'x_offset':12})
# chart 2 & 3
c2=wb.add_chart({'type':'line'});leg_del=[]
for nm,col,k,w_ in(('Baseline','H',BL,2.5),('October plan','I',OR,2.5),('Actual through 12/6/26','J',INK,3)):
    i=(RA-R0) if col=='J' else n-1
    c2.add_series({'name':nm,'categories':rg('A'),'values':rg(col),'line':{'color':k,'width':w_},'smooth':False,'data_labels':{'value':True,'position':'above','num_format':'#,##0','font':{'name':'Arial','size':9,'bold':True,'color':INK},'custom':[({} if j==i else {'delete':True}) for j in range(n)]}})
c2.set_x_axis(xax);c2.set_y_axis(yax(min=0,max=900000,major_unit=150000,num_format='#,##0,"k"'));frame(c2,'Running total hours',690,330);sm.insert_chart('A24',c2,{'y_offset':4})
mon=[]; 
for w in W:
    k=(w[0].year,w[0].month)
    if k not in mon and k>=(2026,6): mon.append(k)
da.write(0,15,'Month',H);da.write(0,16,'October vs baseline, workers',H);da.set_column(16,16,16);MF=F(num_format='mmm yy',border=1,border_color=GR,align='center')
for i,(y,m) in enumerate(mon):
    da.write_datetime(1+i,15,D.datetime(y,m,1),MF);e=f'DATE(YEAR(P{i+2}),MONTH(P{i+2})+1,1)'
    q=lambda c:f'SUMIFS({c}${R0}:{c}${RN},A${R0}:A${RN},">="&P{i+2},A${R0}:A${RN},"<"&{e})'
    da.write_formula(1+i,16,f'=({q("F")}-{q("E")})/COUNTIFS(A${R0}:A${RN},">="&P{i+2},A${R0}:A${RN},"<"&{e})',F(num_format='+#,##0;-#,##0;0',border=1,border_color=GR,align='center'))
c3=wb.add_chart({'type':'column'});m=len(mon)
c3.add_series({'name':'October vs baseline','categories':f'=Data!$P$2:$P${m+1}','values':f'=Data!$Q$2:$Q${m+1}','fill':{'color':OR},'points':[{'fill':{'color':BL if k<(2026,12) else OR}} for k in mon],'gap':35,'data_labels':{'value':True,'num_format':'+#,##0;-#,##0;0','font':{'name':'Arial','size':9,'color':INK}}})
c3.set_x_axis({'text_axis':True,'num_format':'mmm yy','num_font':{**fnt,'rotation':-45},'label_position':'low','line':{'color':'#8C8C8C'},'major_tick_mark':'none'});c3.set_y_axis(yax(visible=False,major_gridlines={'visible':False}));frame(c3,'Workers needed: October plan vs baseline, average week',735,330,None);sm.insert_chart('H24',c3,{'x_offset':14,'y_offset':4})
# ---- Delays
de.set_column(0,0,42);de.set_column(1,3,12);de.set_column(4,4,3)
de.write(0,0,'Holder February vs October',TT);de.set_row(0,26)
for c,h in enumerate(['Item','February','October','Days moved']): de.write(1,c,h,HL if c==0 else H)
X=[('Building pad ready','2026-02-25','2026-04-20'),('Precast start','2026-04-02','2026-06-17'),('Precast finish','2026-08-07','2026-12-09'),('Permanent roof finish','2026-08-27','2027-01-06'),('Underground fuel tank finish','2026-09-25','2027-01-28'),('Last slab pour','2026-10-22','2027-03-25'),('ER and MV overhead rough-in start','2026-06-04','2026-10-12'),('ER and MV overhead rough-in finish','2026-11-18','2027-02-19'),('Gen 315 floor epoxy done','2026-08-31','2026-12-16'),('Gen 315 engine set','2026-09-22','2026-11-20'),('First GIS set','2026-12-29','2026-10-27'),('First electrical skid set','2026-10-09','2026-12-31'),('Energization start','2027-01-14','2027-03-10'),('Level 3 commissioning start PH1','2027-01-14','2027-05-11'),('Substantial Completion PH1','2027-06-07','2027-09-03'),('Substantial Completion PH2','2027-07-19','2027-10-15'),('Substantial Completion PH3','2027-08-30','2027-11-24')]
p=D.datetime.fromisoformat
for i,(l,a,b) in enumerate(X): de.write(2+i,0,l,T);de.write_datetime(2+i,1,p(a),DT);de.write_datetime(2+i,2,p(b),DT);de.write_formula(2+i,3,f'=C{i+3}-B{i+3}',S)
e=2+len(X)
c4=wb.add_chart({'type':'bar'});c4.add_series({'name':'Days moved','categories':f'=Delays!$A$3:$A${e}','values':f'=Delays!$D$3:$D${e}','fill':{'color':OR},'points':[{'fill':{'color':BL if b<a else OR}} for l,a,b in X],'gap':35,'data_labels':{'value':True,'num_format':'+0;-0','font':{'name':'Arial','size':9,'color':INK}}})
c4.set_y_axis({'reverse':True,'num_font':{**fnt,'color':INK},'label_position':'low','line':{'color':'#8C8C8C'},'major_tick_mark':'none'});c4.set_x_axis({'visible':False,'major_gridlines':{'visible':False}});frame(c4,'Days moved',760,470,None);de.insert_chart('F2',c4)
r=e+1
for c,h in enumerate(['Commissioning start to completion, days','February','October','Change']): de.write(r,c,h,HL if c==0 else H)
for i,(a,b,c,d) in enumerate((('2027-01-14','2027-06-07','2027-05-11','2027-09-03'),('2027-03-18','2027-07-19','2027-06-23','2027-10-15'),('2027-04-12','2027-08-30','2027-08-06','2027-11-24'))):
    q=r+1+i;de.write(q,0,f'PH{i+1}',T);z=lambda s:'DATE(%d,%d,%d)'%(p(s).year,p(s).month,p(s).day)
    de.write_formula(q,1,f'={z(b)}-{z(a)}',N);de.write_formula(q,2,f'={z(d)}-{z(c)}',N);de.write_formula(q,3,f'=C{q+1}-B{q+1}',S)
r+=5
for c,h in enumerate(["Delays logged in Holder's schedule",'Start','Finish','Work days']): de.write(r,c,h,HL if c==0 else H)
for i,(l,a,b,d) in enumerate((('Snow days','2026-01-26','2026-02-02',6),('Snow days','2026-02-23','2026-03-02',6),('MDC-1 precast erection finish','2026-06-02','2026-06-16',10),('Deep telecom install, NW corner','2026-07-22','2026-08-05',11))): de.write(r+1+i,0,l,T);de.write_datetime(r+1+i,1,p(a),DT);de.write_datetime(r+1+i,2,p(b),DT);de.write(r+1+i,3,d,N)
# ---- Rooms
rs=[[(k[0],v) for k,v in sorted(S_.items(),key=lambda x:x[1]) if k!=('Gen','314')] for S_ in(SF,SO)]
assert len(rs[0])==len(rs[1])==66
for j,(h1,h2) in enumerate((('February room type','February start'),('October room type','October start'))):
    da.write(0,22+2*j,h1,H);da.write(0,23+2*j,h2,H)
    for i,(t_,v) in enumerate(rs[j]): da.write(1+i,22+2*j,t_,T);da.write_datetime(1+i,23+2*j,D.datetime(v.year,v.month,v.day),DT)
da.set_column(22,25,13)
Q=('Data!$X$2:$X$67','Data!$Z$2:$Z$67');Y=('Data!$W$2:$W$67','Data!$Y$2:$Y$67')
ro.set_column(0,0,34);ro.set_column(1,3,13);ro.set_column(4,4,3)
ro.write(0,0,'Our Room Starts: Spread Out in February, Stacked in October',TT);ro.set_row(0,26)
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
        a=[k for k,(q,_) in enumerate(rs[j]) if q==t_][0]+2; ro.write_formula(8+i,1+j,f"=Data!{'XZ'[j]}{a}",DT)
    ro.write_formula(8+i,3,f'=C{9+i}-B{9+i}',S)
for c,h in enumerate(['Engines set together in October','February first','February last','October plan']): ro.write(12,c,h,HL if c==0 else H)
for i,(l,a,b,c_) in enumerate((('Gen 315 to 318 (4 engines)','2026-09-22','2026-10-20','2026-11-20'),('Gen 319 to 324 (6 engines)','2026-10-27','2027-01-05','2026-12-30'),('Gen 325 to 328 (4 engines)','2026-12-18','2027-02-26','2027-02-17'))):
    ro.write(13+i,0,l,T)
    for c,v in enumerate((a,b,c_)): ro.write_datetime(13+i,1+c,p(v),DT)
ro.write(17,0,'Gen 314 left out. It is not listed by that number in October.',NO)
rm=[(2026,k) for k in range(6,13)]+[(2027,1),(2027,2)];da.write(0,27,'Month',H);da.write(0,28,'February rooms starting',H);da.write(0,29,'October rooms starting',H)
for i,(y,m_) in enumerate(rm):
    da.write_datetime(1+i,27,D.datetime(y,m_,1),MF)
    for j in(0,1): da.write_formula(1+i,28+j,f"=COUNTIFS({Q[j]},\">=\"&AB{i+2},{Q[j]},\"<\"&DATE(YEAR(AB{i+2}),MONTH(AB{i+2})+1,1))",N)
da.set_column(27,29,12)
c6=wb.add_chart({'type':'column'});leg_del=[]
for nm_,col,k in(('February','AC',BL),('October plan','AD',OR)):
    c6.add_series({'name':nm_,'categories':'=Data!$AB$2:$AB$10','values':f'=Data!${col}$2:${col}$10','fill':{'color':k,'transparency':20},'gap':45,'overlap':-5,'data_labels':{'value':True,'num_format':'#,##0;;','font':{'name':'Arial','size':9,'color':INK}}})
c6.set_x_axis({'text_axis':True,'num_format':'mmm yy','num_font':fnt,'line':{'color':'#BFBFBF'},'major_tick_mark':'none'});c6.set_y_axis(yax(min=0,max=25,major_unit=5));frame(c6,'Rooms starting each month',700,360);ro.insert_chart('F2',c6)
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
top=sorted(both,key=lambda k:-bd[k])[:12];cr=1
da.write(0,18,'Top budget codes',H);da.write(0,19,'Budget',H);da.write(0,20,'Used',H);da.set_column(18,18,34)
for i,k in enumerate(top): da.write(1+i,18,pretty(k),T);da.write(1+i,19,bd[k],N);da.write(1+i,20,ud[k],N)
c5=wb.add_chart({'type':'bar'})
c5.add_series({'name':'Budget','categories':'=Data!$S$2:$S$13','values':'=Data!$T$2:$T$13','fill':{'color':BL,'transparency':62},'gap':40,'overlap':100})
c5.add_series({'name':'Used','categories':'=Data!$S$2:$S$13','values':'=Data!$U$2:$U$13','fill':{'color':OR},'data_labels':{'value':True,'num_format':'#,##0','font':{'name':'Arial','size':9,'color':INK}}})
c5.set_y_axis({'reverse':True,'num_font':{**fnt,'color':INK},'line':{'color':'#8C8C8C'},'major_tick_mark':'none'});c5.set_x_axis({'num_font':fnt,'num_format':'#,##0','major_gridlines':{'visible':True,'line':{'color':'#EDEDED'}},'line':{'none':True}});frame(c5,'Budget vs used, 12 largest active codes',720,460);cc.insert_chart('F2',c5)
# ---- Fish
fi.set_column(0,0,36);fi.set_column(1,1,13);fi.set_column(2,2,44);fi.set_column(3,3,15);fi.set_column(4,4,28)
fi.write(0,0,'Questions for Fish',TT);fi.set_row(0,26);fi.write(1,0,'Fill in yellow',NO)
for c,h in enumerate(['Item','October date','What we know','Actual or new date','Held up by']): fi.write(2,c,h,HL if c in(0,2,4) else H)
for i,(l,d,k) in enumerate((('EXAMPLE: Room 100 paint','2026-10-01','Example row, delete'),('Gen 315 to 318 floor epoxy done','2026-12-16','Robert: not started'),('Gen 315 to 318 engines set','2026-11-20','Robert: now January 5'),('Gen 319 to 324 engines set','2026-12-30',''),('Gen 325 to 328 engines set','2027-02-17',''),('ERR 201 first coat paint','2026-10-26','Our crew was waiting on painters 10/9'),('ER 207 first coat paint','2026-11-02','Our crew was waiting on painters 10/9'),('ER 206 first coat paint','2026-11-09','Our crew was waiting on painters 10/9'),('ERR 201, 206, 207 studs moved',None,'Our crew was waiting on drywall 10/16'),('Precast finish','2026-12-09',''),('Permanent roof finish','2027-01-06','Rooftop conduit waited on roofers 10/9 and 10/16'),('Underground fuel tank finish','2027-01-28',''),('HV 105 GIS set','2026-11-24','Our log had it due 12/11'),('First electrical skid set','2026-12-31',''),('MDC-1 precast delay','2026-06-16','Holder logged 10 work days'),('Deep telecom delay, NW corner','2026-08-05','Holder logged 11 work days. Ours or theirs?'))):
    r=3+i;ex=i==0;t=F(border=1,border_color=GR,italic=True,font_color='#8C8C8C') if ex else T
    fi.write(r,0,l,t)
    if d: fi.write_datetime(r,1,p(d),DT)
    else: fi.write(r,1,'',T)
    fi.write(r,2,k,t);fi.write(r,3,'' if not ex else D.datetime(2026,10,8),IND);fi.write(r,4,'' if not ex else 'Painter, short crew',INB);fi.set_row(r,20)
for s in(sm,de,ro,co,cc,fi,da): s.set_landscape();s.fit_to_pages(1,0 if s is da else 1);s.set_paper(1 if s is not sm else 17);s.set_margins(.4,.4,.4,.4)
wb.close();print('half',hd(1),hd(2),'rows',n,RA)
