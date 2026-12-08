"""MDC1: stop the calendar reverting, give P6 its assignments, and bring the
forward crews back in line with the sister jobs.

1. CALENDAR. Every activity points at '6 Day W/BH -10 Hour Days - GLOBAL',
   which is a Global calendar. On XML import P6 matches Global calendars by
   name against the globals already in the database and, finding none, drops
   the activities on the default global, which is Standard. The name is kept
   exactly as it is so it still matches what is in P6; only the type changes
   to Project, so the calendar travels inside the project and cannot be
   swapped out.

2. ASSIGNMENTS. 1,969 activities carry planned labor units but the file holds
   52 assignments totalling 3,030 h. P6 builds its resource histogram, labour
   curve and cost from assignments, not from the activity units field, so it
   was reading 3,030 h where the schedule says 447,297. One assignment per
   activity that carries hours, against the resource the file already names,
   whose rate is left alone so P6's own resource rate applies on import.

3. CREWS. MDC1 loads work heavier than MDC2 and MDC3 load the same work.
   Install FA Panel is 20 men here against 2 in MDC3, the chiller lineup
   pulls are 25 against 4, the CUP checklists 14 against 2. Where a row type
   exists in a sister job, MDC1 comes down to the sister crew. Where it does
   not, the crew is capped at 10, which is the largest crew any completed
   MDC1 activity has actually used. Nothing is raised.
"""
import sys, re, collections, statistics
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates, ResourceAssignment

SRC, DST, M2, M3 = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
H = 10.0
CAP = 10           # the biggest crew any completed MDC1 activity used
SKIP = re.compile(r'^MDC1\.(LAB|IND|UND)\.')

def shape(n):
    n = re.sub(r'\*+', ' ', n or '')
    n = re.sub(r'\s*\([^)]*\)', ' ', n)
    n = re.sub(r'\s*-\s*(MV|Gen|ER|GL|DH|HV|Cup|CUP)\s*\d+.*$', '', n, flags=re.I)
    n = re.sub(r'\b(ER|MV|GL|GAL|DH|GEN|PH|HV|HVR|VR)\s*\d{1,3}\b', ' ', n, flags=re.I)
    n = re.sub(r'\d+', ' ', n)
    n = re.sub(r'[^a-z ]+', ' ', n.lower())
    return re.sub(r'\s+', ' ', n).strip()

def ref_crews(path, pre):
    q = load_xml(path); g = collections.defaultdict(list)
    for a in q.activities:
        if re.match(rf'^{pre}\.(LAB|IND|UND)\.', a.activity_id or ''): continue
        m = (a.udfs or {}).get('Number of Electricians')
        try: m = float(m)
        except (TypeError, ValueError): continue
        if m > 0: g[shape(a.name)].append(m)
    return {k: statistics.median(v) for k, v in g.items()}

def main():
    m3 = ref_crews(M3, 'MDC3'); m2 = ref_crews(M2, 'MDC2')
    p = load_xml(SRC)
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    fin0 = max((a.early_finish or '' for a in p.activities))
    tot0 = sum(a.planned_labor_units or 0 for a in p.activities)

    # ---- 1. calendar
    cal = next(c for c in p.calendars if 'GLOBAL' in (c.name or '').upper())
    used = collections.Counter(a.calendar_uid for a in p.activities)
    print(f'1. calendar {cal.name!r}')
    print(f'   type {cal.type} -> Project, name unchanged, '
          f'{used.get(cal.uid,0)} activities on it')
    cal.type = 'Project'
    others = [c for c in p.calendars if c.uid != cal.uid and c.type == 'Global']
    for c in others:
        c.type = 'Project'
        print(f'   also {c.name!r} Global -> Project')

    # ---- 3. crews first, so the assignments carry the corrected hours
    real = [a for a in p.activities if not SKIP.match(a.activity_id or '')]
    def crew(a):
        try: return float((a.udfs or {}).get('Number of Electricians') or 0)
        except (TypeError, ValueError): return 0.0
    changed = []; capped = 0; guard = 0
    for a in real:
        if a.status == 'Completed': continue
        cur = crew(a)
        if cur <= 0: continue
        k = shape(a.name)
        ref = m3.get(k, m2.get(k))
        src = 'MDC3' if k in m3 else ('MDC2' if k in m2 else None)
        if ref is None:
            if cur <= CAP: continue
            ref, src = CAP, 'cap'
            capped += 1
        if ref >= cur - 0.5: continue
        d = (a.planned_duration or 0) / H
        new = round(ref * H * d, 1)
        act = a.actual_labor_units or 0
        if new < act:            # never cut below what the field already spent
            guard += 1; continue
        old = a.planned_labor_units or 0
        a.udfs = dict(a.udfs or {})
        a.udfs['Number of Electricians'] = str(int(ref))
        a.planned_labor_units = new
        a.remaining_labor_units = round(new - act, 2)
        changed.append((old - new, a.activity_id, a.name, cur, ref, src))
    rel = sum(x[0] for x in changed)
    print(f'\n3. crews: {len(changed)} rows brought down, {rel:,.0f} h released')
    print(f'   of those {capped} had no sister row type and were capped at {CAP}')
    print(f'   {guard} left alone because the cut would fall below hours already spent')
    g = collections.defaultdict(lambda: [0, 0.0, 0, 0, ''])
    for d, i, n, cur, ref, src in changed:
        e = g[shape(n)]; e[0] += 1; e[1] += d; e[2] = cur; e[3] = ref; e[4] = src
    print(f'   {"rows":>5}{"hours":>10}  was -> now  from   row type')
    for k, (n, d, cur, ref, src) in sorted(g.items(), key=lambda x: -x[1][1])[:16]:
        print(f'   {n:>5}{d:>10,.0f}  {int(cur):>3} -> {int(ref):<3}   {src:<5}  {k[:42]}')

    # ---- 2. assignments
    res = (p.resources or [None])[0]
    assert res is not None, 'no resource in the file to assign against'
    print(f'\n2. assignments against {res.name!r} (uid {res.uid}, rate left as P6 has it)')
    # zero duration rows acting as milestones carry 61.8 h apiece in the
    # source. There is no crew on a flag, and an assignment with no duration
    # has no Units/Time P6 can hold, so the hours come off.
    flags = [a for a in p.activities
             if (a.planned_duration or 0) <= 0 and (a.planned_labor_units or 0) > 0
             and not (a.actual_labor_units or 0)]
    fh = sum(a.planned_labor_units or 0 for a in flags)
    for a in flags:
        a.planned_labor_units = 0.0
        a.remaining_labor_units = 0.0
        a.actual_labor_units = 0.0
    print(f'   {len(flags)} zero-duration milestone flags cleared of {fh:,.0f} h')

    before = len(p.resource_assignments or [])
    p.resource_assignments = []
    n = 1; upts = []
    for a in p.activities:
        h = a.planned_labor_units or 0
        if h <= 0: continue
        # Do NOT cap actual at planned. The Labour Record bars are payroll
        # record rows: a token 60 h planned against the real hours the job
        # burned that week, 23,820 and the like. Capping turned 570,148 h of
        # payroll into 2,760 and P6 reads the assignment, not the activity.
        ah = a.actual_labor_units or 0
        # Units/Time is the crew. P6 keeps Units = Duration x Units/Time, and
        # recalculates remaining units from it when the activity reschedules,
        # so an assignment delivered with Units/Time of zero can have its
        # hours wiped on the next F9. Duration is in calendar hours and the
        # calendar is 10 a day, so hours / duration-hours is exactly the
        # number of men on the row.
        dur_h = a.planned_duration or 0
        # from PLANNED, not actual. Units/Time is the crew the work is
        # staffed at. The payroll bars carry far more actual than planned and
        # deriving a rate from that would read as a 484 man crew.
        upt = round(h / dur_h, 4) if dur_h > 0 else 0.0
        rem_h = max(0.0, (a.remaining_duration if a.remaining_duration is not None
                          else dur_h) or 0.0)
        rupt = round(max(0.0, h - ah) / rem_h, 4) if rem_h > 0 else upt
        ass = ResourceAssignment(
            uid=str(800000 + n), activity_uid=a.uid, resource_uid=res.uid,
            planned_units=h, actual_units=ah,
            remaining_units=round(max(0.0, h - ah), 2),
            planned_cost=0.0, actual_cost=0.0, rate=res.rate or 0.0,
            role_uid=None, extras={})
        # the writer reads these off the object, not out of extras
        ass.planned_units_per_time = upt
        ass.remaining_units_per_time = rupt
        p.resource_assignments.append(ass)
        upts.append(upt)
        n += 1
    ra = sum(x.planned_units or 0 for x in p.resource_assignments)
    print(f'   {before} -> {len(p.resource_assignments)} assignments, {ra:,.0f} h')
    import statistics as _st
    nz = [u for u in upts if u > 0]
    print(f'   Units/Time set on {len(nz)} of {len(upts)}: '
          f'min {min(nz):.2f} median {_st.median(nz):.2f} max {max(nz):.2f} '
          f'(this is the crew size)')

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    tot = sum(a.planned_labor_units or 0 for a in p.activities)
    rem = sum(a.remaining_labor_units or 0 for a in real
              if a.status != 'Completed')
    print(f'\nplanned {tot0:,.0f} -> {tot:,.0f} h   assignments {ra:,.0f}   '
          f'agree {abs(tot-ra)<2}')
    print(f'remaining work {rem:,.0f} h   (estimate has 111,384 h left from the data date)')
    print(f'finish {fin0} -> {max((a.early_finish or "" for a in p.activities))}')
    bad = [a for a in p.activities if (a.actual_labor_units or 0) >
           (a.planned_labor_units or 0) + 0.5 and not SKIP.match(a.activity_id or '')]
    labs = [x for x in p.resource_assignments
            if SKIP.match(next((a.activity_id for a in p.activities
                                if a.uid == x.activity_uid), ''))]
    print(f'Labour Record assignments {len(labs)}: '
          f'actual {sum(x.actual_units or 0 for x in labs):,.0f} h kept')
    print(f'rows where actual now exceeds planned: {len(bad)}')
    assert not bad
    mx = max((len(str(v)) for a in p.activities for v in (a.udfs or {}).values() if v), default=0)
    print(f'longest UDF {mx} (P6 limit 255)')
    cu = collections.Counter(c.type for c in p.calendars)
    print(f'calendar types now: {dict(cu)}')
    # Assignments only, pointed at resource 4147, which lives in the P6
    # resource pool and is why the original export carried no <Resource>
    # block at all. Writing one would put a resource named after a reader
    # placeholder into the library, and drag its own 8 hour global calendar
    # in with it.
    write_p6_xml(p, DST, include_resources=str(res.uid))
    print(f'wrote {DST}')

main()
