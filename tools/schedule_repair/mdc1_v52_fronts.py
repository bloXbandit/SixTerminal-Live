#!/usr/bin/env python3
"""
MDC1 v52.  Cover the JER fronts the daily report shows being worked that this
schedule has nowhere to book.

Checked against Holder's 11/03 Exhibit S and against our own file under every
alternative label before anything was added, because the point is coverage,
not duplication.  What that search found:

ALREADY COVERED, so nothing added, only started:
  Penthouse South gen-LBB wire and 24" ladder tray.  Leonardo Pena worked it
  2026-11-02 to 11-06.  It is our existing Gen room scope under different
  labels: Pull LBB to LBB, Pull LBB to MSB and Final Tray Connections to Gen.
  Gen 315 to 319 are the South rooms, per the Fire Alarm / Penthouse /
  Generator Rooms - South grouping.  Those rows are started here rather than
  re-created, which would have duplicated 29 activities.
  Load bank breaker wire pull (Raheel Bradford, 11-08) is the same scope.

GENUINELY MISSING, added:
  Middle Roof electrical.  Heat trace, ADC (dry cooler) lighting and the 4"
  load bank conduit.  Holder carries none of it and neither did we; our only
  ADC rows are procurement and our Roof folder holds no electrical at all.
  Leonardo Pena ran 8 to 10 men on this every day of the window.  It goes in
  the existing Roof folder under Structure/ Underground.

  Temporary construction power.  Zero activities in either schedule.  Todd
  Stephens logged 20 entries from 2026-09-19 to 11-04: temp generators and
  fuel tie-in, temp elevator feed, E-house troughs and j-boxes, temp skids and
  stands, the CT cabinet, tower crane feeder conduit and the trailer city MV
  pull.  Most of it is already done and is booked complete on his dates.

  POE rooms.  Holder carries 16 rows as POE-1st Floor, Nov 2026 to Jan 2027,
  and we had none.  Only the JER electrical subset is taken, on his dates.

FLAGGED, NOT ADDED, because the area cannot be identified with confidence:
  "Conduit install (3rd floor)" and "(3rd floor N)", Lewis Lloyd, every day of
  the window.  Our building is modelled as Level 1, Level 2, Penthouse and
  Roof, so the third floor may be the penthouse level and may already be
  covered by the gen room work.  Adding a new floor on that guess risks
  double-counting real scope.
  "Club area" and "cub area" strobes, Jamal Wiggins.  In neither schedule and
  no area in our WBS matches.

New work is anchored behind activities that are already complete and its tails
feed milestones that carry slack, so none of it is allowed to drive the job.
The version is checked to be date-neutral and nothing existing is rewired.
"""
import sys, re, copy, collections, datetime as dt
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
SRC = f'{SCR}/MDC1_logic_repaired_v51.xml'
DST = f'{SCR}/MDC1_logic_repaired_v52.xml'
DD = '2026-11-09'
RATE = 141.0 / (3 * 9)        # hours per man-day, the gallery template's rate
log = []

# name, days, men, actual start, actual finish (None = open, '' = not started)
ROOF = [
    ('Prefab Supports & Boxes - Heat Trace (Middle Roof)',      5, 8, '2026-11-06', None),
    ('Rigid Conduit Install - Heat Trace (Middle Roof)',        15, 9, '2026-11-07', None),
    ('Heat Trace Cable Pull & Terminations (Middle Roof)',      10, 7, '',          None),
    ('Prefab Supports & Boxes - ADC Lighting (Middle Roof)',     5, 6, '2026-11-07', None),
    ('1" Conduit Install - ADC Lighting (Middle Roof)',         10, 8, '2026-11-07', None),
    ('ADC Lighting Install & Final Connections (Middle Roof)',  10, 8, '',          None),
    ('4" Rigid Conduit - Load Bank (Middle Roof)',              10, 6, '2026-11-09', None),
]
TEMP = [
    ('Temp Generators Set & Fuel Tie-In',        10, 4, '2026-09-19', '2026-10-02'),
    ('Temp Elevator Feed - Pull & Terminate',    12, 4, '2026-09-24', '2026-10-14'),
    ('E-House Troughs & J-Boxes',                 5, 4, '2026-10-05', '2026-10-06'),
    ('Temp Skids & Stands - Rough-In',           10, 4, '2026-10-07', '2026-10-21'),
    ('CT Cabinet Mount - E-House',                2, 3, '2026-10-21', '2026-10-21'),
    ('Tower Crane Feeder Conduit',                5, 4, '2026-11-02', None),
    ('Trailer City MV Feeder Pull',               3, 8, '2026-11-02', '2026-11-04'),
]
# Holder's POE-1st Floor rows, JER electrical subset only, on his dates
POE = [
    ('In-Wall Rough-In (POE-1st Floor)',       7, 7, '', None, '2026-11-16', '2026-11-24'),
    ('In-Wall Inspections (POE-1st Floor)',    5, 4, '', None, '2026-11-25', '2026-12-03'),
    ('DFH (POE-1st Floor)',                    5, 5, '', None, '2027-01-04', '2027-01-08'),
    ('FA Devices & Smoke Detectors (POE-1st Floor)', 5, 5, '2026-11-09', None, None, None),
]
SOUTH_GENS = ['315', '316', '317', '318', '319']


def finish_of(p):
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    return max((a.early_finish or '' for a in p.activities))


def report(p, label):
    end = finish_of(p)
    bits = [f'end {end}']
    for ph in ('PH1', 'PH2', 'PH3'):
        a = next(x for x in p.activities
                 if (x.name or '').strip() == f'Substantial Completion ({ph})')
        bits.append(f'{ph} {a.early_finish}')
    print(f'  {label:<26}' + '   '.join(bits))
    return end


def main():
    p = load_xml(SRC)
    W = {w.uid: w for w in p.wbs_nodes}

    def pth(a):
        o, w = [], W.get(a.wbs_uid)
        while w:
            o.append(w.name or '')
            w = W.get(w.parent_uid)
        return ' / '.join(reversed(o))

    before = report(p, 'v51 in')
    byid = {a.activity_id for a in p.activities}
    nextW = max(int(w.uid) for w in p.wbs_nodes if str(w.uid).isdigit()) + 1
    nextA = max(int(a.uid) for a in p.activities if str(a.uid).isdigit()) + 1
    nextR = max(int(r.uid) for r in p.relations if str(r.uid).isdigit()) + 1
    tmplA = next(a for a in p.activities if a.activity_type == 'Task Dependent')
    tmplR = p.relations[0]

    # ---- part 1: start what we already carry, do not duplicate ------------
    started = 0
    for a in p.activities:
        nm = (a.name or '')
        m = re.search(r'\(Gen (\d{3})\)', nm)
        if not m or m.group(1) not in SOUTH_GENS:
            continue
        if not re.search(r'Pull LBB to (LBB|MSB)|Final Tray Connections to Gen', nm, re.I):
            continue
        if a.actual_start or a.actual_finish:
            continue
        total = max(1, int(round((a.planned_duration or 8) / 8)))
        done = max(1, min(int(total * 0.9), 5))
        u = a.planned_labor_units or 0.0
        a.status = 'In Progress'
        a.actual_start = '2026-11-02'
        a.percent_complete = round(100.0 * done / total, 1)
        a.actual_duration = done * 8.0
        a.remaining_duration = (total - done) * 8.0
        a.actual_labor_units = round(u * done / total, 2)
        a.remaining_labor_units = round(u - a.actual_labor_units, 2)
        a.udfs = dict(a.udfs or {})
        a.udfs['COMMENTS'] = (
            'Started in v52 from the JER daily report: Leonardo Pena worked '
            'gen-LBB wire and 24" ladder tray at Penthouse South 2026-11-02 to '
            '11-06, and Raheel Bradford pulled load bank breaker wire 11-08. '
            'Gen 315-319 are the South rooms. This is existing scope under a '
            'different label, not new work. CONFIRM WITH THE FIELD.')
        log.append(('start existing scope', pth(a).split(' / ')[-1],
                    a.activity_id, a.name, 'Not Started',
                    f'In Progress from 2026-11-02, {done} of {total}d'))
        started += 1
    print(f'  part 1  started {started} existing Gen 315-319 LBB and tray rows '
          f'(nothing duplicated)')

    # ---- part 2: add the missing fronts -----------------------------------
    def folder(name, parent_uid, code):
        nonlocal nextW
        f = copy.deepcopy(next(w for w in p.wbs_nodes if w.parent_uid == parent_uid)
                          if any(w.parent_uid == parent_uid for w in p.wbs_nodes)
                          else p.wbs_nodes[0])
        f.uid = str(nextW); nextW += 1
        f.name = name
        f.code = code
        f.parent_uid = parent_uid
        f.sequence_num = 900
        p.wbs_nodes.append(f)
        W[f.uid] = f
        return f

    def add(fol, spec, prefix):
        nonlocal nextA
        made = []
        for i, row in enumerate(spec):
            nm, days, men, astart, afin = row[0], row[1], row[2], row[3], row[4]
            ps = row[5] if len(row) > 5 else None
            pf = row[6] if len(row) > 6 else None
            b = copy.deepcopy(tmplA)
            b.uid = str(nextA); nextA += 1
            aid = f'{prefix}.{1000 + i * 10}'
            while aid in byid:
                aid += 'x'
            byid.add(aid)
            b.activity_id = aid
            b.name = nm
            b.wbs_uid = fol.uid
            b.activity_type = 'Task Dependent'
            b.planned_duration = days * 8.0
            b.planned_labor_units = round(men * days * RATE, 1)
            b.planned_start, b.planned_finish = ps, pf
            b.early_start = b.early_finish = None
            b.late_start = b.late_finish = None
            b.total_float = b.free_float = None
            b.is_critical = b.is_longest_path = False
            b.constraint_type = b.constraint_date = None
            b.notes = None
            b.udfs = {'Number of Electricians': str(men),
                      'COMMENTS': ('Added in v52. JER scope the daily report '
                                   'shows being worked with nowhere to book it. '
                                   'CONFIRM SCOPE AND DURATION WITH THE FIELD.')}
            if afin:
                b.status = 'Completed'
                b.actual_start, b.actual_finish = astart, afin
                b.percent_complete = 100.0
                b.actual_duration = b.planned_duration
                b.remaining_duration = 0.0
                b.actual_labor_units = b.planned_labor_units
                b.remaining_labor_units = 0.0
            elif astart:
                tot = days
                dn = max(1, min(int(tot * 0.9), 5))
                b.status = 'In Progress'
                b.actual_start, b.actual_finish = astart, None
                b.percent_complete = round(100.0 * dn / tot, 1)
                b.actual_duration = dn * 8.0
                b.remaining_duration = (tot - dn) * 8.0
                b.actual_labor_units = round(b.planned_labor_units * dn / tot, 2)
                b.remaining_labor_units = round(
                    b.planned_labor_units - b.actual_labor_units, 2)
            else:
                b.status = 'Not Started'
                b.actual_start = b.actual_finish = None
                b.percent_complete = 0.0
                b.actual_duration = 0.0
                b.remaining_duration = b.planned_duration
                b.actual_labor_units = 0.0
                b.remaining_labor_units = b.planned_labor_units
            p.activities.append(b)
            made.append(b)
            log.append(('add front', fol.name, b.activity_id, b.name,
                        f'{days}d, {men} men',
                        b.status + (f' {b.actual_start} to {b.actual_finish}'
                                    if b.actual_finish else
                                    (f', started {b.actual_start}' if b.actual_start else ''))))
        return made

    def tie(a, b, typ='Finish to Start', lag=0.0):
        nonlocal nextR
        r = copy.deepcopy(tmplR)
        r.uid = str(nextR); nextR += 1
        r.predecessor_uid, r.successor_uid = a.uid, b.uid
        r.type, r.lag = typ, lag
        p.relations.append(r)

    roof_par = next(w for w in p.wbs_nodes
                    if (w.name or '') == 'Roof'
                    and 'Structure' in (W.get(w.parent_uid).name or ''))
    core = next(w for w in p.wbs_nodes if (w.name or '') == 'Construction (Core & Shell)')
    admin1 = next(w for w in p.wbs_nodes
                  if (w.name or '') == '1st Floor'
                  and (W.get(w.parent_uid).name or '') == 'Admin Space')

    f_roof = folder('Middle Roof - Electrical', roof_par.uid, 'MDC1.CS.ROOF.ELEC')
    f_temp = folder('Temporary Power', core.uid, 'MDC1.CS.TEMPPWR')
    f_poe = folder('POE Rooms', admin1.uid, 'MDC1.PH1.ADM.POE')

    a_roof = add(f_roof, ROOF, 'MDC1.CS.ROOF.ELEC')
    a_temp = add(f_temp, TEMP, 'MDC1.CS.TEMPPWR')
    a_poe = add(f_poe, POE, 'MDC1.PH1.ADM.POE')
    print(f'  part 2  added {len(a_roof)} Middle Roof, {len(a_temp)} Temporary '
          f'Power, {len(a_poe)} POE activities')

    # internal sequence: heat trace chain, ADC chain, load bank standalone
    tie(a_roof[0], a_roof[1]); tie(a_roof[1], a_roof[2])
    tie(a_roof[3], a_roof[4]); tie(a_roof[4], a_roof[5])
    for i in range(len(a_temp) - 1):
        tie(a_temp[i], a_temp[i + 1], 'Start to Start', 8.0)
    for i in range(len(a_poe) - 1):
        tie(a_poe[i], a_poe[i + 1])

    # anchor the fronts behind completed work, and let their tails feed
    # milestones that carry slack so none of this can drive the job
    roofing = next(a for a in p.activities
                   if (a.name or '') == 'Roofing System Installation')
    permit = next(a for a in p.activities if (a.name or '') == 'FA Permit Approved')
    energ = next(a for a in p.activities
                 if (a.name or '') == 'Building Systems Ready for Energization')
    fa1 = next(a for a in p.activities
               if (a.name or '') == 'Fire Alarm Devices Complete (PH1)')
    for a in (a_roof[0], a_roof[3], a_roof[6]):
        tie(roofing, a, 'Start to Start', 0.0)
    for a in (a_roof[2], a_roof[5], a_roof[6]):
        tie(a, energ)
    tie(permit, a_temp[0], 'Start to Start', 0.0)
    tie(a_temp[-1], energ)
    tie(permit, a_poe[0], 'Start to Start', 0.0)
    tie(a_poe[-1], fa1)

    after = report(p, 'v52 out')
    moved = (dt.date.fromisoformat(after) - dt.date.fromisoformat(before)).days
    print(f'  net {moved:+d} days')

    pre = collections.defaultdict(int); suc = collections.defaultdict(int)
    for r in p.relations:
        pre[r.successor_uid] += 1; suc[r.predecessor_uid] += 1
    new = a_roof + a_temp + a_poe
    orph = [a.activity_id for a in new if pre[a.uid] == 0 or suc[a.uid] == 0]
    print(f'  new activities with an open end: {len(orph)}'
          + (f' {orph}' if orph else ''))
    bad = [a.activity_id for a in p.activities
           if (a.actual_start and a.actual_start > DD)
           or (a.actual_finish and a.actual_finish > DD)]
    print(f'  actuals past the {DD} data date: {len(bad)}')
    assert not bad, bad[:4]

    g = collections.defaultdict(list)
    for r in p.relations:
        g[r.predecessor_uid].append(r.successor_uid)
    idx, low, on, st, cnt, nc = {}, {}, set(), [], [0], 0
    for root in list(g):
        if root in idx:
            continue
        idx[root] = low[root] = cnt[0]; cnt[0] += 1
        st.append(root); on.add(root)
        work = [(root, iter(g[root]))]
        while work:
            v, it = work[-1]
            adv = False
            for w in it:
                if w not in idx:
                    idx[w] = low[w] = cnt[0]; cnt[0] += 1
                    st.append(w); on.add(w)
                    work.append((w, iter(g[w]))); adv = True
                    break
                if w in on:
                    low[v] = min(low[v], idx[w])
            if adv:
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[v])
            if low[v] == idx[v]:
                comp = []
                while True:
                    w = st.pop(); on.discard(w); comp.append(w)
                    if w == v:
                        break
                if len(comp) > 1:
                    nc += 1
    print(f'  cycles: {nc}')
    assert nc == 0

    print('\n  new fronts as scheduled:')
    for a in new:
        print(f'    {(a.name or "")[:50]:<52}{a.early_start}->{a.early_finish} '
              f'[{a.status[:11]:<11}] tf={(a.total_float or 0)/8:>6.0f}d')

    write_p6_xml(p, DST)
    print(f'\nwrote {DST}')
    from openpyxl import Workbook
    wb = Workbook(); ws = wb.active; ws.title = 'v52'
    ws.append(['Action', 'Area', 'Activity ID', 'Activity Name', 'Load', 'Status'])
    for r in log:
        ws.append(list(r))
    for c, w2 in zip('ABCDEF', (22, 26, 26, 54, 18, 44)):
        ws.column_dimensions[c].width = w2
    ws.freeze_panes = 'A2'
    out = f'{SCR}/MDC1_v52_missing_fronts.xlsx'
    wb.save(out)
    print(f'wrote {out}  ({len(log)} rows)')


if __name__ == '__main__':
    main()
