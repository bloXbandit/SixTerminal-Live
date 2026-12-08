import sys, collections, datetime as dt
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.schedule_model import compute_dates
from openpyxl import load_workbook
MON={m:i+1 for i,m in enumerate(['January','February','March','April','May','June','July','August','September','October','November','December'])}
XML, CURVE = sys.argv[1], sys.argv[2]
ws=load_workbook(CURVE,data_only=True)['Sheet1']
base={}; act={}
for r in list(ws.values)[3:]:
    if not r or not r[0]: continue
    try: d=dt.date(int(r[0]),MON[str(r[2])],int(r[3]))
    except Exception: continue
    if isinstance(r[4],(int,float)): base[d]=float(r[4])
    if isinstance(r[5],(int,float)): act[d]=float(r[5])
WD=next(iter(base)).weekday()
p=load_xml(XML); compute_dates(p,hold_unlinked_dates=True,apply_dates=False)
DD=dt.date.fromisoformat(str(p.data_date)[:10])
def D(s):
    try: return dt.date.fromisoformat(str(s)[:10])
    except Exception: return None
c=collections.Counter()
for a in p.activities:
    h=a.planned_labor_units or 0
    if h<=0: continue
    s=D(a.actual_start) or D(a.early_start); e=D(a.actual_finish) or D(a.early_finish) or s
    if not s: continue
    if not e or e<s: e=s
    days=[d for d in (s+dt.timedelta(n) for n in range((e-s).days+1)) if d.weekday()<5] or [s]
    per=h/len(days)
    for d in days: c[d+dt.timedelta(days=(WD-d.weekday())%7)]+=per
bf={k:v for k,v in base.items() if k>=DD}; of={k:v for k,v in c.items() if k>=DD}
bt=sum(bf.values()); ot=sum(of.values())
print(f'from the data date {DD} forward: baseline {bt:,.0f} h   ours {ot:,.0f} h   {ot/bt*100:.0f}%')
print(f'baseline last week {max(base)}   ours last week {max(c)}')
qb=collections.Counter(); qo=collections.Counter()
for k,v in bf.items(): qb[(k.year,(k.month-1)//3+1)]+=v
for k,v in of.items(): qo[(k.year,(k.month-1)//3+1)]+=v
print(f'\n{"quarter":9}{"baseline":>11}{"ours":>11}{"base%":>8}{"ours%":>8}')
for k in sorted(set(qb)|set(qo)):
    print(f'{k[0]} Q{k[1]} {qb[k]:11,.0f}{qo[k]:11,.0f}{qb[k]/bt*100:7.1f}%{qo[k]/ot*100:7.1f}%')
pb=max(bf.items(),key=lambda x:x[1]); po=max(of.items(),key=lambda x:x[1])
print(f'\npeak  baseline {pb[1]:,.0f} h on {pb[0]} ({pb[1]/50:.0f} men)   '
      f'ours {po[1]:,.0f} h on {po[0]} ({po[1]/50:.0f} men)')
def half(d):
    t=sum(d.values()); x=0
    for k in sorted(d):
        x+=d[k]
        if x>=t/2: return k
print(f'50% point  baseline {half(bf)}   ours {half(of)}')
print(f'payroll actual hours in the workbook {sum(act.values()):,.0f} h through {max(act) if act else "-"}')
ah=sum(a.actual_labor_units or 0 for a in p.activities)
print(f'actual hours in the schedule {ah:,.0f} h')
