"""MDC2 v5: load direct electrical hours at a 10 hour man-day.

Crews are set per kind of work, not sprayed across the schedule. Anything that
is not JER electrical field labour is left at zero: preconstruction, submittals,
procurement, permits, OAA approvals, long lead deliveries, and the other
trades' own rows. WBO rows stay at zero as asked, and CUP is left exactly as it
is. Hours are written to the activity and to a matching resource assignment,
since this file carries no resources at all yet.

Any row that matches no rule is reported with its duration so a big one cannot
slip through at zero by accident.
"""
import sys, re, collections, copy
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SRC, DST = sys.argv[1], sys.argv[2]
H = 10.0            # hours per man day
RATE = 98.07        # loaded labor rate from the MDC2 tracker

# ordered: first match wins. Crew sizes are what the work takes, room by room.
CREW = [
    # --- rows that are not JER field labour at all
    (r'\*\*wbo|\bwbo\b',                                        0),
    (r'\bcup\b',                                                None),   # leave alone
    (r'submittal|shop drawing|procurement|^award |oaa|permit|'
     r'issue for (pricing|permit|construction)|design package|'
     r'lle (specs|selection)|heat study|plan development|'
     r'site plan|gmp |trade (planning|kick off)|deq|'
     r'^mobilize|team approach|e s control|special inspection',  0),
    (r'^transformer |^generators? \(|^ups|^cdus$|^chillers$|'
     r'^cooling towers$|^gis |^mvs |^msb |^fcw |^cr crah|^er crah|'
     r'^adiabatic|^mv switchgear|^elevators$|^fan walls$',       0),  # deliveries
    (r'blasting|earthwork|precast|deep foundation|grade beam|'
     r'form .*rebar|pour slab|concrete (cure|sealer)|'
     r'roofing|waterproof|wet utilities|crane road|'
     r'underground fuel|site telecom',                           0),
    (r'drywall|partition framing|hang tape|ceiling grid|'
     r'^paint$|^plumbing$|^mechanical |overhead mechanical|'
     r'overhead ductwork|overhead fire protection|'
     r'overhead rough in (mechanical|fire protection)|'
     r'hvac trim|^floor finishes|final floor|^final paint$|'
     r'overhead caulking|piping insulation|^set crah|'
     r'^roof equipment|mep underground (plumbing|excavation)|'
     r'overhead steel pipe',                                     0),
    (r'rigging / install|rigging install',                       0),

    # --- field work the unmatched audit turned up, named plainly in this file
    (r'support / administrative rooms',                           6),
    (r'remaining overhead rough in|equipment tie in',             8),
    (r'energize equipment and start up',                          6),
    (r'initial mep overhead',                                     8),
    (r'pull/term/startup',                                        6),
    (r'^mep underground$|mep underground (power|telecom)',        4),
    (r'fan walls set|cdus set|^f/r/p equipment pads',             3),
    (r'building finals',                                          2),
    (r'structural steel heat rejection|roof detailing',           0),
    (r'paving|landscap|final grading|hardscape|undercut|'
     r'stone subbase|vapor barrier|temporary dry in|'
     r'remaining site utility|ductbank|^electrical$|'
     r'funding|service authority|trades award|steel redesign|'
     r'logistics/planning',                                       0),

    # --- JER electrical field work, by crew
    (r'overhead rough in electrical|overhead rough in/ ?fa|'
     r'overhead branch electrical',                               8),
    (r'ceiling mounted device install',                           8),
    (r'electrical pulls and final connection|electrical pull',    8),
    (r'pull lbb to msb|msg to msg pull',                          6),
    (r'electrical terminations and controls',                     6),
    (r'oh (cable tray|conduit) install|hanger install|'
     r'install hangers|oh branch raceway|'
     r'overhead mv distribution raceway',                         6),
    (r'mvr skids|mv skids',                                       6),
    (r'lighting / mep trim out',                                  6),
    (r'oh ladder tray install',                                   4),
    (r'set electrical skids|electrical room primary',             4),
    (r'device trim out|overhead device trim',                     4),
    (r'wall rough.?in',                                           4),
    (r'install high steel|high steel install',                    4),
    (r'set lbb|pull lbb to lbb|pull lbb to generator|'
     r'final connections lbb|terminate generator',                4),
    (r'set generator$|set generator \(',                          4),
    (r'set panel boards|final branch tie.?in',                    4),
    (r'oh lighting|lighting install|install lights',              4),
    (r'chiller lineup .*(set|tie.?in|pull)',                      4),
    (r'level \d? ?cx|functional testing|pre-?functional',         4),
    (r'mep in wall',                                              4),
    (r'equipment layout|isolator install',                        3),
    (r'install station batteries',                                3),
    (r'final tray connections',                                   3),
    (r'engine start up|start ?ups? of equipment',                 3),
    (r'testing and inspections',                                  3),
    (r'gen feeder meg|meg/qc|^qa ?/ ?qc|checklists',              2),
    (r'wall pen[ae]tration layout|layout',                        2),
    (r'vdc coordination',                                         2),
]

def main():
    p = load_xml(SRC)
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    fin0 = max((a.early_finish or '' for a in p.activities))
    before = sum(a.planned_labor_units or 0 for a in p.activities)
    print(f'hours before {before:,.0f} on '
          f'{sum(1 for a in p.activities if (a.planned_labor_units or 0)>0)} rows')

    def crew(a):
        n = (a.name or '').lower()
        for pat, c in CREW:
            if re.search(pat, n): return c, pat
        return 'unmatched', None

    tasks = [a for a in p.activities if 'Milestone' not in (a.activity_type or '')]
    todo = [a for a in tasks if (a.planned_labor_units or 0) <= 0]
    unmatched = []; applied = collections.Counter(); hrs_by = collections.Counter()
    progressed = collections.Counter()
    loaded = 0
    for a in todo:
        c, pat = crew(a)
        if c == 'unmatched':
            unmatched.append(a); continue
        if c is None: continue                 # CUP, left alone
        if c == 0: continue                    # not JER field labour
        d = (a.planned_duration or 0) / 8.0
        if d <= 0: continue
        h = round(c * H * d, 1)
        # a row that is already complete has spent its hours, and one in
        # progress has spent its share. Writing zero actuals onto 345 complete
        # rows would say the job has burned nothing, which the payroll
        # contradicts.
        if a.actual_finish: pct = 1.0
        elif a.actual_start: pct = min(1.0, (a.percent_complete or 0) / 100.0) or 0.5
        else: pct = 0.0
        a.udfs = dict(a.udfs or {}); a.udfs['Number of Electricians'] = str(c)
        a.planned_labor_units = h
        a.actual_labor_units = round(h * pct, 2)
        a.remaining_labor_units = round(h - a.actual_labor_units, 2)
        applied[c] += 1; hrs_by[c] += h; loaded += 1
        if pct > 0: progressed[1 if pct == 1.0 else 0] += 1
    print(f'\nrows loaded {loaded:,}   rows deliberately left at zero '
          f'{len(todo)-loaded-len(unmatched):,}   unmatched {len(unmatched):,}')
    print(f'{"crew":>6} {"rows":>6} {"hours":>12}')
    for c in sorted(applied, reverse=True):
        print(f'{c:>6} {applied[c]:>6} {hrs_by[c]:>12,.0f}')
    print(f'of those, already complete {progressed[1]}, in progress {progressed[0]}')
    big = sorted(unmatched, key=lambda a: -(a.planned_duration or 0))
    print(f'\nunmatched rows over 10 days, so nothing large hides at zero:')
    for a in big[:14]:
        print(f'   {(a.planned_duration or 0)/8:6.0f}d  {a.activity_id:24} {a.name[:46]}')

    # a resource and assignments, because this file carries neither
    from engine.schedule_model import Resource, ResourceAssignment
    if not p.resources:
        r = Resource(uid='9000', id='MDC2-DIRECT', name='MDC-2 Direct Labor',
                     type='Labor', calendar_uid=p.calendars[0].uid if p.calendars else None,
                     unit_of_measure='h', max_units=1.0, rate=RATE,
                     parent_uid=None, is_active=True, guid=None, extras={})
        p.resources = [r]
        print(f'\ncreated resource {r.name} at ${RATE}/h')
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
    tot = sum(a.planned_labor_units or 0 for a in p.activities)
    ah = sum(a.actual_labor_units or 0 for a in p.activities)
    ra = sum(x.planned_units or 0 for x in p.resource_assignments)
    print(f'actual hours now carried {ah:,.0f} '
          f'(payroll reports 87,645 h through 2026-12-06)')
    print(f'\nhours after {tot:,.0f}   assignments {ra:,.0f}   agree {abs(tot-ra)<2}')
    print(f'rows carrying hours {sum(1 for a in p.activities if (a.planned_labor_units or 0)>0):,}')
    print(f'assignments {len(p.resource_assignments):,}')
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    print(f'finish {fin0} -> {max((a.early_finish or "" for a in p.activities))}')
    print(f'cost ${tot*RATE/1e6:,.1f}M')
    write_p6_xml(p, DST)
    print(f'wrote {DST}')

main()
