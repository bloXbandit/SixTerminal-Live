"""Which JER electrical activities does the tracker carry that our schedule does not.

Activity ids do not match between the two, so rows are matched on the room
plus a normalized activity name. The tracker's own 'Electrical Classification'
sheet is the authority on what is JER scope; where it has no entry the 'All
Activities' Electrical? column is used instead.
"""
import sys, collections, re
sys.path.insert(0,'/home/user/SixTerminal-Live')
from openpyxl import load_workbook
from engine.xml_reader import load_xml

XLS, XML = sys.argv[1], sys.argv[2]
wb = load_workbook(XLS, data_only=True)

cls = {}
for r in list(wb['Electrical Classification'].values)[1:]:
    if not r or not r[0]: continue
    cls[str(r[0]).strip()] = (str(r[1]).strip().upper() if r[1] else '')

aa = {}
for r in list(wb['All Activities'].values)[1:]:
    if not r or not r[0] or str(r[0]).strip() == 'Activity ID': continue
    i = str(r[0]).strip()
    aa[i] = {'name': str(r[1] or ''), 'phase': str(r[2] or ''), 'room': str(r[3] or ''),
             'cat': str(r[4] or ''), 'dur': r[5], 'status': str(r[8] or ''),
             'elec': str(r[9] or '').strip().upper()}
for i, v in aa.items():
    v['elec'] = cls.get(i, v['elec'])      # the dedicated sheet wins
el = {i: v for i, v in aa.items() if v['elec'] == 'YES'}
print(f'tracker: {len(aa):,} activities, {len(el):,} classified as JER electrical, '
      f'{sum(float(v["dur"] or 0) for v in el.values()):,.0f} days')

def room_of(i, name, col):
    """room token, from the id, then the name, then the Area / Room column"""
    for pat in (r'\.(?:GN\.)?(?:PH\d\.)?(?:ER|GEN|MV|VR)\.?(\d{3})\.',
                r'\.(?:GN\.)?PH\d\.(\d{3})\.'):
        m = re.search(pat, i)
        if m: return m.group(1)
    m = re.search(r'\b(?:gen|er|mv|valve rm|valve room)\s*(\d{3})\b', name, re.I)
    if m: return m.group(1)
    m = re.search(r'\b(?:gen|er|mv)\s*(\d{3})\b', col or '', re.I)
    if m: return m.group(1)
    m = re.search(r'\b(A\d{1,2})\b', col or '')
    if m: return m.group(1).upper()
    m = re.search(r'\.(A\d{1,2})\.', i)
    if m: return m.group(1).upper()
    for k, tag in (('data hall','DH'),('data cent','DH'),('penthouse','PH'),
                   ('roof','ROOF'),('chiller','CHLR'),('lineup','LUP'),
                   ('line up','LUP'),('site','SITE')):
        if k in (col or '').lower() or k in name.lower(): return tag
    return 'GEN-AREA'

def shape(n):
    n = re.sub(r'\*+', ' ', n or '')
    n = re.sub(r'\s*\([^)]*\)', ' ', n)
    n = re.sub(r'\s*-\s*$', '', n)
    n = re.sub(r'\b(ER|MV|GL|DH|GEN|PH|FL|AREA)\s*\d{1,3}\b', ' ', n, flags=re.I)
    n = re.sub(r'\d+', ' ', n)
    n = re.sub(r'[^a-z ]+', ' ', n.lower())
    n = re.sub(r'\b(the|a|and|of|to|for|s|st|nd|rd|th)\b', ' ', n)
    return re.sub(r'\s+', ' ', n).strip()

p = load_xml(XML)
ours = collections.defaultdict(list)
for a in p.activities:
    ours[(room_of(a.activity_id or '', a.name or '', ''), shape(a.name))].append(a)
oshape = collections.Counter(shape(a.name) for a in p.activities)
print(f'ours: {len(p.activities):,} activities, {len(oshape):,} distinct name shapes')

missing = []; matched = 0
for i, v in el.items():
    k = (room_of(i, v['name'], v['room']), shape(v['name']))
    if k in ours: matched += 1; continue
    missing.append((i, v, k))
print(f'\nmatched to a row we already have: {matched:,}')
print(f'JER electrical in the tracker with no counterpart here: {len(missing):,}'
      f'   {sum(float(v["dur"] or 0) for _, v, _ in missing):,.0f} days')

# group the misses by the kind of work, so this is a scope list not a row dump
g = collections.defaultdict(lambda: [0, 0.0, collections.Counter(), []])
for i, v, k in missing:
    e = g[k[1]]
    e[0] += 1; e[1] += float(v['dur'] or 0); e[2][v['phase'] or 'unassigned'] += 1
    if len(e[3]) < 2: e[3].append((i, v['name'][:44], v['room']))
print(f'\ndistinct kinds of missing work: {len(g)}')
print(f'\n{"rows":>5} {"days":>7}  kind of work / where')
for k, e in sorted(g.items(), key=lambda x: -x[1][1])[:45]:
    ph = ', '.join(f'{a} x{b}' for a, b in e[2].most_common(3))
    print(f'{e[0]:>5} {e[1]:>7,.0f}  {k[:48]:50} {ph[:40]}')
    for s in e[3][:1]:
        print(f'                   e.g. {s[0]:26} {s[1]:46} room {s[2][:18]}')

# and the reverse: do we carry electrical scope the tracker does not
tk = {(room_of(i, v['name'], v['room']), shape(v['name'])) for i, v in aa.items()}
extra = collections.Counter()
for a in p.activities:
    if (a.activity_id or '').startswith(('MDC2.IND.', 'MDC2.UND.', 'MDC2.FA.')): continue
    k = (room_of(a.activity_id or '', a.name or '', ''), shape(a.name))
    if k not in tk: extra[shape(a.name)] += 1
print(f'\nrows we carry that the tracker has no counterpart for: {sum(extra.values())}')
for k, v in extra.most_common(12): print(f'   {v:4}  {k[:58]}')
