"""Write the MDC-2 XML (no resources) with the project's own calendars and field IDs, then the assignment sheet and change list."""
import sys,contextlib,io
from b1 import *
from engine.xml_writer import write_p6_xml
import openpyxl,html
from openpyxl.styles import Font,PatternFill,Alignment
Q=pickle.load(open(S+'work/b5.pkl','rb')) if 0 else __import__('pickle').load(open(S+'work/b5.pkl','rb'))
p=Q['p'];HRS=Q['HRS'];LOG=Q['LOG'];ST=Q['ST'];A={a.uid:a for a in p.activities}
OUT=S+'MDC2_v17.xml'
for t in p.udf_types:
    if t.title=='COMMENTS':t.uid,t.title='579','Comments'
    else:t.uid='129'
for a in p.activities:
    if 'COMMENTS' in a.udfs:a.udfs['Comments']=a.udfs.pop('COMMENTS')
p.name='MDC-2 INT v17';p.id='25-1539-MDC2-R3'
r0=[w for w in p.wbs_nodes if not w.parent_uid or w.parent_uid not in {x.uid for x in p.wbs_nodes}];print('roots',[(w.uid,w.name,w.parent_uid) for w in r0]);r0[0].name=p.name
raw0=write_p6_xml(p,OUT,include_resources=False)
raw=open(OUT,encoding='utf-8').read()
nat=open(S+'mdc3zx/MDC-3- INT-52.xml',encoding='utf-8').read()
G=lambda b,k:(re.search(r'<%s>([^<]*)<'%k,b) or [0,None])[1]
nc=[c for c in re.findall(r'(?s)<Calendar>.*?</Calendar>',nat) if G(c,'ObjectId') in('638','649')]
gone=[]
def dr(m):
    gone.append(G(m.group(0),'ObjectId'));return ''
raw=re.sub(r'(?s)[ \t]*<Calendar>.*?</Calendar>\n?',dr,raw)
an='  <FinancialPeriodTemplate>';assert raw.count(an)==1
ub=[x for x in re.findall(r'(?s)[ \t]*<UDFType>.*?</UDFType>\n?',raw) if '<Title>COMMENTS<' in x]
if ub and not raw.count('<TypeObjectId>'+G(ub[0],'ObjectId')+'<'):raw=raw.replace(ub[0],'')
raw=raw.replace(an,''.join('  '+re.sub(r'\n\t','\n  ',b).replace('\t','  ')+'\n' for b in nc)+an,1)
open(OUT,'w',encoding='utf-8').write(raw)
print('calendars written by app',gone,'native put back',[G(c,'Name') for c in nc])
import collections
print('act cal',collections.Counter(re.findall(r'(?s)<Activity>.*?<CalendarObjectId>(\d+)<',raw)),'proj cal refs',set(re.findall(r'<ActivityDefaultCalendarObjectId>(\d+)',raw)),'order',[x for x in re.findall(r'\n\s{0,4}<(\w+)>',raw) if x in('Calendar','UDFType','Resource','Project','Currency')][:12])
from xml.dom import minidom
import xml.etree.ElementTree as ET;ET.fromstring(raw);print('xml ok',len(raw))
# ---- assignment sheet, same layout P6 exported for MDC-1 ----
SRC=[f for f in __import__('glob').glob(S+'MDC1_assignments_import.xlsx')][0]
wb=openpyxl.load_workbook(SRC);ws=wb['TASKRSRC'];hd=[[c.value for c in r] for r in ws.iter_rows(min_row=1,max_row=2)];ws.delete_rows(3,ws.max_row)
f=lambda x:('%.2f'%x).rstrip('0').rstrip('.')
n=0;tot=[0,0,0]
for u,v in sorted(HRS.items(),key=lambda q:A[q[0]].activity_id):
    if v[0]<=0:continue
    ws.append(['MDC-2-DIR',A[u].activity_id,A[u].status,None,None,'Labor',f(v[0]),f(v[2]),f(v[1]),None]);n+=1
    for i,x in enumerate((v[0],v[2],v[1])):tot[i]+=x
wb.save(S+'MDC2_v17_assignments_import.xlsx');print('assign rows',n,[round(x,1) for x in tot],hd,wb.sheetnames)
# ---- change list ----
wb=openpyxl.Workbook();wb.remove(wb.active)
def tab(n,h,rows,w):
    s=wb.create_sheet(n);s.append(h)
    for r in rows:s.append(list(r))
    for c in s[1]:c.font=Font(name='Arial',bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='1F3864')
    for r in s.iter_rows(min_row=2):
        for c in r:c.font=Font(name='Arial',size=10)
    for i,x in enumerate(w):s.column_dimensions['ABCDEFGH'[i]].width=x
    s.freeze_panes='A2';s.auto_filter.ref=s.dimensions
con=sorted((A[u].activity_id,A[u].name,'Done' if x[0]=='C' else f'In progress {x[3]}%',x[1],x[2]) for u,x in ST.items() if u in A and x[4]=='assumed' and 'Precon' not in ' '.join(Q['P'].get(u,[''])))
bk=collections.defaultdict(lambda:[0,0.])
for u,b in Q['BK'].items():
    if u in A:bk[b][0]+=1;bk[b][1]+=HRS[u][2]
br=[(b,c,bd,round(us),round(bk[b][1]),round(us+bk[b][1]),bk[b][0]) for b,(c,bd,us,g) in Q['BUD'].items()]
br.append(('Total direct','',sum(x[2] for x in br),sum(x[3] for x in br),sum(x[4] for x in br),sum(x[5] for x in br),sum(x[6] for x in br)))
tab('Budget by code',['Scope','Cost code','Budget hours','Used thru 12-6','Hours left in schedule','Used plus left','Open activities'],br,[36,30,14,16,22,16,16])
for x in br:print(x)
ty=collections.defaultdict(list)
for u in Q['BK']:
    if u in A:ty[(re.sub(r'\s+',' ',re.sub(r'\b(ERR?|MV|HVR?|Gen|GL|DH) ?\d+(-R)?\b|\(.*?\)|\*\*|- ?$|-\s*$',' ',re.sub(r'[A-Z]+-CUP-\d+ - ','CUP lineup ',A[u].name))).strip(' -'),Q['KC'][u],Q['SRC'][u])].append(HRS[u][3])
cw=[(n,k,min(v),max(v),round(sum(v)/len(v),1),len(v),w) for (n,k,w),v in sorted(ty.items())]
tab('Crew counts',['Activity type','Starting count','Low','High','Average','Activities','Starting count from'],cw,[62,15,9,9,10,11,40])
tab('Confirm status',['Activity ID','Activity','Status loaded','Start','Finish'],con,[30,70,18,13,13])
tab('Ties changed',['Predecessor','Successor','Change'],[x for x in LOG['tie_changed']]+[(a,b,'Removed: '+c) for a,b,c in LOG['tie_dropped']],[30,30,80])
tab('Crew ties added',['Crew comes from','Goes to'],Q['CREWT'],[34,34])
tab('Room renumbering',['Old ID','New ID','Room'],LOG['renumbered'],[30,34,14])
tab('Removed rows',['Activity ID','Activity','Hours','Why'],[(a,b,round(c),d) for a,b,c,d in LOG['removed']],[30,55,10,80])
wb.save(S+'MDC2_v17_change_list.xlsx');print('confirm',len(con),{k:len(v) for k,v in LOG.items()})
