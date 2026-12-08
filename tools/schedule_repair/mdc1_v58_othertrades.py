"""MDC1: take JER's crews off the work other trades do.

MDC2 and MDC3 carry painting, drywall, floor finishes, mechanical piping,
fire protection and rigging at zero hours. MDC1 loads all of it, 45,006 h
across 132 remaining rows, including six men on Final Paint for 31 days and
a Substantial Completion milestone carrying 1,560 h.

Only the clear ones go. Fire ALARM stays, since that is JER scope and has its
own WBS. Anything whose name says electrical, pull, terminate, device, tray,
conduit, lighting, gear or panel stays, even if a trade word appears later in
the name, because that is JER connecting to someone else's equipment.

The activities stay in the schedule. They are still predecessors and
successors and the sequence needs them. Only the hours, the crew and the
resource assignment come off, which is exactly how the sister jobs carry them.
"""
import sys, re, collections
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates, ResourceAssignment

SRC, DST = sys.argv[1], sys.argv[2]
SKIP = re.compile(r'^MDC1\.(LAB|IND|UND)\.')

# JER work, whatever else the name says. Checked first, always wins.
KEEP = re.compile(
    r'fire alarm|\bfa\b|vesda|electrical|\bpull\b|pulls|terminat|device|'
    r'cable tray|ladder tray|conduit|raceway|lighting|lights|switchgear|'
    r'\bgear\b|panel|\bskid|generator|transformer|\blbb\b|\bmsb\b|\bmsg\b|'
    r'\bgis\b|\bups\b|energiz|meg/qc|\bcx\b|commission|batteries|'
    r'high steel|hanger|in-?wall mep|rough.?in electrical', re.I)

OTHER = [
    ('painting',            r'final paint|^paint$|^paint\b|paint tts|caulking and paint'),
    ('floor finishes',      r'floor finish'),
    ('drywall and ACT',     r'drywall|hang tape|tape finish|partition framing|ceiling grid'),
    ('mechanical',          r'mechanical piping|piping flush|piping insulation|'
                            r'piping testing|overhead mechanical|^mechanical\b|'
                            r'overhead ductwork|hvac trim'),
    ('fire protection',     r'fire protection'),
    ('rigging by others',   r'rigging ?/ ?install|rigging install'),
    ('concrete and civil',  r'concrete (cure|sealer)|stone subbase|vapor barrier|'
                            r'form .*rebar|pour slab|precast|epoxy floor'),
    ('steel pipe supports', r'overhead steel pipe'),
    ('milestone carrying hours',
                            r'substantial completion|certificate of occupancy|'
                            r'owner acceptance|permanent power available'),
]

def main():
    p = load_xml(SRC)
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    fin0 = max((a.early_finish or '' for a in p.activities))
    tot0 = sum(a.planned_labor_units or 0 for a in p.activities)
    ns = [a for a in p.activities if not SKIP.match(a.activity_id or '')
          and a.status != 'Completed' and (a.planned_labor_units or 0) > 0]
    rem0 = sum(a.remaining_labor_units or 0 for a in ns)

    taken = {}; kept_back = []
    for lab, pat in OTHER:
        for a in ns:
            if id(a) in taken: continue
            if not re.search(pat, a.name or '', re.I): continue
            if KEEP.search(a.name or ''):
                kept_back.append((lab, a)); continue
            taken[id(a)] = (lab, a)

    g = collections.defaultdict(lambda: [0, 0.0])
    for lab, a in taken.values():
        g[lab][0] += 1; g[lab][1] += a.remaining_labor_units or 0
    print(f'{"hours":>9}{"rows":>6}  stripped')
    for lab, _ in OTHER:
        if lab in g: print(f'{g[lab][1]:>9,.0f}{g[lab][0]:>6}  {lab}')
    strip = sum(v[1] for v in g.values())
    print(f'{strip:>9,.0f}{len(taken):>6}  TOTAL\n')

    print(f'held back as JER work despite a trade word in the name: {len(kept_back)}')
    seen = set()
    for lab, a in kept_back:
        k = re.sub(r'\s*\([^)]*\)', '', a.name).strip()[:46]
        if k in seen: continue
        seen.add(k)
        print(f'   {a.remaining_labor_units or 0:7,.0f} h  {k}')
        if len(seen) >= 12: break

    for lab, a in taken.values():
        a.planned_labor_units = 0.0
        a.actual_labor_units = 0.0
        a.remaining_labor_units = 0.0
        a.udfs = dict(a.udfs or {})
        a.udfs['Number of Electricians'] = '0'
        a.udfs['Comments'] = (f'{lab.capitalize()}: carried at zero, as MDC2 and MDC3 '
                              f'carry it. The activity stays for sequence; the hours are '
                              f'not JER electrical scope.')[:248]

    res = (p.resources or [None])[0]
    p.resource_assignments = []
    n = 1; upts = []
    for a in p.activities:
        h = a.planned_labor_units or 0
        if h <= 0: continue
        ah = a.actual_labor_units or 0
        dur_h = a.planned_duration or 0
        upt = round(h / dur_h, 4) if dur_h > 0 else 0.0
        rem_h = (a.remaining_duration if a.remaining_duration is not None else dur_h) or 0.0
        rupt = round(max(0.0, h - ah) / rem_h, 4) if rem_h > 0 else upt
        ass = ResourceAssignment(
            uid=str(800000 + n), activity_uid=a.uid, resource_uid=res.uid,
            planned_units=h, actual_units=ah,
            remaining_units=round(max(0.0, h - ah), 2),
            planned_cost=0.0, actual_cost=0.0, rate=res.rate or 0.0,
            role_uid=None, extras={})
        ass.planned_units_per_time = upt
        ass.remaining_units_per_time = rupt
        p.resource_assignments.append(ass); upts.append(upt); n += 1

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    tot = sum(a.planned_labor_units or 0 for a in p.activities)
    ra = sum(x.planned_units or 0 for x in p.resource_assignments)
    rem = sum(a.remaining_labor_units or 0 for a in p.activities
              if not SKIP.match(a.activity_id or '') and a.status != 'Completed')
    PAY = 478503.0
    print(f'\nplanned {tot0:,.0f} -> {tot:,.0f} h   assignments {ra:,.0f}   '
          f'agree {abs(tot-ra) < 2}')
    print(f'remaining {rem0:,.0f} -> {rem:,.0f} h')
    print(f'at completion, on payroll actuals of {PAY:,.0f}: '
          f'{PAY+rem0:,.0f} -> {PAY+rem:,.0f} h')
    print(f'against the 750,000 ceiling: {PAY+rem-750000:+,.0f}')
    print(f'assignments {len(p.resource_assignments):,}, '
          f'Units/Time zero on {sum(1 for u in upts if u == 0)}')
    print(f'finish {fin0} -> {max((a.early_finish or "" for a in p.activities))}')
    write_p6_xml(p, DST, include_resources=str(res.uid))
    print(f'wrote {DST}')

main()
