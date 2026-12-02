#!/usr/bin/env python3
"""
MDC1 v53.  Advance the data date to 2026-11-24 on the November daily report,
add the Southland clash rework, and credit the fronts the dailies evidence.

The November document carries 96 entries from 11/09 to 11/24, 74 of them on
13 dates we had never seen.  Our evidence now runs to 11/24 rather than 11/10.

NEW SCOPE: the Southland clash.  Three entries show rework nobody had
visibility of, in neither schedule and not in the field questions document
because until this file arrived there was no sign of it:

    11/17  Demo 600' of 3" conduit for crashing with other trade (Southland)
    11/18  For Crashing with other tray (Southland conduit), we Removed 100'
           of 30" wide Ladder tray at Middle roof
    11/21  Placing Supports and running 3" conduit for ADC's (Southland Crash)

Three activities are added for it.  The demo and the tray removal are booked
complete on those dates.  The ADC reroute runs from 11/20 and is open, and it
makes the ADC conduit row added in v52 understated, which is noted on that
row rather than silently re-estimated.

THIRD FLOOR IS THE PENTHOUSE, per the field.  So Lewis Lloyd's 13 entries of
conduit, box, wire pull and device install on "3rd floor N" are Penthouse
North, which we already carry as the Generator Rooms - North fire alarm
scope.  Those rows are started rather than a new floor being invented, which
is what the field call was for.

ER 208 needs no action.  We carry ER 101-110 and ER 201-214, and Holder
carries ER 101-107 and ER 201-214, so the 11/10 entry naming ER202 and ER208
lands on rooms both schedules already have.  What neither carries is ERR 208
to ERR 214; we and Holder both stop at ERR 101, ERR 201, ERR 202.  Since the
ER rooms exist in both files and the ERR ones exist in neither, the likeliest
reading is that the foreman writes ERR for ER, so question A3 is a naming
check rather than six missing rooms.

Progress is capped at 90 per cent of duration and never reduced, so nothing
is claimed finished that was not reported finished.
"""
import sys, re, json, copy, collections, datetime as dt
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
SRC = f'{SCR}/MDC1_logic_repaired_v52.xml'
DST = f'{SCR}/MDC1_logic_repaired_v53.xml'
OLD_DD, NEW_DD = '2026-11-09', '2026-11-24'
CAP = 0.90
RATE = 141.0 / (3 * 9)
log = []

CLASH = [
    ('Demo 3" Conduit - Southland Clash (Middle Roof)',      3, 10,
     '2026-11-17', '2026-11-17',
     "600 feet demolished. Daily 11/17: Demo 600' of 3\" conduit for "
     "crashing with other trade (Southland)."),
    ('Remove 30" Ladder Tray - Southland Clash (Middle Roof)', 2, 10,
     '2026-11-18', '2026-11-18',
     "100 feet removed. Daily 11/18: For Crashing with other tray (Southland "
     "conduit), we Removed 100' of 30\" wide Ladder tray at Middle roof."),
    ('ADC Conduit Reroute - Southland Clash (Middle Roof)',  10, 8,
     '2026-11-20', None,
     "Daily 11/20 and 11/21: Placing Supports and running 3\" conduit for "
     "ADC's (reroute) (Southland Crash). Duration is an estimate; the reroute "
     "was still running at the data date."),
]


def wd(a, b):
    d1, d2 = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
    if d2 < d1:
        return 0
    n, cur = 0, d1
    while cur < d2:
        cur += dt.timedelta(days=1)
        if cur.weekday() < 5:
            n += 1
    return n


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
    print(f'  {label:<36}' + '   '.join(bits))
    return end


def progress(a, start, data_date, cap=CAP, note=None):
    """set or extend progress, never past the cap, never backwards"""
    total = max(1, int(round((a.planned_duration or 8) / 8)))
    was = (a.actual_duration or 0) / 8
    done = max(was, min(total * cap, wd(start, data_date)))
    done = max(1.0, done)
    if done <= was + 1e-9 and a.actual_start:
        return False
    u = a.planned_labor_units or 0.0
    a.status = 'In Progress'
    a.actual_start = a.actual_start or start
    a.actual_finish = None
    a.actual_duration = done * 8.0
    a.remaining_duration = max(0.0, total - done) * 8.0
    a.percent_complete = round(100.0 * done / total, 1)
    a.actual_labor_units = round(u * done / total, 2)
    a.remaining_labor_units = round(u - a.actual_labor_units, 2)
    if note:
        a.udfs = dict(a.udfs or {})
        a.udfs['COMMENTS'] = (note + ' ' + (a.udfs.get('COMMENTS') or ''))[:1000]
    return True


def main():
    nov = json.load(open(f'{SCR}/work/mdc1_daily_nov.json'))
    print(f'November daily report: {len(nov)} entries, '
          f'{min(r["date"] for r in nov)} to {max(r["date"] for r in nov)}, '
          f'{len({r["date"] for r in nov})} dates')

    p = load_xml(SRC)
    W = {w.uid: w for w in p.wbs_nodes}

    def pth(a):
        o, w = [], W.get(a.wbs_uid)
        while w:
            o.append(w.name or '')
            w = W.get(w.parent_uid)
        return ' / '.join(reversed(o))

    before = report(p, f'v52 in  (data date {OLD_DD})')
    p.data_date = NEW_DD
    mid = report(p, f'  data date -> {NEW_DD}, no credit')

    # ---- 1. roll everything already in progress forward ------------------
    n1 = 0
    for a in p.activities:
        if not a.actual_start or a.actual_finish:
            continue
        if (a.activity_type or '').endswith('Milestone'):
            continue
        if progress(a, a.actual_start, NEW_DD):
            n1 += 1
    print(f'  step 1  rolled {n1} in-progress activities to {NEW_DD}')

    # ---- 2. credit the fronts the November dailies evidence --------------
    FRONTS = [
        (r'Heat Trace', '2026-11-06',
         '18 November daily entries name heat trace at the Middle Roof.'),
        (r'ADC Lighting', '2026-11-07',
         '8 November daily entries name ADC lighting or conduit.'),
        (r'Load Bank \(Middle Roof\)', '2026-11-09',
         '7 November daily entries name the 4" load bank conduit.'),
        (r'Tower Crane Feeder Conduit', '2026-11-02',
         'Temp power ran through the window: E-house feeder, grounding, '
         'manholes, MV conduit proofing, trailer city.'),
        (r'POE-1st Floor', '2026-11-09',
         'Daily 11/09: pipe and boxes in the POE rooms for the smoke '
         'detectors and strobes.'),
    ]
    n2 = 0
    for pat, start, note in FRONTS:
        for a in p.activities:
            if not re.search(pat, a.name or ''):
                continue
            if a.actual_finish:
                continue
            if progress(a, start, NEW_DD, note=f'v53: {note}'):
                log.append(('credit front', pth(a).split(' / ')[-1],
                            a.activity_id, a.name, 'from the November dailies',
                            f'In Progress, {a.percent_complete}%'))
                n2 += 1
    print(f'  step 2  credited {n2} rows on the named fronts')

    # ---- 3. third floor is the penthouse: start Penthouse North FA -------
    north = [w.uid for w in p.wbs_nodes
             if (w.name or '') == 'Generator Rooms - North']
    n3 = 0
    for a in p.activities:
        if a.wbs_uid not in north or a.actual_finish:
            continue
        if progress(a, '2026-11-09', NEW_DD,
                    note='v53: the field confirms the third floor is the '
                         'penthouse, so Lewis Lloyd\'s 13 entries of conduit, '
                         'box, wire pull and device install on "3rd floor N" '
                         'are this scope.'):
            log.append(('start, 3rd floor = penthouse north', 'Penthouse North',
                        a.activity_id, a.name, 'Not Started',
                        f'In Progress, {a.percent_complete}%'))
            n3 += 1
    print(f'  step 3  started {n3} Penthouse North rows (3rd floor N)')

    # ---- 4. the Southland clash rework ----------------------------------
    roofelec = next(w for w in p.wbs_nodes
                    if (w.name or '') == 'Middle Roof - Electrical')
    tmplA = next(a for a in p.activities if a.activity_type == 'Task Dependent')
    tmplR = p.relations[0]
    nextA = max(int(a.uid) for a in p.activities if str(a.uid).isdigit()) + 1
    nextR = max(int(r.uid) for r in p.relations if str(r.uid).isdigit()) + 1
    byid = {a.activity_id for a in p.activities}
    made = []
    for i, (nm, days, men, astart, afin, why) in enumerate(CLASH):
        b = copy.deepcopy(tmplA)
        b.uid = str(nextA); nextA += 1
        aid = f'MDC1.CS.ROOF.ELEC.{2000 + i * 10}'
        while aid in byid:
            aid += 'x'
        byid.add(aid)
        b.activity_id = aid
        b.name = nm
        b.wbs_uid = roofelec.uid
        b.activity_type = 'Task Dependent'
        b.planned_duration = days * 8.0
        b.planned_labor_units = round(men * days * RATE, 1)
        b.planned_start = b.planned_finish = None
        b.early_start = b.early_finish = None
        b.late_start = b.late_finish = None
        b.total_float = b.free_float = None
        b.is_critical = b.is_longest_path = False
        b.constraint_type = b.constraint_date = None
        b.notes = None
        b.udfs = {'Number of Electricians': str(men),
                  'COMMENTS': f'Added in v53. Rework from the clash with '
                              f'Southland. {why} NOT IN HOLDER\'S SCHEDULE. '
                              f'This is a coordination failure with cost '
                              f'attached and should be raised with the GC.'}
        if afin:
            b.status = 'Completed'
            b.actual_start, b.actual_finish = astart, afin
            b.percent_complete = 100.0
            b.actual_duration = b.planned_duration
            b.remaining_duration = 0.0
            b.actual_labor_units = b.planned_labor_units
            b.remaining_labor_units = 0.0
        else:
            b.status = 'Not Started'
            b.actual_start = b.actual_finish = None
            b.percent_complete = 0.0
            b.actual_duration = 0.0
            b.remaining_duration = b.planned_duration
            b.actual_labor_units = 0.0
            b.remaining_labor_units = b.planned_labor_units
            progress(b, astart, NEW_DD)
        p.activities.append(b)
        made.append(b)
        log.append(('add, Southland clash rework', 'Middle Roof - Electrical',
                    b.activity_id, b.name, f'{days}d, {men} men', b.status))
    # sequence the rework and hang it off the roof front, feeding the reroute
    def tie(a, b, typ='Finish to Start', lag=0.0):
        nonlocal nextR
        r = copy.deepcopy(tmplR)
        r.uid = str(nextR); nextR += 1
        r.predecessor_uid, r.successor_uid = a.uid, b.uid
        r.type, r.lag = typ, lag
        p.relations.append(r)
    adc_conduit = next(a for a in p.activities
                       if '1" Conduit Install - ADC Lighting' in (a.name or ''))
    adc_install = next(a for a in p.activities
                       if 'ADC Lighting Install & Final Connections' in (a.name or ''))
    tie(adc_conduit, made[0]); tie(made[0], made[1]); tie(made[1], made[2])
    tie(made[2], adc_install)
    print(f'  step 4  added {len(made)} Southland clash rework activities')
    # flag the v52 ADC row as understated
    adc_conduit.udfs = dict(adc_conduit.udfs or {})
    adc_conduit.udfs['COMMENTS'] = (
        'v53: UNDERSTATED. The Southland clash forced 600 feet of 3" conduit '
        'and 100 feet of tray out and the ADC route to change, so this '
        'duration no longer reflects the work. Re-estimate with the field. '
        + (adc_conduit.udfs.get('COMMENTS') or ''))[:1000]

    after = report(p, f'v53 out (data date {NEW_DD})')
    print(f'  data date cost '
          f'{(dt.date.fromisoformat(mid) - dt.date.fromisoformat(before)).days:+d}d, '
          f'credit recovered '
          f'{(dt.date.fromisoformat(mid) - dt.date.fromisoformat(after)).days:+d}d, '
          f'net {(dt.date.fromisoformat(after) - dt.date.fromisoformat(before)).days:+d}d')

    bad = [a.activity_id for a in p.activities
           if (a.actual_start and a.actual_start > NEW_DD)
           or (a.actual_finish and a.actual_finish > NEW_DD)]
    print(f'  actuals past the data date: {len(bad)}')
    assert not bad, bad[:4]
    pre = collections.defaultdict(int); suc = collections.defaultdict(int)
    for r in p.relations:
        pre[r.successor_uid] += 1; suc[r.predecessor_uid] += 1
    orph = [a.activity_id for a in made if pre[a.uid] == 0 or suc[a.uid] == 0]
    print(f'  new rows with an open end: {len(orph)}')
    assert not orph, orph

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

    write_p6_xml(p, DST)
    print(f'wrote {DST}')
    from openpyxl import Workbook
    wb = Workbook(); ws = wb.active; ws.title = 'v53'
    ws.append(['Change', 'Area', 'Activity ID', 'Activity Name', 'Evidence', 'Result'])
    for r in log:
        ws.append(list(r))
    for c, w2 in zip('ABCDEF', (30, 26, 28, 50, 34, 30)):
        ws.column_dimensions[c].width = w2
    ws.freeze_panes = 'A2'
    out = f'{SCR}/MDC1_v53_nov24_update.xlsx'
    wb.save(out)
    print(f'wrote {out}  ({len(log)} rows)')


if __name__ == '__main__':
    main()
