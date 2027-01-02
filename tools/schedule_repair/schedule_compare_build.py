import json,re,sys,datetime as D,glob,openpyxl
from openpyxl.styles import Font,PatternFill,Alignment,Border,Side
from openpyxl.worksheet.table import Table,TableStyleInfo
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.chart import BarChart,LineChart,Reference
from openpyxl.utils import get_column_letter as L
S='/tmp/claude-0/s/872804745886/scratchpad/';OUT=S+(sys.argv[2] if len(sys.argv)>2 else 'pbi/Schedule_Compare.xlsx')
CAP=6500;WK=int(sys.argv[1]) if len(sys.argv)>1 else 30000;ACT=160
SETS=['Baseline','Progress','Prior Update']
F=lambda **k:Font(name='Arial',size=k.pop('size',10),**k);NAVY='1F3864';HF=PatternFill('solid',fgColor=NAVY);INP=PatternFill('solid',fgColor='FFF2CC')
FIX=[(r'\bWal s\b','Walls'),(r'\bWall s\b','Walls'),(r'Pipin g','Piping'),(r'Fin ish','Finish'),(r'Inspectio ns','Inspections'),(r'Testin g','Testing'),(r'Suports','Supports'),(r'Leavout','Leave-out'),(r'Fib er','Fiber'),(r'Build in g|Buildin g|Buil ding','Building'),(r'\s{2,}',' ')]
def cl(n):
    for a,b in FIX:n=re.sub(a,b,n)
    return n.strip()
wb=openpyxl.Workbook();wb.remove(wb.active)
def hdr(ws,r,hs,w):
    for i,(h,x) in enumerate(zip(hs,w),1):
        c=ws.cell(r,i,h);c.font=F(bold=True,color='FFFFFF');c.fill=HF;c.alignment=Alignment(vertical='center',wrap_text=True);ws.column_dimensions[L(i)].width=x
    ws.row_dimensions[r].height=30;ws.freeze_panes=f'A{r+1}'
st=wb.create_sheet('Start Here');dash=wb.create_sheet('Preview')
IH=['Activity ID','Activity Name','Start','Finish','Labor Hours','WBS (optional)','Phase (optional)','Area (optional)','Work Type (optional)'];IW=[28,62,13,13,13,32,18,24,24]
src={};cnt={}
for s in SETS:
    ws=wb.create_sheet(s);hdr(ws,1,IH,IW)
    if s in src:
        r=2
        for k,o in json.load(open(S+f'work/{src[s]}.json')).items():
            ws.append([k,cl(o['name']),D.date.fromisoformat(o['s']),D.date.fromisoformat(o['f']),None,None]);r+=1
        cnt[s]=r-2
        for row in ws.iter_rows(min_row=2,max_row=r-1,min_col=3,max_col=4):
            for c in row:c.number_format='m/d/yy'
MN={m:i for i,m in enumerate('January February March April May June July August September October November December'.split(),1)}
ws=wb['Baseline'];tb=0
for r in openpyxl.load_workbook(glob.glob(S+'mdc2_pbi/*Actual_Hours_MDC2*')[0]).active.iter_rows(values_only=True):
    if str(r[0]).isdigit() and r[4]:
        e=D.date(int(r[0]),MN[r[2]],int(r[3]));ws.append([f'BASE.{e:%Y%m%d}',f'Baseline hours, week ending {e.month}/{e.day}/{e:%y}',e-D.timedelta(6),e,float(r[4]),None,'Not split','Not split','Not split']);tb+=float(r[4])
for row in ws.iter_rows(min_row=2,min_col=3,max_col=5):row[0].number_format=row[1].number_format='m/d/yy';row[2].number_format='#,##0'
cnt['Baseline']=tb
ws=wb['Progress']
for r in json.load(open(S+'work/v17rows.json')):ws.append(r[:2]+[D.date.fromisoformat(r[2]),D.date.fromisoformat(r[3])]+r[4:])
for row in ws.iter_rows(min_row=2,min_col=3,max_col=5):
    row[0].number_format=row[1].number_format='m/d/yy';row[2].number_format='#,##0'
cnt['Progress']=ws.max_row-1
ws=wb.create_sheet('Actuals');hdr(ws,1,['Week Ending','Hours'],[14,14])
for x in sorted([(r[0].date(),float(r[2])) for r in openpyxl.load_workbook(glob.glob(S+'mdc2_pbi/*workers_hours*')[0]).active.iter_rows(values_only=True) if isinstance(r[0],D.datetime)]):ws.append(x);ws.cell(ws.max_row,1).number_format='m/d/yy';ws.cell(ws.max_row,2).number_format='#,##0'
bu=wb.create_sheet('Budget');hdr(bu,1,['Phase','Area','Work Type','Budget Hours','Budget Dollars'],[18,28,28,15,16])
BUD=60
for r_ in range(2,BUD+2):
    for c_ in range(1,6):x=bu.cell(r_,c_);x.font=F(color='0000FF');x.fill=INP
    bu.cell(r_,4).number_format='#,##0';bu.cell(r_,5).number_format='$#,##0'
# settings
se=wb.create_sheet('Settings')
for c,w in zip('ABCDEFGHIJKLM',(40,16,3,26,30,15,11,3,26,30,3,26,22)):se.column_dimensions[c].width=w
se['A1']='General';se['D1']='Work type keywords';se['I1']='Area keywords';se['L1']='Phase keywords'
for c in('A1','D1','I1','L1'):se[c].font=F(bold=True,size=12,color=NAVY)
G=[('Hours per person per week',50),('Hours per day (estimates)',10),('Work days per week: Baseline',5),('Work days per week: Progress',6),('Work days per week: Prior Update',5),('Include deliveries and preconstruction','No'),('Labor rate per hour',124),('What if starts on (blank = whole schedule)',None)]
for i,(a,b) in enumerate(G,3):se.cell(i,1,a).font=F();c=se.cell(i,2,b);c.font=F(color='0000FF');c.fill=INP
for i,h in enumerate(('Setting','Value'),1):c=se.cell(2,i,h);c.font=F(bold=True,color='FFFFFF');c.fill=HF
for i,h in enumerate(('Keyword in name','Work type','Trade','Crew'),4):c=se.cell(2,i,h);c.font=F(bold=True,color='FFFFFF');c.fill=HF
for i,h in enumerate(('Text in ID, WBS or name','Area'),9):c=se.cell(2,i,h);c.font=F(bold=True,color='FFFFFF');c.fill=HF
E='Electrical';KW=[('electrical','Electrical rough in',E,5),('electrical rough-in','In-wall rough in',E,7),('wall rough','In-wall rough in',E,3),('inwall mep','In-wall rough in',E,4),('in-wall mep','In-wall rough in',E,7),('mep in-wall','In-wall rough in',E,3),('in-wall rough','In-wall rough in',E,3),('in wall rough','In-wall rough in',E,3),('mep in wall','In-wall rough in',E,7),
('vesda','Fire alarm and VESDA',E,4),('fire alarm','Fire alarm and VESDA',E,4),('rough in electrical','Overhead electrical',E,8),('electrical oh','Overhead electrical',E,8),('oh branch electrical','Overhead electrical',E,10),('electrical overhead','Overhead electrical',E,10),('overhead electrical','Overhead electrical',E,8),('oh electrical','Overhead electrical',E,8),('initial mep overhead','Overhead electrical',E,8),('remaining overhead rough','Overhead electrical',E,8),
('double strut','Hangers and cable tray',E,3),('mep overhead hangers','Hangers and cable tray',E,3),('cable tray','Hangers and cable tray',E,4),('raceway','Overhead electrical',E,6),('lighting','Lighting and devices',E,4),('grid devices','Lighting and devices',E,8),('mounted device','Lighting and devices',E,8),('device trim','Lighting and devices',E,3),('trim out','Lighting and devices',E,3),('trim out mechanical','Other trades','Other',0),('hvac trim','Other trades','Other',0),
('lightning','Lightning protection',E,4),('electrical feeders','Pulls',E,6),('pull','Pulls',E,8),('pull control','Pulls',E,4),('pull wire','Pulls',E,4),('term from','Terminations',E,4),('term feeders','Terminations',E,4),('term control','Terminations',E,4),('terminat','Terminations',E,4),
('electrical skids','Equipment set',E,3),('set gis','Equipment set',E,3),('set edp','Equipment set',E,3),('set cp-','Equipment set',E,3),('set gen lb','Equipment set',E,3),('set engine','Equipment set',E,2),('set generator','Equipment set',E,2),('set msb','Equipment set',E,4),('set lb-','Equipment set',E,4),('set cb-','Equipment set',E,4),('set fan wall','Equipment set',E,4),('set cdus','Equipment set',E,5),('fan walls set','Equipment set',E,4),('cdus set','Equipment set',E,5),
('testing and insp','Testing and start up',E,3),('start ups','Testing and start up',E,3),('start up','Testing and start up',E,4),('ready to energize','Testing and start up',E,2),
('ductbanks from','Underground and slab',E,6),('tie-in mv','Underground and slab',E,6),('tie-in fiber','Underground and slab',E,6),('deep power','Underground and slab',E,4),('deep telecom','Underground and slab',E,4),('deep mep','Underground and slab',E,4),('shallow mep','Underground and slab',E,4),('underground power','Underground and slab',E,6),('underground telecom','Underground and slab',E,6),('underground electrical','Underground and slab',E,6),('under slab','Underground and slab',E,4),('in-slab','Underground and slab',E,4),('saw cut','Underground and slab',E,3),('core drill','Underground and slab',E,3),('inspection of','Inspections','Other',0),('in-wall inspection','Inspections','Other',0),('submittal','Other trades','Other',0),('excavat','Other trades','Other',0)]
AR=[('precast','Structure'),('slab','Structure'),('.st.','Structure'),('.str.','Structure'),('.s.u','Structure'),('.sod','Structure'),('ductbank','Site and underground'),('.utli','Site and underground'),('.site','Site and underground'),('.ext.','Site and underground'),('roof','Roof'),('chlr','Roof'),('cup','CUP'),('.l.up','CUP'),('.adm','Admin'),('.1st.fl','Admin'),('.2nd.fl','Admin'),('.dh','Data halls and galleries'),('.da.ha','Data halls and galleries'),('.gl2','Data halls and galleries'),('.gl1','Data halls and galleries'),('.gal','Data halls and galleries'),('.er.','Electrical rooms'),('.err','Electrical rooms'),('.el.rm','Electrical rooms'),('.mv','MV rooms'),('.hv','HV rooms'),('.gn.','Generator rooms'),('.gen.','Generator rooms'),('.cx.','Commissioning and closeout'),('.co.cl','Commissioning and closeout'),('.clout','Commissioning and closeout'),('.c.out','Commissioning and closeout'),('.lle','Deliveries and submittals'),('.xfmr','Deliveries and submittals'),('.sub.','Deliveries and submittals'),('.gen.pro','Preconstruction'),('.fdg','Preconstruction'),('.pmt','Preconstruction'),('.dsg','Preconstruction'),('.vdc','Preconstruction'),('.sft','Preconstruction'),('.mil','Milestones')]
for i,h in enumerate(('Text in ID, WBS or name','Phase'),12):c=se.cell(2,i,h);c.font=F(bold=True,color='FFFFFF');c.fill=HF
PH=[('ph1','Phase 1'),('phase 1','Phase 1'),('ph2','Phase 2'),('phase 2','Phase 2'),('ph3','Phase 3'),('phase 3','Phase 3')]
for i,r in enumerate(PH,3):
    for j,v in enumerate(r,12):se.cell(i,j,v)
KR,AK,PK=(3,122),(3,82),(3,42)
for i,r in enumerate(KW,3):
    for j,v in enumerate(r,4):se.cell(i,j,v)
for i,r in enumerate(AR,3):
    for j,v in enumerate(r,9):se.cell(i,j,v)
for a,b,c0,c1 in((KR[0],KR[1],4,7),(AK[0],AK[1],9,10),(PK[0],PK[1],12,13)):
    for r in range(a,b+1):
        for c in range(c0,c1+1):x=se.cell(r,c);x.font=F(color='0000FF');x.fill=INP
se.freeze_panes='A3'
k=lambda c:f'Settings!${c}${KR[0]}:${c}${KR[1]}';pk=lambda c:f'Settings!${c}${PK[0]}:${c}${PK[1]}';ak=lambda c:f'Settings!${c}${AK[0]}:${c}${AK[1]}'
# ---- All: one row per activity per set ----
al=wb.create_sheet('Calc');hdr(al,1,['Set','ID','Name','Start','Finish','Hours In','WBS','Text','Phase','Area','Kw','Work Type','Trade','Work Days','Hours','First Week','Weeks','Row Start','Room','Basis','Factor'],[12]+[14]*20)
N=CAP*len(SETS);q="'"
dt=lambda x:f'IF(ISNUMBER({x}),INT({x}),IFERROR(DATEVALUE(SUBSTITUTE(SUBSTITUTE(TRIM({x})," A",""),"*","")),0))'
gd=lambda d,n:f'(INT(({d}-2)/7)*{n}+MIN(MOD({d}-2,7)+1,{n}))'
r=2
for si,s in enumerate(SETS):
    wd=f'Settings!$B${5+si}'
    for i in range(CAP):
        a=f"'{s}'!";z=i+2;R=str(r)
        al.append([f'=IF(AND(D{R}>0,E{R}>=D{R},OR(N{R}>0,F{R}>0),OR(Settings!$B$8="Yes",AND(J{R}<>"Deliveries and submittals",J{R}<>"Preconstruction",J{R}<>"Milestones"))),"{s}","")',f'={a}A{z}&""',f'={a}B{z}&""',f'=IF({a}C{z}="",0,{dt(a+"C"+str(z))})',f'=IF({a}D{z}="",0,{dt(a+"D"+str(z))})',f'=IF(ISNUMBER({a}E{z}),{a}E{z},IFERROR(VALUE({a}E{z}),0))',f'={a}F{z}&""',
         f'=IF(D{R}=0,"",B{R}&" "&G{R}&" "&C{R})',
         f'=IF(D{R}=0,"",IF({a}G{z}<>"",{a}G{z}&"",IFERROR(LOOKUP(2,1/SEARCH({pk("L")},H{R})/({pk("L")}<>""),{pk("M")}),"General")))',
         f'=IF(D{R}=0,"",IF({a}H{z}<>"",{a}H{z}&"",IFERROR(LOOKUP(2,1/SEARCH({ak("I")},H{R})/({ak("I")}<>""),{ak("J")}),"Other")))',
         f'=IF(D{R}=0,0,IFERROR(LOOKUP(2,1/SEARCH({k("D")},C{R})/({k("D")}<>""),{k("X")}),0))'.replace(k("X"),f'ROW({k("D")})-{KR[0]-1}'),
         f'=IF(D{R}=0,"",IF({a}I{z}<>"",{a}I{z}&"",IF(K{R}=0,"Other trades",INDEX({k("E")},K{R}))))',
         f'=IF(D{R}=0,"",IF(OR(K{R}=0,J{R}="Deliveries and submittals",J{R}="Preconstruction",J{R}="Milestones"),"Other",INDEX({k("F")},K{R})))',
         f'=IF(OR(D{R}=0,E{R}<D{R}),0,{gd("E"+R,wd)}-{gd("(D"+R+"-1)",wd)})',
         f'=IF({a}E{z}&""<>"",F{R},IF(M{R}="Electrical",N{R}*INDEX({k("G")},K{R})*Settings!$B$4,0))',
         f'=IF(A{R}="",0,D{R}+MOD(1-D{R},7))',f'=IF(A{R}="",0,(E{R}+MOD(1-E{R},7)-P{R})/7+1)',
         f'=1' if r==2 else f'=R{r-1}+Q{r-1}',
         f'=IF(D{R}=0,"",IF(RIGHT(TRIM(C{R}),1)=")",IFERROR(MID(TRIM(C{R}),FIND("~",SUBSTITUTE(TRIM(C{R}),"(","~",LEN(TRIM(C{R}))-LEN(SUBSTITUTE(TRIM(C{R}),"(",""))))+1,LEN(TRIM(C{R}))-FIND("~",SUBSTITUTE(TRIM(C{R}),"(","~",LEN(TRIM(C{R}))-LEN(SUBSTITUTE(TRIM(C{R}),"(",""))))-1),""),""))',
         f'=IF(A{R}="","",IF({a}E{z}&""<>"",IF(F{R}>0,"Entered","None"),IF(O{R}>0,"Estimated","None")))',
         f'=IF(A{R}="Progress",1+SUMIF(Settings!$A$18:$A$29,J{R},Settings!$B$18:$B$29)+SUMIF(Settings!$A$18:$A$29,L{R},Settings!$B$18:$B$29)+SUMIF(Settings!$A$18:$A$29,"All",Settings!$B$18:$B$29),1)'])
        r+=1
last=r-1
# ---- Weekly: what Power BI reads ----
wk=wb.create_sheet('Weekly');H=['Set','Week Ending','Activity ID','Activity','Phase','Area','Room','Work Type','Trade','WBS','Hours','Workers','Cost','What If Hours','What If Workers','What If Cost','Activity Days','Hours Basis','Key'];hdr(wk,1,H,[13,12,26,50,10,24,16,24,11,24,10,10,12,12,12,12,10,12,8])
ix=lambda c,x:f'INDEX(Calc!${c}$2:${c}${last},{x})'
FW=f'Settings!$B$14'
U='Unused'
for i in range(1,WK+1):
    R=i+1;tail=[f'=K{R}/Settings!$B$3',f'=K{R}*Settings!$B$9']
    if i<=ACT:
        a=f'Actuals!$A${i+1}'
        v=[f'=IF(N({a})>0,"Actual","{U}")',f'=IF(A{R}="{U}",DATE(2000,1,2),{a})','Payroll','Payroll','Payroll','Payroll','','Payroll','Payroll','',f'=IF(A{R}="{U}",0,N(Actuals!$B${i+1}))']+tail+[f'=K{R}',f'=L{R}',f'=M{R}',0,'Actual',0]
    elif i<=ACT+BUD:
        b=i-ACT+1;n=f'AND(N(Budget!$D${b})=0,N(Budget!$E${b})=0)'
        v=[f'=IF({n},"{U}","Budget")',f'=IF(A{R}="{U}",DATE(2000,1,2),{FW})','Budget','Budget']+[f'=IF(Budget!${c}${b}="","All",Budget!${c}${b}&"")' for c in'AB']+['',f'=IF(Budget!$C${b}="","All",Budget!$C${b}&"")','Budget','',
           f'=IF(N(Budget!$D${b})>0,Budget!$D${b},N(Budget!$E${b})/Settings!$B$9)',0,f'=IF(N(Budget!$E${b})>0,Budget!$E${b},K{R}*Settings!$B$9)',f'=K{R}',0,f'=M{R}',0,'Budget',0]
    else:
        m=i-ACT-BUD;k_=f'$S{R}';e=lambda c:f'=IF({k_}=0,"",{ix(c,k_)})'
        v=[f'=IF({k_}=0,"{U}",{ix("A",k_)})',f'=IF({k_}=0,DATE(2000,1,2),{ix("P",k_)}+7*({m}-{ix("R",k_)}))']+[e(c) for c in('B','C','I','J','S','L','M','G')]+[
          f'=IF({k_}=0,0,IF({ix("N",k_)}=0,IF(B{R}={ix("P",k_)},{ix("O",k_)},0),Q{R}*{ix("O",k_)}/{ix("N",k_)}))']+tail+[
          f'=IF({k_}=0,0,K{R}*IF(B{R}>=N(Settings!$B$10),{ix("U",k_)},1))',f'=N{R}/Settings!$B$3',f'=N{R}*Settings!$B$9',
          f'=IF({k_}=0,0,MAX(0,MIN({ix("E",k_)},B{R}-7+INDEX(Settings!$B$5:$B$7,INT(({k_}-1)/{CAP})+1))-MAX({ix("D",k_)},B{R}-6)+1))',e('T'),
          f'=IF({m}>=Calc!$R${last}+Calc!$Q${last},0,MATCH({m},Calc!$R$2:$R${last},1))']
    wk.append(v)
for row in wk.iter_rows(min_row=2,min_col=2,max_col=2):row[0].number_format='m/d/yyyy'
se['A16']='What if: change the crew on Progress';se['A16'].font=F(bold=True,size=12,color=NAVY)
for i,h in enumerate(('Area or Work Type (or All)','Crew change'),1):c=se.cell(17,i,h);c.font=F(bold=True,color='FFFFFF');c.fill=HF
for r_ in range(18,30):
    for c_ in(1,2):x=se.cell(r_,c_);x.font=F(color='0000FF');x.fill=INP
    se.cell(r_,2).number_format='0%'
se['B10'].number_format='m/d/yy';se['B9'].number_format='$#,##0'
se['A31']='Example: Pulls, 20% adds 20% more people to every pull. Dates stay the same, hours and cost go up.';se['A31'].font=F(size=9,color='666666');se['A31'].alignment=Alignment(wrap_text=True,vertical='top');se.row_dimensions[31].height=38
se['A11']='Weekly rows used';se['B11']=f'=Calc!R{last}+Calc!Q{last}-1';se['A12']='Weekly rows available';se['B12']=WK-ACT-BUD;se['A14']='First week in data';se['B14']=f'=MIN(IF(COUNTIF(Calc!$P$2:$P${last},">0")=0,99999,SMALL(Calc!$P$2:$P${last},COUNTIF(Calc!$P$2:$P${last},0)+1)),IF(COUNT(Actuals!$A$2:$A$161)=0,99999,MIN(Actuals!$A$2:$A$161)))';se['B14'].number_format='m/d/yy';se['A13']=f'=IF(B11>B12,"Too many rows. Some weeks are missing.","OK")'
for c in('A11','A12','A13','A14','B11','B12','B14'):se[c].font=F()
t=Table(displayName='Weekly',ref=f'A1:S{WK+1}');t.tableStyleInfo=TableStyleInfo(name='TableStyleLight1',showRowStripes=False);wk.add_table(t)
json.dump(dict(last=last,WK=WK,ACT=ACT,CAP=CAP),open(S+'work/pbi.json','w'))
# ---- Preview ----
d=dash;d.sheet_view.showGridLines=False
d['A1']='Schedule Compare';d['A1'].font=F(bold=True,size=16,color=NAVY)
for c,w in zip('ABCDEFGH',(16,26,17,15,15,15,15,4)):d.column_dimensions[c].width=w
opt=[('Show','Hours',['Hours','Workers','Cost']),('Phase','All',None),('Area','All',None),('Work Type','All',None),('Trade','All',['All','Electrical','Other'])]
ls=wb.create_sheet('Lists')
for i,(n,df,o) in enumerate(opt):
    if o:
        for j,x in enumerate(o,1):ls.cell(j,i+1,x)
        fm=f'=Lists!${L(i+1)}$1:${L(i+1)}${len(o)}'
    else:
        kc,kr,extra={'Phase':('M',PK,'General'),'Area':('J',AK,'Other'),'Work Type':('E',KR,'Other trades')}[n];hc=L(10+i);oc=L(i+1);n_=kr[1]-kr[0]+1
        for j in range(1,n_+1):ls[f'{hc}{j}']=f'=IF(Settings!{kc}{kr[0]+j-1}="",{0 if j==1 else hc+str(j-1)},{0 if j==1 else hc+str(j-1)}+IF(COUNTIF(Settings!{kc}${kr[0]}:{kc}{kr[0]+j-1},Settings!{kc}{kr[0]+j-1})=1,1,0))'
        ls[f'{oc}1']='All';ls[f'{oc}2']=extra
        for j in range(3,43):ls[f'{oc}{j}']=f'=IF({j-2}>{hc}${n_},"",INDEX(Settings!${kc}${kr[0]}:${kc}${kr[1]},MATCH({j-2},{hc}$1:{hc}${n_},0)))'
        fm=f'=OFFSET(Lists!${oc}$1,0,0,Lists!${hc}${n_}+2,1)'
    R=3+i;d.cell(R,1,n).font=F(bold=True);c=d.cell(R,2,df);c.font=F(color='0000FF');c.fill=INP
    dv=DataValidation(type='list',formula1=fm,allow_blank=False,showErrorMessage=False);d.add_data_validation(dv);dv.add(c)
d['A2']='Pick from the yellow boxes. The chart and table follow.';d['A2'].font=F(color='666666')
TR=35;NW=130
cols=[('Actual','Actual',0),('Baseline','Baseline',0),('Progress','Progress',0),('What If','Progress',1),('Prior Update','Prior Update',0)]
w=lambda c:f'Weekly!${c}$2:${c}${WK+1}'
crit=lambda c,n:f'{w(c)},IF($B${n}="All","*",$B${n})'
mul='IF($B$3="Workers",1/Settings!$B$3,IF($B$3="Cost",Settings!$B$9,1))'
NOIF='SUMPRODUCT(ABS(Settings!$B$18:$B$29))=0'
for i,h in enumerate(['Week Ending']+[c[0] for c in cols],1):c=d.cell(TR,i,h);c.font=F(bold=True,color='FFFFFF');c.fill=HF
for i in range(NW):
    R=TR+1+i;d.cell(R,1,'=Settings!$B$14' if i==0 else f'=A{R-1}+7').number_format='m/d/yy'
    for j,(n_,s_,wi) in enumerate(cols,2):
        q_=f'{w("A")},"{s_}",{w("B")},$A{R}'+('' if s_=='Actual' else ','+','.join([crit('E',4),crit('F',5),crit('H',6),crit('I',7)]))
        x=f'SUMIFS({w("N" if wi else "K")},{q_})*{mul}';d.cell(R,j,f'=IF({NOIF},0,{x})' if wi else f'={x}').number_format='#,##0;-#,##0;-'
    for j in range(1,7):d.cell(R,j).font=F()
for j,(n_,s_,wi) in enumerate(cols[:4],4):
    c=L(j-2);rg=f'${c}${TR+1}:${c}${TR+NW}';h=d.cell(3,j,n_);h.font=F(bold=True,color='FFFFFF');h.fill=HF;h.alignment=Alignment(horizontal='right')
    q_=f'{w("A")},"{s_}"'+('' if s_=='Actual' else ','+','.join([crit('E',4),crit('F',5),crit('H',6),crit('I',7)]))
    th=f'SUMIFS({w("N" if wi else "K")},{q_})'
    for r_,fx,nf in((4,th,'#,##0'),(5,th+'*Settings!$B$9','$#,##0'),(6,f'MAX({rg})','#,##0'),(7,f'IF(MAX({rg})=0,"",INDEX($A${TR+1}:$A${TR+NW},MATCH(MAX({rg}),{rg},0)))','m/d/yy')):
        x=d.cell(r_,j,f'=IF({NOIF},"",{fx})' if wi else '='+fx);x.font=F();x.number_format=nf;x.alignment=Alignment(horizontal='right')
for r_,n_ in((4,'Hours'),(5,'Cost'),(6,'Peak week value'),(7,'Peak week'),(8,'Budget')):d.cell(r_,3,n_).font=F(bold=True)
x=d.cell(9,3,'Over baseline');x.font=F(bold=True);x=d.cell(9,6,'=IF(OR(E5=0,$B$4<>"All",$B$5<>"All",$B$6<>"All",$B$7<>"All"),"",F5-E5)');x.font=F(bold=True);x.number_format='$#,##0;-$#,##0';x.alignment=Alignment(horizontal='right')
bq=f'{w("A")},"Budget",{crit("E",4)},{crit("F",5)},{crit("H",6)}'
x=d.cell(8,4,f'=SUMIFS({w("M")},{bq})');x.font=F();x.number_format='$#,##0;-$#,##0;"Not entered"';x.alignment=Alignment(horizontal='right')
d.cell(3,3).fill=HF
bc=BarChart();bc.type='col';bc.grouping='clustered';bc.overlap=100;bc.gapWidth=15;bc.height=11.5;bc.width=27;bc.roundedCorners=False
from openpyxl.drawing.colors import ColorChoice,SchemeColor
from openpyxl.chart import AreaChart
def clr(x,sc,al):x.graphicalProperties.solidFill=ColorChoice(schemeClr=SchemeColor(val=sc,alpha=al));x.graphicalProperties.line.noFill=True
for c,sc in((3,'accent1'),(4,'accent2')):
    bc.add_data(Reference(d,min_col=c,min_row=TR,max_row=TR+NW),titles_from_data=True);clr(bc.series[-1],sc,62000)
bc.set_categories(Reference(d,min_col=1,min_row=TR+1,max_row=TR+NW))
lc=AreaChart();lc.add_data(Reference(d,min_col=2,min_row=TR,max_row=TR+NW),titles_from_data=True);clr(lc.series[0],'tx1',55000);bc+=lc
lw=LineChart();lw.add_data(Reference(d,min_col=5,min_row=TR,max_row=TR+NW),titles_from_data=True);lw.series[0].graphicalProperties.line.solidFill='00A888';lw.series[0].graphicalProperties.line.width=20000;lw.series[0].smooth=False;bc+=lw
bc.x_axis.number_format='mmm yy';bc.x_axis.tickLblSkip=8;bc.x_axis.tickMarkSkip=8;bc.x_axis.delete=False;bc.y_axis.delete=False;bc.y_axis.number_format='#,##0';bc.legend.position='t';bc.legend.overlay=False
d.add_chart(bc,'A11')
# ---- Start here ----
st.sheet_view.showGridLines=False;st.column_dimensions['A'].width=4;st.column_dimensions['B'].width=100
T=[('Schedule Compare',16,1),('',10,0),('To update',12,1),('1. Paste the original schedule into Baseline, and the latest update into Progress. Clear the old rows first and keep the header row.',10,0),('2. Paste weekly payroll hours into Actuals.',10,0),('3. Save. Check the Preview tab, then refresh Power BI.',10,0),('',10,0),('Columns to paste',12,1),('Activity ID, Activity Name, Start, Finish and Labor Hours. WBS, Phase, Area and Work Type are optional. Example: MDC2.PH1.ER.208.1020, Overhead Rough In Electrical (ER 208), 10/19/26, 10/23/26, 400',10,0),(f'Room for {CAP:,} activities per tab.',10,0),('',10,0),('Budget and what if',12,1),('Budget tab: enter hours or dollars by phase, area or work type. Leave a column blank to mean All. Names must match the ones on the Settings tab.',10,0),('Settings tab, What if: pick an area or work type and a crew change, like Pulls 20%. It adds hours and cost to Progress and keeps the dates the same.',10,0),('',10,0),('If a schedule has no hours',12,1),('Hours are estimated from work days times the crew size on the Settings tab, for electrical work only. Those rows are marked Estimated.',10,0),('Leave Labor Hours blank to get an estimate. Enter 0 if the activity has no hours. Do not compare an estimated set against a set with real hours. Costs will not line up.',10,0),('',10,0),('Using it for another project',12,1),('If the data already has phase, area or work type columns, paste those in and they are used as is.',10,0),('If not, change the keyword lists on the Settings tab to match how that project names its activities.',10,0),('',10,0),('Settings',12,1),('Yellow boxes can be changed: hours per person, work days per week, crew sizes, and the keywords that sort activities by area and work type. When more than one keyword matches, the lowest one on the list wins.',10,0),('',10,0),('Example data loaded now',12,1),('Baseline: original MDC-2 baseline hours from Power BI, weekly totals only, so it does not filter by phase, area or work type. Progress: MDC-2 v17 working schedule with its own hours. Prior Update: empty. Actuals: MDC-2 payroll, week ending 3/1/26 to 12/6/26.',10,0),('Crew sizes: JER electrician counts from MDC-1 and MDC-3, plus standard crews where there was no count.',10,0),('',10,0),('Do not edit Calc, Weekly or Lists. Power BI reads the Weekly table.',10,1)]
for i,(x,z,bd) in enumerate(T,1):
    c=st.cell(i,2,x);c.font=F(size=z,bold=bool(bd),color=NAVY if bd and z>10 else '000000');c.alignment=Alignment(wrap_text=True,vertical='top')
wb._sheets=[wb[n] for n in('Start Here','Preview','Baseline','Progress','Prior Update','Actuals','Budget','Settings','Weekly','Calc','Lists')]
wb['Calc'].sheet_state='hidden';wb['Lists'].sheet_state='hidden'
wb.save(OUT);print('saved',cnt,last,WK)
