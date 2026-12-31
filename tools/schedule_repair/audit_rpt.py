import openpyxl,glob,re,datetime as D,warnings;warnings.filterwarnings('ignore')
P='/tmp/claude-0/s/872804745886/scratchpad/'
wb=openpyxl.load_workbook(P+'MDC2_Manpower_Report_DRAFT.xlsx',data_only=True)
bad=[(s.title,c.coordinate,c.value) for s in wb for r in s.iter_rows() for c in r if isinstance(c.value,str) and c.value.startswith('#')];print('error cells',bad)
M={m:i for i,m in enumerate('January February March April May June July August September October November December'.split(),1)}
f=lambda x:float(x) if x not in(None,'') else 0
src={D.datetime(int(r[0]),M[r[2]],int(r[3])):(f(r[4]),f(r[6])) for r in openpyxl.load_workbook(glob.glob(P+'mdc2_pbi/*Actual_Hours_MDC2*')[0]).active.iter_rows(values_only=True) if str(r[0]).isdigit()}
act={r[0]:f(r[2]) for r in openpyxl.load_workbook(glob.glob(P+'mdc2_pbi/*mdc2_workers_hours*')[0]).active.iter_rows(min_row=2,values_only=True) if isinstance(r[0],D.datetime)}
wrk={D.datetime(int(r[0]),M[r[2]],int(r[3])):(f(r[4]),f(r[6])) for r in openpyxl.load_workbook(glob.glob(P+'mdc2_pbi/*Sum_Of_Workers*')[0]).active.iter_rows(values_only=True) if str(r[0]).isdigit()}
d=wb['Data'];n=0;w=0
for r in d.iter_rows(min_row=2,max_row=104,values_only=True):
    assert (r[1],r[2])==src[r[0]] and f(r[3])==act.get(r[0],0),r;n+=1
    if abs(r[4]-wrk[r[0]][0])>.06 or abs(r[5]-wrk[r[0]][1])>.06:w+=1
print('weeks matched',n,'worker mismatches vs Power BI workers file',w)
print('gaps in weeks',[a for a,b in zip(sorted(src),sorted(src)[1:]) if (b-a).days!=7])
for s in('Summary','Delays','Rooms','Cost'):
    print('==',s)
    for r in wb[s].iter_rows(max_col=5,values_only=True):
        if any(v is not None for v in r):print('  ',[v.strftime('%m/%d/%y') if isinstance(v,D.datetime) else (round(v,2) if isinstance(v,float) else v) for v in r if v not in(None,'')])
F=open(P+'work/exhS.txt',errors='replace').read().split('\n');O=open(P+'work/exhS_oct.txt',errors='replace').read().split('\n')
g=lambda L,p:[re.sub(r'\s+',' ',x)[:130] for x in L if re.search(p,x)]
for p,q in((r'Building Pad Ready',)*2,(r'Precast Erection Area [18]\b',r'Area 1 Erection|Area 15 Erection'),(r'MIL\.1390',)*2,(r'Equipment Energization Start',)*2,(r'EXT\.SUT\.1750',r'UTLI\.1050'),(r'GEN\.315\.10[48]0',r'315\.(1330|1170) '),(r'Roofing System',r'ROOF\.SYS\.1190')):
    print('F',g(F,p));print('O',g(O,q))
from rooms import RF,RO
from roomstarts import SF,SO
print('earliest MV/HV Oct',sorted((v,k,[x for x in RO[k] if x[1]==v]) for k,v in SO.items() if k[0]=='MV/HV')[:3])
print('oct gens starting 11/11',[ (k,[x for x in RO.get(k,[]) if x[1]==v]) for k,v in SO.items() if v==D.date(2026,11,11)][:6])
print('room week 11/9',[(k,str(v)) for k,v in SO.items() if D.date(2026,11,9)<=v<=D.date(2026,11,15)])
R=[r for r in openpyxl.load_workbook(glob.glob(P+'mdc2_ctx/*Daily*')[0],read_only=True,data_only=True)['Daily Reports'].iter_rows(min_row=2,values_only=True) if r[0] and 'MDC 2' in str(r[5]) and r[2] and str(r[2])[:10]<'2026-10-07']
for r in R:
    t=' '.join(str(v) for v in r[10:12] if v).replace('\n',' ')
    if re.search(r'(?i)high steel|hanger|wall rough|in.?wall|\bER\b|electrical room|generator|gear room',t):print('  early',str(r[2])[:10],r[4],t[:170])
