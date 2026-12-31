import re,openpyxl,glob,datetime as D,warnings;warnings.filterwarnings('ignore')
S='/tmp/claude-0/s/872804745886/scratchpad/';M={m:i for i,m in enumerate('January February March April May June July August September October November December'.split(),1)}
lg=lambda f:[(D.date.fromisoformat(a),float(b)) for a,b in re.findall(r'(?m)^(202\d-\d\d-\d\d) (\d+) ',open(S+f'work/{f}.log').read())]
need,pace=lg('b5'),lg('c420g')
m1=[(D.date(int(r[0]),M[r[2]],int(r[3])),float(r[5] or 0)) for r in openpyxl.load_workbook(glob.glob('/root/.claude/uploads/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/fb464005*')[0]).active.iter_rows(values_only=True) if str(r[0]).isdigit()]
z=D.date(2026,12,6);m1=[(z+(d-D.date(2026,5,24)),v) for d,v in m1 if D.date(2026,5,24)<=d<=D.date(2026,11,22)]
need=[(z,8531.)]+need;pace=[(z,8531.)]+pace
def sm(v):return [(v[i][0],sum(x for _,x in v[max(0,i-1):i+2])/len(v[max(0,i-1):i+2])) if i else v[0] for i in range(len(v))]
end=D.date(2028,1,23);W,H,L,B,Tp=960,290,58,34,14
X=lambda d:L+(d-z).days/(end-z).days*(W-L-20);Y=lambda v:H-B-v/35000*(H-B-Tp)
C={'need':'#eb6834','m1':'#1baf7a','pace':'#257de0'}
path=lambda v:'M'+' L'.join(f'{X(d):.1f},{Y(x):.1f}' for d,x in v if d<=end)
s=f'<svg viewBox="0 0 {W} {H}" width="100%">'
for g in range(0,35001,5000):
    s+=f'<line x1="{L}" x2="{W-20}" y1="{Y(g):.1f}" y2="{Y(g):.1f}" stroke="#e6e6e3"/><text x="{L-8}" y="{Y(g)+4:.1f}" text-anchor="end" class="t">{g:,}</text>'
y,m=2027,1
while D.date(y,m,1)<=end:
    d=D.date(y,m,1);s+=f'<text x="{X(d):.1f}" y="{H-12}" text-anchor="middle" class="t">{d.strftime("%b")}{" "+str(y) if m==1 else ""}</text>';m+=1
    if m>12:y+=1;m=1
for k,v in(('need',need),('m1',m1),('pace',pace)):s+=f'<path d="{path(sm(v))}" fill="none" stroke="{C[k]}" stroke-width="2.5" stroke-linejoin="round"/>'
pk=max(sm(need),key=lambda q:q[1])
s+=f'<text x="{X(pk[0])+70:.0f}" y="{Y(pk[1])-2:.0f}" class="l">Needed for October dates</text>'
s+=f'<text x="{X(D.date(2027,5,14)):.0f}" y="{Y(24300):.0f}" class="l"></text>'
s+='</svg>'
leg=''.join(f'<span><i style="background:{C[k]}"></i>{n}</span>' for k,n in(('need','MDC-2 Required'),('pace','MDC-2 Projected'),('m1','MDC-1 Actual')))
s=re.sub(r'<text [^>]*class="l">[^<]*</text>','',s)
html=f'''<!doctype html><meta charset="utf-8"><style>@page{{size:Letter;margin:.45in .6in}}body{{font:12.5px/1.36 Arial,Helvetica,sans-serif;color:#1b1b1a;margin:0}}h1{{font-size:21px;margin:0 0 2px}}.d{{color:#666;font-size:12px;margin-bottom:12px}}h2{{font-size:15px;margin:12px 0 4px}}p{{margin:0 0 8px}}table{{border-collapse:collapse;width:100%;font-size:12px}}th{{text-align:left;border-bottom:1.5px solid #1F3864;padding:3.5px 8px;color:#1F3864}}td{{border-bottom:1px solid #e3e3e0;padding:3.5px 8px}}td+td,th+th{{text-align:right}}.t{{font:11px Arial;fill:#666}}.leg{{font-size:12px;margin:2px 0 4px}}.leg span{{margin-right:16px;display:inline-block}}.leg i{{display:inline-block;width:14px;height:3px;margin-right:6px;vertical-align:middle}}.n{{color:#666;font-size:11.5px;margin-top:10px}}b.w{{color:#1F3864}}</style>
<h1>MDC-2 Manpower Summary</h1><div class="d">Payroll through the week ending December 6, 2026</div>
<p>MDC-2 has about 670,000 hours left. Holding the October dates takes a peak of about 635 people. MDC-1 peaked at about 417. If MDC-2 grows the way MDC-1 did, each phase finishes about 7 to 8 weeks after the October dates.</p>
<h2>Weekly Labor Hours</h2><div class="leg">{leg}</div>{s}
<h2>Peak Manpower</h2>
<table><tr><th>Category</th><th>MDC-1 Actual</th><th>MDC-2 Required</th><th>MDC-2 Projected</th></tr>
<tr><td>Peak weekly hours</td><td>20,841</td><td>31,766</td><td>22,602</td></tr><tr><td>Peak workers (50 hours per week)</td><td>417</td><td>635</td><td>452</td></tr></table>
<h2>Substantial Completion</h2>
<table><tr><th>Phase</th><th>October Schedule</th><th>MDC-2 Projected</th><th>Variance</th></tr>
<tr><td>Phase 1</td><td>9/3/27</td><td>10/20/27</td><td>+7 weeks</td></tr><tr><td>Phase 2</td><td>10/15/27</td><td>12/3/27</td><td>+7 weeks</td></tr><tr><td>Phase 3</td><td>11/24/27</td><td>1/18/28</td><td>+8 weeks</td></tr></table>
<h2>Labor Hours</h2>
<table><tr><th>Category</th><th>Hours</th></tr><tr><td>Original projection</td><td>605,695</td></tr><tr><td>Schedule growth (October)</td><td>160,903</td></tr><tr><td><b>Current projection</b></td><td><b>766,598</b></td></tr><tr><td>Actual through 12/6/26</td><td>96,176</td></tr><tr><td><b>Remaining</b></td><td><b>670,422</b></td></tr></table>
<p style="margin-top:8px">The original number followed the contract draft schedule. The October schedule breaks the work down further, with electrical work days going from about 2,140 to 4,640. We read the added hours as coming from that detail. Delays and compression push more of those hours into fewer weeks, which is what drives the peak.</p>
<p class="n">Required is the manpower to hold the October dates. Projected follows the MDC-1 ramp. MDC-1 Actual is lined up from May 2026, when it was at the same weekly hours. Chart lines are three week averages. Projected assumes October commissioning durations, material on October dates, and total hours staying at 766,598. Projected runs a little ahead of MDC-1 through the spring, so 7 to 8 weeks is not a worst case. Dates are estimates from the working schedule.</p>'''
open(S+'work/pace.html','w').write(html)
