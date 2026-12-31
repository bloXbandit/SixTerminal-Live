import sys,re,collections,pickle,glob,openpyxl;sys.path.insert(0,'/home/user/SixTerminal-Live')
S='/tmp/claude-0/s/872804745886/scratchpad/'
from engine.xml_reader import load_xml
n=load_xml(S+'MDC2_v15_rebuild.xml');Q=pickle.load(open(S+'work/b5.pkl','rb'));G={a.activity_id:Q['GRP'].get(a.uid) for a in Q['p'].activities}
# budget
B=collections.Counter();top=collections.Counter()
ws=openpyxl.load_workbook(glob.glob(S+'mdc2_more/9cb*')[0],data_only=True).worksheets[0]
rows=[r for r in ws.iter_rows(min_row=2,values_only=True) if r[0]]
for r in rows:top[r[0]]+=float(r[2] or 0)
print({k:round(v) for k,v in top.items()})
FAM=[('Fire alarm / VESDA',r'350\.|VESDA'),('Security, WiFi, DAS, telecom, special systems',r'380\. \. 50[456]'),('DC power',r'509'),('Bus duct',r'114'),('Shore power',r'112'),('Site lighting',r'204'),('Grounding',r'306'),('Lightning protection',r'307'),('Lighting and controls',r'330\.'),('Medium voltage',r'\. 301'),('Low voltage conduit and feeders',r'302|320\.1|300\.3'),('Mechanical power wiring',r'305'),('Branch, receptacles, in-wall',r'200\.|300\.1|304'),('Equipment set and connect',r'300\. \. (101|102|104|105|106|109|110|111|115|308)'),('Underground / site',r'140|141'),('Door security',r'DOOR')]
for r in rows:
    if 'DIRECT' in r[0] and 'INDIRECT' not in r[0]:
        s=str(r[1]);k='Door security' if 'DOOR' in s else next((f for f,p in FAM if re.search(p,s)),'?? '+s);B[k]+=float(r[2])
V=[('Fire alarm / VESDA',r'(?i)vesda|^FA |FA panel|fire alarm ove'),('Security, WiFi, DAS, telecom, special systems',r'(?i)^security'),('DC power',r'DC Power'),('Bus duct',r'Bus Duct'),('Shore power',r'Shore'),('Site lighting',r'Site Lighting'),('Grounding',r'Grounding'),('Lightning protection',r'(?i)lightning'),('Lighting and controls',r'(?i)lighting|install lights'),
('Commissioning / testing',r'(?i)Cx|energiz|start.?up|testing|QA/QC|punch|finals|TAB|MEG'),('Medium voltage',r'(?i)\bMV\b(?! \d)|MSG'),('Underground / site',r'(?i)underground|in-slab|saw cut|core drill|ductbank|under slab|^electrical$|fiber'),
('Mechanical power wiring',r'(?i)fan wall|CDU|chiller|pump|ADC|lineup|control wire|for controls|control wires|Pull/Term/Startup|pipe supports|tie-in'),
('Overhead raceway, hangers, tray',r'(?i)overhead|OH |hanger|steel|tray|raceway|conduit'),('Branch, receptacles, in-wall',r'(?i)wall|trim|device|ceiling grid|rough'),('Equipment set and connect',r'(?i)^set |skid|install equip|panel ?board|layout|isolator|batter'),('Low voltage conduit and feeders',r'(?i)pull|term|connection|feeder|LBB'),('Admin and support rooms',r'(?i)support|office')]
C=collections.Counter();CG=collections.defaultdict(collections.Counter);un=collections.Counter();R=collections.Counter()
for a in n.activities:
    h=a.planned_labor_units or 0
    if not h:continue
    i=a.activity_id
    if i.startswith('MDC2.IND'):R['Indirect ahead' if not i.startswith('MDC2.IND.6') else 'GC ahead']+=h;continue
    if i.startswith('MDC2.REC'):R[re.sub(' - .*','',a.name)]+=h;continue
    if G.get(i)=='prefab':R['Prefab activities']+=h;continue
    k=next((f for f,p in V if re.search(p,a.name)),None)
    if not k:un[a.name]+=h;k='other'
    C[k]+=h;CG[k][G.get(i)]+=h
print({k:round(v) for k,v in R.items()});print('direct activities',sum(C.values()),'+ recorded');print('unmatched',un.most_common(12))
for k in dict.fromkeys([f for f,_ in FAM]+[f for f,_ in V]+['other']):print(f'{k:46s} budget {B[k]:8,.0f}  v15 {C[k]:8,.0f}  growth-area {CG[k]["gen"]+CG[k]["hall"]:8,.0f}')
print(sum(B.values()),[k for k in B if '??' in k])
