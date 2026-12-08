"""MDC2 v12: embed the remaining JER scope in the rooms and delete the placeholder.

The Direct Scope Not Yet Detailed WBS was a balancing figure, put in to
reconcile to the estimators' 605,446 h before the missing scope had been
identified. It is not scope and it does not belong in a schedule once the
scope can be named, so it goes here.

What gets built is what the MDC2 tracker classifies as JER electrical, is not
in this file, and is not simply the tracker's own wording for a row we already
carry. The rooms whose sequences we already hold in full are excluded on that
basis: our MV rooms carry 26 rows against the tracker's 7, our generator and
electrical rooms likewise, so 'Pull Feeders From MSB to LBB' is our 'Pull LBB
to MSB' and not a second activity. The tracker's .CX. and .MIL. rows are
excluded too, since every one of them already exists here under CO.CL or MIL.

That leaves the slab and underground detail, the CUP line-up wire pulls and
terminations, the ERR rooms, the admin offices and the punchlist, none of
which this schedule had a row for.

The total is allowed to land where it lands rather than be forced back to the
baseline.
"""
import sys, re, collections, copy, datetime as dt
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates, ResourceAssignment
from openpyxl import load_workbook

SRC, DST, XLS = sys.argv[1], sys.argv[2], sys.argv[3]
H = 10.0; RATE = 98.07; CAL = 8.0; CAP = 0.90
# rooms we already carry in full, where the tracker is only worded differently
COVERED = re.compile(r'^MDC2\.(GN\.PH\d\.\d{3}|PH\d\.(MV|ER)\.\d{3}|PH\d\.(GL|GAL|DH|HV|HVR)\w*)\.')
# already here under CO.CL and MIL
DUPE = re.compile(r'^MDC2\.(PH\d\.CX|MIL)\.')

CREW = [
    (r'install oh electrical/fire alarm|oh rough in electrical',  8),
    (r'electrical pulls and final connections',                   8),
    (r'office overhead electrical',                               6),
    (r'install hangers and supports',                             6),
    (r'electrical terminations and controls',                     6),
    (r'install in-?slab electrical',                              4),
    (r'install underground (deep|shallow)',                       4),
    (r'pull wire to (chiller|pumps)',                             4),
    (r'install power piping branch tie',                          4),
    (r'wal+ rough in|install mep in-?wall|office in wall',        4),
    (r'device trim out|office trim out|set electrical skids',     4),
    (r'terminate wire',                                           3),
    (r'saw cut|core drill|sleeve electrical conduits',            3),
    (r'start ?ups? of equipment',                                 3),
    (r'testing and inspection',                                   3),
    (r'create punchlist|ready to energize',                       2),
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
        if cls.get(i, str(r[9] or '').strip().upper()) != 'YES': continue
        src.append({'id': i, 'name': re.sub(r'\s+', ' ', str(r[1] or '')).strip(),
                    'dur': float(r[5] or 0), 'start': D(r[6]), 'finish': D(r[7]),
                    'status': str(r[8] or '')})

    p = load_xml(SRC)
    DD = D(p.data_date)
    byid = {a.activity_id: a for a in p.activities}
    W = {w.uid: w for w in p.wbs_nodes}
    root = next(w for w in p.wbs_nodes if w.parent_uid is None or w.parent_uid not in W)
    byname = {}
    for w in p.wbs_nodes: byname.setdefault(w.name, w)
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    fin0 = max((a.early_finish or '' for a in p.activities))
    tot0 = sum(a.planned_labor_units or 0 for a in p.activities)

    n_here = sum(1 for x in src if x['id'] in byid)
    n_cov  = sum(1 for x in src if x['id'] not in byid and COVERED.match(x['id']))
    n_dup  = sum(1 for x in src if x['id'] not in byid and not COVERED.match(x['id'])
                 and DUPE.match(x['id']))
    todo = [x for x in src if x['id'] not in byid and not COVERED.match(x['id'])
            and not DUPE.match(x['id'])]
    print(f'tracker JER electrical {len(src)}')
    print(f'  already in this file by id          {n_here}')
    print(f'  in a room we carry in full already  {n_cov}')
    print(f'  commissioning and milestone dupes   {n_dup}')
    print(f'  to build                            {len(todo)}   '
          f'{sum(x["dur"] for x in todo):,.0f} days')

    nextW = max(int(w.uid) for w in p.wbs_nodes if str(w.uid).isdigit()) + 1
    nextA = max(int(a.uid) for a in p.activities if str(a.uid).isdigit()) + 1
    nextR = max(int(r.uid) for r in p.relations if str(r.uid).isdigit()) + 1
    tmplA = next(a for a in p.activities if a.activity_type == 'Task Dependent')
    tmplW = next(w for w in p.wbs_nodes if w.parent_uid == root.uid)
    tmplR = p.relations[0]
    nodes = {}
    bycode = {str(w.code): w for w in p.wbs_nodes if w.code}
    def node(code, name, parent, seq):
        nonlocal nextW
        if code in nodes: return nodes[code]
        if code in bycode: nodes[code] = bycode[code]; return nodes[code]
        w = copy.deepcopy(tmplW); w.uid = str(nextW); nextW += 1
        w.code = code[:40]; w.name = name[:100]; w.parent_uid = parent.uid
        w.sequence_num = seq
        p.wbs_nodes.append(w); nodes[code] = w; return w

    def phase_of(i):
        m = re.match(r'MDC2\.(PH[123])\.', i)
        return m.group(1) if m else None
    def label(i):
        if re.match(r'MDC2\.ST\.', i): return ('MDC2.SLABELEC', 'Slab and Underground Electrical (JER)')
        if re.search(r'\.CUP\.', i):   return ('MDC2.CUPELEC', 'CUP Line-Up Electrical (JER)')
        if re.search(r'ERR\d', i):     return (None, 'ERR Rooms')
        if re.search(r'\.ADM\.', i):   return (None, 'Admin Offices')
        if re.search(r'CLOUT', i):     return (None, 'Closeout')
        return ('MDC2.MISCELEC', 'Other JER Electrical')
    def crew(n):
        n = n.lower()
        for pat, c in CREW:
            if re.search(pat, n): return c
        return None

    groups = collections.defaultdict(list)
    for x in todo: groups[x['id'].rsplit('.', 1)[0]].append(x)
    for k in groups:
        groups[k].sort(key=lambda x: int(x['id'].rsplit('.', 1)[1])
                       if x['id'].rsplit('.', 1)[1].isdigit() else 0)

    made = []; nocrew = []
    for gk, rws in sorted(groups.items()):
        ph = phase_of(gk); top, lab = label(gk)
        parent = node(top, lab, root, 8600) if top else \
                 node(f'{gk.replace(".", "-")}-F', lab, byname.get(BRANCH.get(ph, ''), root), 600)
        gnode = node(gk, gk.split('.')[-1], parent, 10)
        for x in rws:
            c = crew(x['name'])
            if c is None: nocrew.append(x); c = 0
            days = max(1, round(x['dur'])) if x['dur'] else 1
            a = copy.deepcopy(tmplA); a.uid = str(nextA); nextA += 1
            a.activity_id = x['id']; a.name = (x['name'] or x['id'])[:120]
            a.wbs_uid = gnode.uid; a.activity_type = 'Task Dependent'
            a.planned_duration = a.remaining_duration = days * CAL
            a.actual_duration = 0.0
            a.status = 'Not Started'; a.percent_complete = 0.0
            a.planned_start = a.planned_finish = None
            a.actual_start = a.actual_finish = None
            a.early_start = a.early_finish = a.late_start = a.late_finish = None
            a.total_float = a.free_float = None
            a.is_critical = a.is_longest_path = False
            a.constraint_type = a.constraint_date = None; a.notes = None
            h = round(c * H * days, 1)
            a.planned_labor_units = h; a.actual_labor_units = 0.0
            a.remaining_labor_units = h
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
                      'Comments': (f'JER scope from the MDC2 tracker that this schedule had no '
                                   f'row for. Tracker id {x["id"]}, {x["dur"]:.0f} days, '
                                   f'status {x["status"]}.')[:248]}
            p.activities.append(a); byid[a.activity_id] = a; made.append(a)
    print(f'\nbuilt {len(made)} activities in {len(groups)} groups, '
          f'{sum(a.planned_labor_units or 0 for a in made):,.0f} h')
    print(f'no crew rule, left at zero: {len(nocrew)}')
    for x in nocrew[:6]: print(f'   {x["id"]:26} {x["name"][:52]}')

    # logic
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
    nt = [0, 0]
    def tie(a, b):
        nonlocal nextR
        if a is None or b is None or a.uid == b.uid: return
        if (a.uid, b.uid) in have: return
        if reaches(b.uid, a.uid): nt[1] += 1; return
        r = copy.deepcopy(tmplR); r.uid = str(nextR); nextR += 1
        r.predecessor_uid = a.uid; r.successor_uid = b.uid
        r.type = 'Finish to Start'; r.lag = 0.0
        p.relations.append(r); have.add((a.uid, b.uid)); fwd[a.uid].add(b.uid); nt[0] += 1
    pinned = 0
    for gk, rws in sorted(groups.items()):
        acts = [byid[x['id']] for x in rws if x['id'] in byid]
        for i in range(len(acts) - 1): tie(acts[i], acts[i+1])
        head = acts[0]
        hx = rws[0]
        if hx['start'] and not head.actual_start:
            head.constraint_type = 'Start On or After'
            head.constraint_date = max(hx['start'], DD).isoformat(); pinned += 1
        tie(byid.get('MDC2.MIL.1390'), head)
        tie(acts[-1], byid.get(CX.get(phase_of(gk) or '', 'MDC2.MIL.PH1.1000')))
    print(f'ties added {nt[0]}, refused as loop closing {nt[1]}, heads pinned {pinned}')

    # ---- delete the placeholder
    und = [a for a in p.activities if (a.activity_id or '').startswith('MDC2.UND.')]
    und_h = sum(a.planned_labor_units or 0 for a in und)
    uids = {a.uid for a in und}
    p.activities = [a for a in p.activities if a.uid not in uids]
    p.relations = [r for r in p.relations
                   if r.predecessor_uid not in uids and r.successor_uid not in uids]
    dead = {w.uid for w in p.wbs_nodes if str(w.code or '').startswith('MDC2.UND')}
    p.wbs_nodes = [w for w in p.wbs_nodes if w.uid not in dead]
    print(f'\nplaceholder deleted: {len(und)} bars, {und_h:,.0f} h')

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
    ind = sum(a.planned_labor_units or 0 for a in p.activities
              if (a.activity_id or '').startswith('MDC2.IND.'))
    print(f'\nhours {tot0:,.0f} -> {tot:,.0f}   assignments {ra:,.0f}   agree {abs(tot-ra)<2}')
    print(f'  real activities {tot-ind:,.0f} h   indirect {ind:,.0f} h   placeholder 0')
    print(f'  estimators baseline 605,446 h, so {tot-605446:+,.0f} h against it')
    print(f'activities {len(p.activities):,}  relations {len(p.relations):,}')
    print(f'finish {fin0} -> {max((a.early_finish or "" for a in p.activities))}')
    for mid in ('MDC2.MIL.PH1.1060','MDC2.MIL.PH2.9040','MDC2.MIL.PH3.9040'):
        a = byid.get(mid)
        if a: print(f'  {a.name[:40]:42} {a.early_finish}')
    write_p6_xml(p, DST)
    print(f'wrote {DST}')

main()
