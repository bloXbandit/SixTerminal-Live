"""MDC2 v10: build the JER scope the schedule was missing, and retire the placeholder.

Four families were absent outright and one was thin. Each row here is taken
from the tracker's own All Activities sheet, filtered to what its Electrical
Classification sheet calls JER scope: the tracker's activity id, its name and
its duration, not anything invented.

  Galleries        GL 101 102 201 202 203 204, east and west, plus the EQP
                   pull and terminate sets
  HV rooms         HV 101 102 103 104 105 and HVR 101-R
  Site utilities   fiber and MV ductbanks, north and south
  Roof MEP         core drilling, feeders to the ADCs, cable tray, load banks
                   and lightning protection
  Data halls       the east and west detail, where this file had one row set
                   per phase

Logic follows the same convention the rest of the file uses: within a room the
id suffix is the sequence. Each group's first row is pinned to the start the
tracker gives it, so Holder's intent is preserved, and each group's last row
feeds that phase's Level 3 Commissioning start. Rows the tracker reports
complete or in progress carry those dates where they fall on or before the
data date.

The hours these rows bring are then taken back out of the Direct Scope Not Yet
Detailed placeholder, pro rata across its bars, so the total stays on the
605,446 h baseline and the placeholder shrinks as real scope replaces it.
"""
import sys, re, collections, copy, datetime as dt
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates, ResourceAssignment
from openpyxl import load_workbook

SRC, DST, XLS = sys.argv[1], sys.argv[2], sys.argv[3]
H = 10.0; RATE = 98.07; CAL = 8.0; CAP = 0.90
FAMILY = r'GL ?\d{3}|GAL|\.HV\.|HVR|\.UTLI\.|\.ROOF\.|DH ?\d{3}'

CREW = [
    # the tracker marks a couple of finishing rows electrical that are not
    # ours, so they stay at zero rather than borrow a crew
    (r'install misc\. plumbing|plumbing|hang ?/ ?tape|final paint',  0),
    (r'set fan wal|set cdus',                                    4),
    (r'install electrical oh/fire alarm|oh rough in electrical|'
     r'oh branch electrical|install electrical overhead',        8),
    (r'electrical pulls and final connection|pulls electrical',  8),
    (r'pull from edp.*fan wal',                                  8),
    (r'term from edp.*fan wall',                                 6),
    (r'pull from edp.*cdu|pull from skid',                       6),
    (r'term from edp.*cdu|term from skid',                       4),
    (r'electrical terminations and controls',                    6),
    (r'mep overhead hangers|install hangers and double strut',   6),
    (r'cable tray install|install cable tray',                   6),
    (r'install lighting/devices|install lighting',               6),
    (r'install fiber ductbank|install mv ductbank',              6),
    (r"install electrical feeders to adc",                       6),
    (r'install lightning protection|install lightning',          4),
    (r'install in-?wall mep|install mep in-wall|electrical rough-in', 4),
    (r'install ceiling grid devices',                            6),
    (r'set edps|set gis|set msb|set lb-|set cb-',                4),
    (r'device trim out',                                         4),
    (r'pull control wires',                                      4),
    (r'core drill penetrations',                                 3),
    (r'testing and inspectio',                                   3),
    (r'start ups of equipment',                                  3),
    (r'ready to energize',                                       2),
    (r'create punchlist',                                        2),
]
CX = {'PH1':'MDC2.MIL.PH1.1000','PH2':'MDC2.MIL.PH2.9000','PH3':'MDC2.MIL.PH3.9000'}
BRANCH = {'PH1':'Phase 1','PH2':'Phase 2','PH3':'Phase 3'}

def D(x):
    try: return dt.date.fromisoformat(str(x)[:10])
    except Exception: return None
def wd(a, b):
    n, c = 0, a
    while c < b:
        c += dt.timedelta(days=1)
        if c.weekday() < 5: n += 1
    return n

def main():
    wb = load_workbook(XLS, data_only=True)
    cls = {}
    for r in list(wb['Electrical Classification'].values)[1:]:
        if r and r[0]: cls[str(r[0]).strip()] = (str(r[1]).strip().upper() if r[1] else '')
    src = []
    for r in list(wb['All Activities'].values)[1:]:
        if not r or not r[0] or str(r[0]).strip() == 'Activity ID': continue
        i = str(r[0]).strip()
        e = cls.get(i, str(r[9] or '').strip().upper())
        if e != 'YES': continue
        if not re.search(FAMILY, i + ' ' + str(r[3] or ''), re.I): continue
        src.append({'id': i, 'name': re.sub(r'\s+', ' ', str(r[1] or '')).strip(),
                    'dur': float(r[5] or 0), 'start': D(r[6]), 'finish': D(r[7]),
                    'status': str(r[8] or '')})
    print(f'tracker rows to build: {len(src)}, {sum(x["dur"] for x in src):,.0f} days')

    p = load_xml(SRC)
    DD = D(p.data_date)
    byid = {a.activity_id: a for a in p.activities}
    W = {w.uid: w for w in p.wbs_nodes}
    root = next(w for w in p.wbs_nodes if w.parent_uid is None or w.parent_uid not in W)
    bycode = {}
    for w in p.wbs_nodes:
        if w.code: bycode[str(w.code)] = w
    byname = {}
    for w in p.wbs_nodes: byname.setdefault(w.name, w)

    clash = [x for x in src if x['id'] in byid]
    print(f'ids that already exist here, skipped: {len(clash)}')
    src = [x for x in src if x['id'] not in byid]

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    fin0 = max((a.early_finish or '' for a in p.activities))
    tot0 = sum(a.planned_labor_units or 0 for a in p.activities)

    nextW = max(int(w.uid) for w in p.wbs_nodes if str(w.uid).isdigit()) + 1
    nextA = max(int(a.uid) for a in p.activities if str(a.uid).isdigit()) + 1
    nextR = max(int(r.uid) for r in p.relations if str(r.uid).isdigit()) + 1
    tmplA = next(a for a in p.activities if a.activity_type == 'Task Dependent')
    tmplW = next(w for w in p.wbs_nodes if w.parent_uid == root.uid)
    tmplR = p.relations[0]
    nodes = {}
    def node(code, name, parent, seq):
        nonlocal nextW
        if code in nodes: return nodes[code]
        if code in bycode: nodes[code] = bycode[code]; return nodes[code]
        w = copy.deepcopy(tmplW); w.uid = str(nextW); nextW += 1
        w.code = code; w.name = name[:100]; w.parent_uid = parent.uid; w.sequence_num = seq
        p.wbs_nodes.append(w); nodes[code] = w; return w

    def phase_of(i):
        m = re.match(r'MDC2\.(PH[123])\.', i)
        return m.group(1) if m else None
    def group_of(i):
        return i.rsplit('.', 1)[0]
    def famlabel(i):
        if '.UTLI.' in i: return ('MDC2.UTLI', 'Site Utilities - Ductbanks (JER)')
        if '.ROOF.' in i: return ('MDC2.ROOFMEP', 'Roof MEP - Electrical (JER)')
        if re.search(r'GL ?\d{3}|GAL', i, re.I): return (None, 'Galleries')
        if re.search(r'\.HV\.|HVR', i): return (None, 'HV Rooms')
        if re.search(r'DH ?\d{3}', i, re.I): return (None, 'Data Halls - East / West')
        return (None, 'Other')

    def crew(name):
        n = name.lower()
        for pat, c in CREW:
            if re.search(pat, n): return c
        return None

    groups = collections.defaultdict(list)
    for x in src: groups[group_of(x['id'])].append(x)
    for k in groups:
        groups[k].sort(key=lambda x: int(x['id'].rsplit('.', 1)[1])
                       if x['id'].rsplit('.', 1)[1].isdigit() else 0)

    made = []; nocrew = []
    for gk, rows in sorted(groups.items()):
        ph = phase_of(gk)
        top, lab = famlabel(gk)
        if top:
            parent = node(top, lab, root, 8500)
        else:
            pb = byname.get(BRANCH.get(ph, ''), root)
            parent = node(f'{gk.replace(".", "-")}-FAM', lab, pb, 500)
        gnode = node(gk, gk.split('.')[-1], parent, 10)
        for x in rows:
            c = crew(x['name'])
            if c is None: nocrew.append(x); c = 0
            days = max(1, round(x['dur'])) if x['dur'] else 1
            a = copy.deepcopy(tmplA); a.uid = str(nextA); nextA += 1
            a.activity_id = x['id']; a.name = x['name'][:120]; a.wbs_uid = gnode.uid
            a.activity_type = 'Task Dependent'
            a.planned_duration = days * CAL
            a.actual_duration = 0.0; a.remaining_duration = days * CAL
            a.status = 'Not Started'; a.percent_complete = 0.0
            a.planned_start = a.planned_finish = None
            a.actual_start = a.actual_finish = None
            a.early_start = a.early_finish = a.late_start = a.late_finish = None
            a.total_float = a.free_float = None
            a.is_critical = a.is_longest_path = False
            a.constraint_type = a.constraint_date = None; a.notes = None
            h = round(c * H * days, 1)
            a.planned_labor_units = h
            a.actual_labor_units = 0.0; a.remaining_labor_units = h
            # the tracker's own progress, where it lands on or before the data date
            st, fi = x['start'], x['finish']
            if 'Complete' in x['status'] and fi and fi <= DD:
                a.status = 'Completed'; a.percent_complete = 100.0
                a.actual_start = (st or fi).isoformat(); a.actual_finish = fi.isoformat()
                a.actual_duration = a.planned_duration; a.remaining_duration = 0.0
                a.actual_labor_units = h; a.remaining_labor_units = 0.0
            elif 'In Progress' in x['status'] and st and st <= DD:
                total = max(1, wd(st, fi or DD) + 1)
                gone = max(1, min(int(total * CAP), wd(st, DD) + 1))
                pct = round(gone / total * 100.0, 1)
                a.status = 'In Progress'; a.percent_complete = pct
                a.actual_start = st.isoformat()
                a.actual_duration = round(gone * CAL, 1)
                a.remaining_duration = round(max(0.0, a.planned_duration - a.actual_duration), 1)
                a.actual_labor_units = round(h * pct / 100.0, 2)
                a.remaining_labor_units = round(h - a.actual_labor_units, 2)
            a.udfs = {'Number of Electricians': str(c),
                      'Comments': (f'JER scope added from the MDC2 tracker, where it is '
                                   f'classified as electrical and this schedule carried no '
                                   f'row for it. Tracker id {x["id"]}, duration {x["dur"]:.0f} '
                                   f'days, status {x["status"]}.')[:248]}
            p.activities.append(a); byid[a.activity_id] = a; made.append((a, x))
    print(f'activities created {len(made)} in {len(groups)} room groups')
    print(f'rows with no crew rule, left at zero: {len(nocrew)}')
    for x in nocrew[:6]: print(f'   {x["id"]:26} {x["name"][:50]}')

    # ---- logic
    have = {(r.predecessor_uid, r.successor_uid) for r in p.relations}
    fwd = collections.defaultdict(set)
    for r in p.relations: fwd[r.predecessor_uid].add(r.successor_uid)
    def reaches(s, d):
        seen = {s}; stack = [s]
        while stack:
            x = stack.pop()
            for y in fwd.get(x, ()):
                if y == d: return True
                if y not in seen: seen.add(y); stack.append(y)
        return False
    nties = 0; refused = 0
    def tie(a, b, typ='Finish to Start', lag=0.0):
        nonlocal nextR, nties, refused
        if a is None or b is None or a.uid == b.uid: return
        if (a.uid, b.uid) in have: return
        if reaches(b.uid, a.uid): refused += 1; return
        r = copy.deepcopy(tmplR); r.uid = str(nextR); nextR += 1
        r.predecessor_uid = a.uid; r.successor_uid = b.uid; r.type = typ; r.lag = lag
        p.relations.append(r); have.add((a.uid, b.uid)); fwd[a.uid].add(b.uid); nties += 1

    pinned = 0
    for gk, rows in sorted(groups.items()):
        acts = [byid[x['id']] for x in rows if x['id'] in byid]
        for i in range(len(acts) - 1):
            tie(acts[i], acts[i+1])
        head = acts[0]
        hx = next((x for x in rows if x['id'] == head.activity_id), None)
        if hx and hx['start'] and not head.actual_start:
            head.constraint_type = 'Start On or After'
            head.constraint_date = max(hx['start'], DD).isoformat()
            pinned += 1
        tie(byid.get('MDC2.MIL.1390'), head)
        ph = phase_of(gk)
        m = byid.get(CX.get(ph or '', 'MDC2.MIL.PH1.1000'))
        tie(acts[-1], m)
    print(f'ties added {nties}, refused as loop closing {refused}, '
          f'group heads pinned to the tracker start {pinned}')

    # ---- take the hours back out of the placeholder
    add_h = sum(a.planned_labor_units or 0 for a, _ in made)
    und = [a for a in p.activities if (a.activity_id or '').startswith('MDC2.UND.')
           and (a.planned_labor_units or 0) > 0]
    und_h = sum(a.planned_labor_units for a in und)
    print(f'\nreal scope adds {add_h:,.0f} h; placeholder holds {und_h:,.0f} h')
    assert add_h < und_h, 'the real rows exceed the placeholder, rebalance by hand'
    keep = (und_h - add_h) / und_h
    for a in und:
        a.planned_labor_units = round(a.planned_labor_units * keep, 1)
        a.actual_labor_units = 0.0
        a.remaining_labor_units = a.planned_labor_units
        men = max(1, round(a.planned_labor_units / (H * max(1, (a.planned_duration or CAL) / CAL))))
        a.udfs = dict(a.udfs or {}); a.udfs['Number of Electricians'] = str(men)
    print(f'placeholder scaled to {keep*100:.1f}% of itself, now '
          f'{sum(a.planned_labor_units for a in und):,.0f} h')

    # ---- assignments
    res = p.resources[0]
    p.resource_assignments = []
    n = 1
    for a in p.activities:
        h = a.planned_labor_units or 0
        if h <= 0: continue
        ah = a.actual_labor_units or 0
        p.resource_assignments.append(ResourceAssignment(
            uid=str(90000 + n), activity_uid=a.uid, resource_uid=res.uid,
            planned_units=h, actual_units=ah, remaining_units=round(h - ah, 2),
            planned_cost=round(h * RATE, 2), actual_cost=round(ah * RATE, 2),
            rate=RATE, role_uid=None, extras={}))
        n += 1

    # cycles
    g = collections.defaultdict(list)
    for r in p.relations: g[r.predecessor_uid].append(r.successor_uid)
    idx={};low={};on={};st=[];cnt=[0];bad=[]
    for rt in list(g):
        if rt in idx: continue
        work=[(rt,iter(g[rt]))]; idx[rt]=low[rt]=cnt[0]; cnt[0]+=1; st.append(rt); on[rt]=True
        while work:
            x,it=work[-1]; adv=False
            for w in it:
                if w not in idx:
                    idx[w]=low[w]=cnt[0]; cnt[0]+=1; st.append(w); on[w]=True
                    work.append((w,iter(g[w]))); adv=True; break
                elif on.get(w): low[x]=min(low[x],idx[w])
            if adv: continue
            work.pop()
            if work: low[work[-1][0]]=min(low[work[-1][0]],low[x])
            if low[x]==idx[x]:
                comp=[]
                while True:
                    w=st.pop(); on[w]=False; comp.append(w)
                    if w==x: break
                if len(comp)>1: bad.append(comp)
    print(f'cycles: {len(bad)}')
    assert not bad

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    tot = sum(a.planned_labor_units or 0 for a in p.activities)
    ra = sum(x.planned_units or 0 for x in p.resource_assignments)
    fin = max((a.early_finish or '' for a in p.activities))
    print(f'\nhours {tot0:,.0f} -> {tot:,.0f}   assignments {ra:,.0f}   agree {abs(tot-ra)<2}')
    print(f'activities {len(p.activities):,}  relations {len(p.relations):,}  '
          f'wbs {len(p.wbs_nodes):,}')
    print(f'finish {fin0} -> {fin}')
    for mid in ('MDC2.MIL.PH1.1060','MDC2.MIL.PH2.9040','MDC2.MIL.PH3.9040'):
        a = byid.get(mid)
        if a: print(f'  {a.name[:40]:42} {a.early_finish}')
    newfin = [a for a, _ in made if a.early_finish]
    if newfin:
        print(f'new rows run {min(a.early_start for a in newfin)} to '
              f'{max(a.early_finish for a in newfin)}')
    write_p6_xml(p, DST)
    print(f'wrote {DST}')

main()
