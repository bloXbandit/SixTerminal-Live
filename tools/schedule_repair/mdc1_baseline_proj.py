"""A standalone P6 project carrying the estimators' original baseline curve.

Separate project on purpose. Putting these bars in the live schedule would add
603,342 h to its total and wreck the at-completion figure. Imported on its own
it sits beside MDC-1, and P6 can convert it to a baseline of MDC-1 through
Project, Maintain Baselines, Add, convert another project.

One bar a month, carrying exactly the hours the estimators' curve puts in that
month, on the same 6 day 10 hour calendar and assigned to MDC-1-DIR so the
hours show in the resource profile rather than only on the activity. Each bar
is pinned to its month with a Start On or After constraint and chained to the
next, so the curve holds its shape on a schedule run.
"""
import sys, re, copy, collections, datetime as dt
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates, ResourceAssignment
from openpyxl import load_workbook

SRC, CURVE, DST = sys.argv[1], sys.argv[2], sys.argv[3]
MON = {m: i+1 for i, m in enumerate(
    ['January','February','March','April','May','June','July','August',
     'September','October','November','December'])}

def wd(a, b):
    n, c = 0, a
    while c <= b:
        if c.weekday() < 6: n += 1
        c += dt.timedelta(days=1)
    return n

def main():
    ws = load_workbook(CURVE, data_only=True)['Sheet1']
    base = {}
    for r in list(ws.values)[3:]:
        if not r or not r[0]: continue
        try: d = dt.date(int(r[0]), MON[str(r[2])], int(r[3]))
        except Exception: continue
        if isinstance(r[4], (int, float)) and r[4]: base[d] = float(r[4])
    m = collections.Counter()
    for d, v in base.items(): m[(d.year, d.month)] += v
    months = [k for k in sorted(m) if m[k] > 0]
    print(f'baseline {sum(m.values()):,.0f} h across {len(months)} months, '
          f'{min(base)} to {max(base)}')

    p = load_xml(SRC)
    tmplA = next(a for a in p.activities if a.activity_type == 'Task Dependent')
    tmplR = p.relations[0]
    W = {w.uid: w for w in p.wbs_nodes}
    root = next(w for w in p.wbs_nodes if w.parent_uid is None or w.parent_uid not in W)
    tmplW = next(w for w in p.wbs_nodes if w.parent_uid == root.uid)
    cal = next(c for c in p.calendars if 'GLOBAL' in (c.name or '').upper())
    res = p.resources[0]
    res.id = 'MDC-1-DIR'; res.name = 'MDC-1-DIR'; res.type = 'Labor'
    res.calendar_uid = None
    if not res.max_units: res.max_units = 1.0

    # a project of its own, so the import cannot touch MDC-1
    p.id = 'MDC1-BASELINE'
    p.name = 'MDC-1 Original Baseline (Estimators)'
    root.name = p.name
    root.code = 'MDC1-BL'
    p.wbs_nodes = [root]
    p.activities = []
    p.relations = []
    p.resource_assignments = []
    p.data_date = min(base).isoformat()

    node = copy.deepcopy(tmplW)
    node.uid = '900001'; node.code = 'MDC1.BL'
    node.name = 'Original Baseline Curve'
    node.parent_uid = root.uid; node.sequence_num = 10
    p.wbs_nodes.append(node)

    made = []
    uid = 950000
    for y, mo in months:
        s = dt.date(y, mo, 1)
        e = dt.date(y + (1 if mo == 12 else 0), 1 if mo == 12 else mo + 1, 1) - dt.timedelta(days=1)
        days = max(1, wd(s, e))
        h = round(m[(y, mo)], 1)
        men = max(1, round(h / (10.0 * days)))
        a = copy.deepcopy(tmplA)
        uid += 1; a.uid = str(uid)
        a.activity_id = f'MDC1.BL.{y}{mo:02d}'
        a.name = f'Original Baseline - {y}-{mo:02d} ({h:,.0f} h)'[:120]
        a.wbs_uid = node.uid
        a.activity_type = 'Task Dependent'
        a.calendar_uid = cal.uid
        a.planned_duration = a.remaining_duration = days * 10.0
        a.actual_duration = 0.0
        a.status = 'Not Started'; a.percent_complete = 0.0
        a.planned_start = a.planned_finish = None
        a.actual_start = a.actual_finish = None
        a.early_start = a.early_finish = a.late_start = a.late_finish = None
        a.total_float = a.free_float = None
        a.is_critical = a.is_longest_path = False
        a.constraint_type = 'Start On or After'; a.constraint_date = s.isoformat()
        a.notes = None
        a.planned_labor_units = a.remaining_labor_units = h
        a.actual_labor_units = 0.0
        a.udfs = {'Number of Electricians': str(men),
                  'Comments': (f'The estimators original baseline for {y}-{mo:02d}: '
                               f'{h:,.0f} h over {days} working days, which is about '
                               f'{men} men. Not a work package. This project exists to be '
                               f'read against the live schedule.')[:248]}
        p.activities.append(a); made.append(a)

    nextR = 960000
    for i in range(len(made) - 1):
        r = copy.deepcopy(tmplR); nextR += 1; r.uid = str(nextR)
        r.predecessor_uid = made[i].uid; r.successor_uid = made[i+1].uid
        r.type = 'Finish to Start'; r.lag = 0.0
        p.relations.append(r)

    n = 1
    for a in p.activities:
        h = a.planned_labor_units or 0
        if h <= 0: continue
        dur = a.planned_duration or 0
        x = ResourceAssignment(
            uid=str(970000 + n), activity_uid=a.uid, resource_uid=res.uid,
            planned_units=h, actual_units=0.0, remaining_units=h,
            planned_cost=0.0, actual_cost=0.0, rate=res.rate or 0.0,
            role_uid=None, extras={})
        x.planned_units_per_time = round(h / dur, 4) if dur > 0 else 0.0
        x.remaining_units_per_time = x.planned_units_per_time
        p.resource_assignments.append(x); n += 1

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    tot = sum(a.planned_labor_units or 0 for a in p.activities)
    ra = sum(x.planned_units or 0 for x in p.resource_assignments)
    print(f'\nproject {p.id!r} / {p.name!r}')
    print(f'activities {len(p.activities)}  relations {len(p.relations)}  '
          f'assignments {len(p.resource_assignments)}')
    print(f'hours {tot:,.0f}   assignments {ra:,.0f}   agree {abs(tot-ra) < 2}')
    print(f'runs {min(a.early_start for a in p.activities)} to '
          f'{max(a.early_finish for a in p.activities)}')
    crews = [int((a.udfs or {}).get('Number of Electricians') or 0) for a in made]
    print(f'crew the curve implies: {min(crews)} to {max(crews)} men')
    # Assignments only, and no global calendars. Their P6 login has create
    # privilege on neither, so a Resource block fails the import outright and
    # the writer's scaffolding globals each warn and leave a dangling base
    # reference behind them.
    write_p6_xml(p, DST, include_resources=str(res.uid))
    raw = open(DST, encoding='utf-8').read()
    gids = []; out = []
    for blk in re.split(r'(?s)(<Calendar>.*?</Calendar>)', raw):
        if blk.startswith('<Calendar>') and re.search(r'<Type>Global</Type>', blk):
            m = re.search(r'<ObjectId>(\d+)</ObjectId>', blk)
            if m: gids.append(m.group(1))
            continue
        out.append(blk)
    raw = ''.join(out)
    for g in gids:
        raw = raw.replace(f'<BaseCalendarObjectId>{g}</BaseCalendarObjectId>',
                          '<BaseCalendarObjectId xsi:nil="true" />')
    open(DST, 'w', encoding='utf-8').write(raw)
    print(f'dropped {len(gids)} global calendars, wrote assignments only')
    raw = open(DST, encoding='utf-8', errors='replace').read()
    print(f'Resource blocks {len(re.findall(r"<Resource>", raw))}, '
          f'assignment records {len(re.findall(r"<ResourceAssignment>", raw))}')
    z = [r for r in re.findall(r'<ResourceAssignment>.*?</ResourceAssignment>', raw, re.S)
         if re.search(r'<PlannedUnitsPerTime>0</PlannedUnitsPerTime>', r)]
    print(f'assignments with Units/Time zero: {len(z)}')
    print(f'wrote {DST}')

main()
