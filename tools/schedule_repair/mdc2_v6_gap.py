"""MDC2 v6: close the gap to the estimators' 605,446 h baseline.

Direct field labour loads to 307,780 h. That is 51% of the baseline, where
MDC3 sits at 77%. The difference is granularity, not crew sizes: MDC3 carries
5,038 activities for the same building and MDC2 carries 2,415, so a lot of the
room by room work MDC3 spells out has no row here at all.

So the gap is split two ways rather than dumped in one place:

  Indirect / Support Labour     the same five families and the same share of
                                the total that MDC3 carries, 23.1%
  Direct Scope Not Yet Detailed the balance, spread across the phases in
                                proportion to the direct hours each phase
                                already carries

Both are cut into monthly bars weighted by the baseline curve, and only across
the weeks from the data date forward: a Start On or After constraint cannot put
work in the past, so weighting against elapsed weeks would pile every back
dated bar onto the data date.
"""
import sys, re, collections, copy, datetime as dt
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates, ResourceAssignment
import openpyxl

SRC, DST, CURVE = sys.argv[1], sys.argv[2], sys.argv[3]
TARGET = 605446.0
H = 10.0
RATE = 98.07
CAL = 8.0
INDIRECT_SHARE = 139833.0 / 605707.0      # what MDC3 carries
FAMILIES = [('Field Supervision (Foreman, General Foreman, PM)', 88738),
            ('Material Handling and Safety',                     73900),
            ('QA / QC',                                          25308),
            ('New Hire Training and Onboarding',                 10892),
            ('BIM / VDC Support',                                 2174)]
MO = {m: i+1 for i, m in enumerate(['January','February','March','April','May','June',
      'July','August','September','October','November','December'])}

def main():
    ws = openpyxl.load_workbook(CURVE, data_only=True)['Sheet1']
    wk = []
    for r in list(ws.values)[3:]:
        if not r or not r[0]: continue
        try: d = dt.date(int(r[0]), MO[str(r[2])], int(r[3]))
        except Exception: continue
        try: b = float(r[4] or 0)
        except Exception: b = 0.0
        wk.append((d, b))
    wk.sort()
    base_all = sum(b for _, b in wk)

    p = load_xml(SRC)
    DD = dt.date.fromisoformat(str(p.data_date)[:10])
    wk = [(d, b) for d, b in wk if d >= DD]
    base_tot = sum(b for _, b in wk)
    q = collections.defaultdict(float)
    for d, b in wk: q[(d.year, d.month)] += b
    months = [k for k in sorted(q) if q[k] > 0]
    print(f'baseline {base_all:,.0f} h over 86 weeks; {base_tot:,.0f} h in the '
          f'{len(wk)} weeks from the data date {DD} forward, across {len(months)} months')

    # The schedule already has a shape of its own. Weighting the gap by the
    # baseline shape as well amplifies the peak the schedule already has
    # instead of following the baseline. So weight by the residual: what the
    # baseline wants in a month, less what the schedule already puts there,
    # floored at zero. The gap then fills the dips.
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    def D(x):
        try: return dt.date.fromisoformat(str(x)[:10])
        except Exception: return None
    have_m = collections.defaultdict(float)
    for a in p.activities:
        h = a.planned_labor_units or 0
        if h <= 0: continue
        s0 = D(a.actual_start) or D(a.early_start)
        e0 = D(a.actual_finish) or D(a.early_finish) or s0
        if not s0: continue
        if not e0 or e0 < s0: e0 = s0
        dys = [d for d in (s0 + dt.timedelta(n) for n in range((e0 - s0).days + 1))
               if d.weekday() < 5] or [s0]
        per = h / len(dys)
        for d in dys: have_m[(d.year, d.month)] += per
    resid = {k: max(0.0, q[k] - have_m.get(k, 0.0)) for k in months}
    rtot = sum(resid.values())
    print(f'\nbaseline wants {sum(q[k] for k in months):,.0f} h in those months and the '
          f'schedule already places {sum(have_m.get(k,0) for k in months):,.0f} h there')
    print(f'residual to fill {rtot:,.0f} h')
    if rtot > 0:
        q = {k: resid[k] for k in months}
        base_tot = rtot
        months = [k for k in months if q[k] > 0]
        print(f'gap bars weighted by residual across {len(months)} months')

    cur = sum(a.planned_labor_units or 0 for a in p.activities)
    gap = TARGET - cur
    ind_tot = round(TARGET * INDIRECT_SHARE, 0)
    dir_tot = round(gap - ind_tot, 0)
    print(f'\nschedule now {cur:,.0f} h, target {TARGET:,.0f} h, gap {gap:,.0f} h')
    print(f'  indirect and support  {ind_tot:>10,.0f} h  ({ind_tot/TARGET*100:.1f}% of total, '
          f'MDC3 carries {INDIRECT_SHARE*100:.1f}%)')
    print(f'  direct not detailed   {dir_tot:>10,.0f} h')
    assert dir_tot > 0

    # phase weights from the direct hours each phase already carries
    def phase_of_id(i):
        m = re.match(r'MDC2\.(PH[123])\.', i or '')
        if m: return m.group(1)
        m = re.match(r'MDC2\.(GEN|MV|ROOF|FA)\.', i or '')
        return 'SHARED' if m else None
    pw = collections.Counter()
    for a in p.activities:
        h = a.planned_labor_units or 0
        if h <= 0: continue
        k = phase_of_id(a.activity_id)
        if k: pw[k] += h
    tw = sum(pw.values())
    print('\nphase weights from loaded direct hours:')
    for k in sorted(pw): print(f'   {k:8} {pw[k]:>10,.0f} h   {pw[k]/tw*100:5.1f}%')

    W = {w.uid: w for w in p.wbs_nodes}
    root = next(w for w in p.wbs_nodes if w.parent_uid is None or w.parent_uid not in W)
    nextW = max(int(w.uid) for w in p.wbs_nodes if str(w.uid).isdigit()) + 1
    nextA = max(int(a.uid) for a in p.activities if str(a.uid).isdigit()) + 1
    nextR = max(int(r.uid) for r in p.relations if str(r.uid).isdigit()) + 1
    ids = {a.activity_id for a in p.activities}
    tmplA = next(a for a in p.activities if a.activity_type == 'Task Dependent')
    tmplW = next(w for w in p.wbs_nodes if w.parent_uid == root.uid)
    tmplM = next(a for a in p.activities if (a.activity_type or '').startswith('Finish Mile'))
    tmplR = p.relations[0]
    nodes = {}
    def node(code, name, parent, seq):
        nonlocal nextW
        if code in nodes: return nodes[code]
        w = copy.deepcopy(tmplW); w.uid = str(nextW); nextW += 1
        w.code = code; w.name = name; w.parent_uid = parent.uid; w.sequence_num = seq
        p.wbs_nodes.append(w); nodes[code] = w; return w

    def wd(a, b):
        n, c = 0, a
        while c < b:
            c += dt.timedelta(days=1)
            if c.weekday() < 5: n += 1
        return n
    def mspan(y, mm):
        s = dt.date(y, mm, 1)
        e = dt.date(y + (1 if mm == 12 else 0), 1 if mm == 12 else mm + 1, 1) - dt.timedelta(days=1)
        return max(s, DD), e

    made = []
    def bar(aid, name, wbs, s, e, hrs, note):
        nonlocal nextA
        days = max(1, wd(s, e))
        men = max(1, round(hrs / (H * days)))
        a = copy.deepcopy(tmplA); a.uid = str(nextA); nextA += 1
        while aid in ids: aid += 'x'
        ids.add(aid)
        a.activity_id = aid; a.name = name; a.wbs_uid = wbs.uid
        a.activity_type = 'Task Dependent'
        a.planned_duration = a.remaining_duration = days * CAL
        a.actual_duration = 0.0
        a.status = 'Not Started'; a.percent_complete = 0.0
        a.planned_labor_units = a.remaining_labor_units = hrs
        a.actual_labor_units = 0.0
        a.planned_start = a.planned_finish = None
        a.actual_start = a.actual_finish = None
        a.early_start = a.early_finish = a.late_start = a.late_finish = None
        a.total_float = a.free_float = None
        a.is_critical = a.is_longest_path = False
        a.constraint_type = 'Start On or After'; a.constraint_date = s.isoformat()
        a.notes = None
        a.udfs = {'Number of Electricians': str(men), 'Comments': note[:248]}
        p.activities.append(a); made.append(a); return a

    # ---- indirect and support
    ind = node('MDC2.IND', 'Indirect / Support Labour (JER)', root, 9000)
    fam_tot = sum(h for _, h in FAMILIES)
    for fi, (nm, w0) in enumerate(FAMILIES):
        tot = ind_tot * w0 / fam_tot
        fn = node(f'MDC2.IND.{fi+1}', nm, ind, (fi + 1) * 10)
        for y, mm in months:
            hrs = round(tot * q[(y, mm)] / base_tot, 1)
            if hrs < 1: continue
            s, e = mspan(y, mm)
            bar(f'MDC2.IND.{fi+1}{y%100:02d}{mm:02d}', f'{nm} - {y}-{mm:02d}', fn, s, e, hrs,
                f'Indirect support labour. This code’s share of the {gap:,.0f} h gap to '
                f'the estimators 605,446 h baseline, spread by the baseline curve weight '
                f'for {y}-{mm:02d}. Not a field work package.')
    print(f'\nindirect bars {len(made)}')

    # ---- direct scope the schedule does not detail yet, by phase
    n0 = len(made)
    dsc = node('MDC2.UND', 'Direct Scope Not Yet Detailed (JER)', root, 9100)
    LABEL = {'PH1':'Phase 1','PH2':'Phase 2','PH3':'Phase 3','SHARED':'Generators, MV and Roof'}
    for pi, k in enumerate(sorted(pw)):
        tot = dir_tot * pw[k] / tw
        fn = node(f'MDC2.UND.{k}', LABEL[k], dsc, (pi + 1) * 10)
        for y, mm in months:
            hrs = round(tot * q[(y, mm)] / base_tot, 1)
            if hrs < 1: continue
            s, e = mspan(y, mm)
            bar(f'MDC2.UND.{k}.{y%100:02d}{mm:02d}', f'{LABEL[k]} - {y}-{mm:02d}', fn, s, e, hrs,
                f'Direct electrical scope this schedule carries no activities for yet. '
                f'MDC3 holds 5,038 activities for the same building where MDC2 holds '
                f'2,415, so room level work is missing. Sized as {k}’s share of the '
                f'remaining gap, spread by the baseline curve for {y}-{mm:02d}.')
    print(f'direct scope bars {len(made)-n0}')

    # ---- a completion milestone, and ties so nothing dangles
    byid = {a.activity_id: a for a in p.activities}
    m = copy.deepcopy(tmplM); m.uid = str(nextA); nextA += 1
    m.activity_id = 'MDC2.IND.9999'; m.name = 'Indirect and Undetailed Scope Complete'
    m.wbs_uid = ind.uid; m.status = 'Not Started'; m.percent_complete = 0.0
    m.planned_duration = m.remaining_duration = m.actual_duration = 0.0
    m.planned_labor_units = m.actual_labor_units = m.remaining_labor_units = 0.0
    m.actual_start = m.actual_finish = None
    m.early_start = m.early_finish = m.late_start = m.late_finish = None
    m.total_float = m.free_float = None
    m.constraint_type = m.constraint_date = None; m.udfs = {}
    p.activities.append(m)

    anchor = min((a for a in p.activities if a.actual_finish),
                 key=lambda a: a.actual_finish, default=None)
    assert anchor is not None
    print(f'anchoring off {anchor.name!r} (actual {anchor.actual_finish})')
    def tie(a, b, typ='Finish to Start', lag=0.0):
        nonlocal nextR
        r = copy.deepcopy(tmplR); r.uid = str(nextR); nextR += 1
        r.predecessor_uid = a.uid; r.successor_uid = b.uid; r.type = typ; r.lag = lag
        p.relations.append(r)
    for b in made:
        tie(anchor, b, 'Start to Start', 0.0); tie(b, m)
    sc = byid.get('MDC2.MIL.PH3.9040')
    if sc is not None: tie(m, sc)

    # ---- assignments back in sync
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

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    tot = sum(a.planned_labor_units or 0 for a in p.activities)
    ra = sum(x.planned_units or 0 for x in p.resource_assignments)
    fin = max((a.early_finish or '' for a in p.activities))
    print(f'\nplanned units {tot:,.0f} h   assignments {ra:,.0f} h   agree {abs(tot-ra)<2}')
    print(f'target {TARGET:,.0f}   variance {tot-TARGET:+,.0f}')
    print(f'finish {fin}   cost ${tot*RATE/1e6:,.1f}M')
    pre = collections.defaultdict(int); suc = collections.defaultdict(int)
    for r in p.relations: pre[r.successor_uid] += 1; suc[r.predecessor_uid] += 1
    print(f'new rows with an open end: '
          f'{sum(1 for a in made+[m] if not pre[a.uid] or not suc[a.uid])}')
    mx = max((len(str(v)) for a in p.activities for v in (a.udfs or {}).values() if v), default=0)
    print(f'activities {len(p.activities):,}  relations {len(p.relations):,}  '
          f'assignments {len(p.resource_assignments):,}  longest UDF {mx}')
    for mid in ('MDC2.MIL.PH1.1060','MDC2.MIL.PH2.9040','MDC2.MIL.PH3.9040'):
        a = byid.get(mid)
        if a: print(f'  {a.name[:40]:42} {a.early_finish}')
    write_p6_xml(p, DST)
    print(f'wrote {DST}')

main()
