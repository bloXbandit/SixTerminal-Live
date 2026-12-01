#!/usr/bin/env python3
"""
MDC1 v44.  Add the six JER electrical row types missing from every gallery.

These are JER scope that Holder carries and we did not: the FA and controls
raceway, the fan wall and CDU electrical pulls and terminations, their two
controls rows, and Install DFH.  Six rows in each of the six galleries.

Durations come from Holder: the raceway is 15 days everywhere, the other five
are 5 days everywhere, with no variation across galleries.

The logic follows the MDC3 precedent rather than being invented, because MDC3
already carries these rows with worked-out ties:

  Overhead Branch Electrical / Fire Alarm / Controls Raceway
      <- SS+6d  Drop Ceiling Grid Rods
      <- FS+2d  Upper Vesda Install
      -> SS+2d  Ceiling Grid Install
      -> FS+10d Install Ceiling Grid Devices
  Install DFH
      <- FS+0   Paint Gallery Walls (Prime First Coat)
      -> FS+0   Cable Tray Install
  Pull from EDP to Fan Walls / CDUs
      <- FS+1   Set Fan Walls / Set CDUs
      -> FS+1   Term from EDP to ...
      -> SS+0   the controls row

So the shape MDC3 uses is: the raceway runs alongside the ceiling and device
work on a Start to Start, not behind it; the pull is Finish to Start off the
equipment being set; and the controls row runs Start to Start alongside its
pull rather than after it.  That is why this needs more than FS: forcing the
raceway or the controls rows onto FS would serialise work that overlaps in
the field.  Nothing here needs Start to Finish, which appears nowhere in
MDC3's own logic for these rows.

The FA connection is the point of this version.  Holder books the galleries'
fire alarm work as a single raceway bar.  Our FA team has its own buildout
WBS, gated by FA Permit Approved and closing on Fire Alarm Devices Complete
per phase, which is already how Install Vesda is wired in these rooms.  The
new raceway row is wired the same way, in behind FA Permit Approved and out
to Fire Alarm Devices Complete, and runs SS+2d against Install Vesda per the
MDC3 precedent.  That lets Holder's single FA mention be satisfied on our
timeline without cutting across the FA buildout's own flow.

No existing tie is removed.  Every tie here is added.

Holder's own progress on the raceway is taken where he reports it: GL 202 is
actual-complete on his dates, GL 101 is started and is set In Progress rather
than finished, because he has not reported a finish.
"""
import sys, re, copy, collections, datetime as dt
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
SRC = f'{SCR}/MDC1_logic_repaired_v43.xml'
DST = f'{SCR}/MDC1_logic_repaired_v44.xml'
OUR_DD = '2026-10-31'
RATE = 141.0 / (3 * 9)          # hours per man-day in the gallery template

GALLERIES = ['101', '102', '201', '202', '203', '204']
PHASE = {'101': '3', '102': '3', '201': '2', '202': '2', '203': '2', '204': '2'}

# suffix, name, days, men, and the ties, each (direction, anchor row, type, lag days)
NEW_ROWS = [
    ('1005', 'OH Branch Electrical / Fire Alarm / Controls Raceway', 15, 9, [
        ('pred', 'MEP OH Hangers',                'Finish to Start', 0),
        ('pred', '@FA_PERMIT',                    'Finish to Start', 0),
        ('succ', 'Install Vesda',                 'Start to Start',  2),
        ('succ', 'OH Device Trim-Out',            'Finish to Start', 0),
        ('succ', '@FA_DEVICES',                   'Finish to Start', 0),
    ]),
    ('1025', 'Install DFH', 5, 5, [
        ('pred', 'In-Wall Inspections',           'Finish to Start', 0),
        ('succ', 'FanWal Feeders / Conduit',      'Finish to Start', 0),
    ]),
    ('1035', 'Fan Walls Connection - Electrical (Pull / Terminate)', 5, 7, [
        ('pred', 'FanWal Feeders / Conduit',      'Finish to Start', 0),
        ('succ', 'NETA Testing',                  'Finish to Start', 0),
    ]),
    ('1037', 'Fan Walls Connection - Controls', 5, 4, [
        ('pred', 'Fan Walls Connection - Electrical (Pull / Terminate)',
                                                  'Start to Start',  2),
        ('succ', 'NETA Testing',                  'Finish to Start', 0),
    ]),
    ('1045', 'CDUs Connection - Electrical (Pull / Terminate)', 5, 7, [
        ('pred', 'Install EDP/CDU Feeder Conduit', 'Finish to Start', 0),
        ('succ', 'NETA Testing',                  'Finish to Start', 0),
    ]),
    ('1047', 'CDUs Connection - Control', 5, 4, [
        ('pred', 'CDUs Connection - Electrical (Pull / Terminate)',
                                                  'Start to Start',  2),
        ('succ', 'NETA Testing',                  'Finish to Start', 0),
    ]),
]

# Holder's reported progress on the raceway only
RACEWAY_ACTUALS = {
    '202': ('2026-08-25', '2026-09-15', 'complete'),
    '101': ('2026-10-12', None,         'started'),
}
log = []


def workdays(a, b):
    d1, d2 = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
    n, cur = 0, d1
    while cur <= d2:
        if cur.weekday() < 5:
            n += 1
        cur += dt.timedelta(days=1)
    return n


def finish_of(p):
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    return max((a.early_finish or '' for a in p.activities))


def cycles(p):
    g = collections.defaultdict(list)
    for r in p.relations:
        g[r.predecessor_uid].append(r.successor_uid)
    idx, low, on, st, cnt, n, bad = {}, {}, set(), [], [0], 0, []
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
                    n += 1; bad.append(comp)
    return n, bad


def main():
    p = load_xml(SRC)
    wbs = {w.uid: w for w in p.wbs_nodes}
    before = finish_of(p)
    print(f'v43 in   {len(p.activities)} activities, {len(p.relations)} relations, '
          f'finish {before}')

    byname = {}
    for a in p.activities:
        byname[(a.name or '').strip()] = a
    fa_permit = next(a for a in p.activities
                     if (a.name or '').strip() == 'FA Permit Approved')
    fa_dev = {ph: next(a for a in p.activities
                       if (a.name or '').strip() == f'Fire Alarm Devices Complete (PH{ph})')
              for ph in ('2', '3')}
    print(f'  FA buildout anchors: {fa_permit.activity_id} [{fa_permit.status}], '
          + ', '.join(f'PH{k} {v.activity_id}' for k, v in fa_dev.items()))

    nextA = max(int(a.uid) for a in p.activities if str(a.uid).isdigit()) + 1
    nextR = max(int(r.uid) for r in p.relations if str(r.uid).isdigit()) + 1
    byid = {a.activity_id for a in p.activities}
    added_rows, nties = 0, 0

    for gl in GALLERIES:
        folder = next((w for w in p.wbs_nodes
                       if (w.name or '').strip() == f'GAL {gl}'), None)
        assert folder is not None, f'GAL {gl} folder missing'
        room = {(a.name or '').replace(f' (GAL {gl})', '').strip(): a
                for a in p.activities if a.wbs_uid == folder.uid}
        template = room.get('FanWal Feeders / Conduit')
        assert template is not None, f'GAL {gl} has no FanWal Feeders / Conduit'
        made = {}

        for suffix, base, days, men, _ties in NEW_ROWS:
            b = copy.deepcopy(template)
            b.uid = str(nextA); nextA += 1
            aid = f'{folder.code}.{suffix}'
            while aid in byid:
                aid += 'x'
            byid.add(aid)
            b.activity_id = aid
            b.name = f'{base} (GAL {gl})'
            b.wbs_uid = folder.uid
            b.activity_type = 'Task Dependent'
            b.planned_duration = days * 8.0
            b.remaining_duration = days * 8.0
            b.actual_duration = 0.0
            b.planned_labor_units = round(men * days * RATE, 1)
            b.remaining_labor_units = b.planned_labor_units
            b.actual_labor_units = 0.0
            b.status = 'Not Started'
            b.percent_complete = 0.0
            b.planned_start = b.planned_finish = None
            b.actual_start = b.actual_finish = None
            b.early_start = b.early_finish = None
            b.late_start = b.late_finish = None
            b.total_float = b.free_float = None
            b.is_critical = b.is_longest_path = False
            b.constraint_type = b.constraint_date = None
            b.udfs = dict(template.udfs or {})
            b.udfs['Number of Electricians'] = str(men)
            b.udfs['COMMENTS'] = (
                f'Added in v44. JER electrical scope Holder carries in the '
                f'galleries that we did not. Duration {days}d is his. Logic '
                f'follows the MDC3 precedent for the same row type.')

            # Holder's reported raceway progress
            if suffix == '1005' and gl in RACEWAY_ACTUALS:
                s, f, kind = RACEWAY_ACTUALS[gl]
                if kind == 'complete':
                    b.status = 'Completed'
                    b.actual_start, b.actual_finish = s, f
                    b.percent_complete = 100.0
                    b.actual_duration = b.planned_duration
                    b.remaining_duration = 0.0
                    b.actual_labor_units = b.planned_labor_units
                    b.remaining_labor_units = 0.0
                    b.udfs['COMMENTS'] += (
                        f' Holder reports it actual-complete {s} to {f}.')
                else:
                    # he reports it started but not finished, so hold a day back
                    done = min(days - 1, workdays(s, OUR_DD))
                    b.status = 'In Progress'
                    b.actual_start = s
                    b.percent_complete = round(100.0 * done / days, 1)
                    b.actual_duration = done * 8.0
                    b.remaining_duration = (days - done) * 8.0
                    b.actual_labor_units = round(
                        b.planned_labor_units * done / days, 1)
                    b.remaining_labor_units = round(
                        b.planned_labor_units - b.actual_labor_units, 1)
                    b.udfs['COMMENTS'] += (
                        f' Holder reports it started {s} with no finish, so it '
                        f'is {done} of {days} days rather than complete.')

            p.activities.append(b)
            made[base] = b
            added_rows += 1

        # wire them
        for suffix, base, days, men, ties in NEW_ROWS:
            me = made[base]
            for direction, anchor, rtype, lag in ties:
                if anchor == '@FA_PERMIT':
                    other = fa_permit
                elif anchor == '@FA_DEVICES':
                    other = fa_dev[PHASE[gl]]
                else:
                    other = made.get(anchor) or room.get(anchor)
                if other is None:
                    print(f'    GAL {gl}: anchor {anchor!r} not found, tie skipped')
                    continue
                r = copy.deepcopy(p.relations[0])
                r.uid = str(nextR); nextR += 1
                r.type, r.lag = rtype, lag * 8.0
                if direction == 'pred':
                    r.predecessor_uid, r.successor_uid = other.uid, me.uid
                else:
                    r.predecessor_uid, r.successor_uid = me.uid, other.uid
                p.relations.append(r)
                nties += 1
            log.append(('add row', f'GAL {gl}', me.activity_id, me.name,
                        f'{days}d, {men} men, {me.planned_labor_units}h',
                        '; '.join(f'{d} {a} {t}+{l}d' for d, a, t, l in ties)))

    print(f'  added {added_rows} activities and {nties} ties across '
          f'{len(GALLERIES)} galleries')

    after = finish_of(p)
    moved = (dt.date.fromisoformat(after) - dt.date.fromisoformat(before)).days
    print(f'\nv44 out  {len(p.activities)} activities, {len(p.relations)} relations, '
          f'finish {after}   ({"no change" if moved == 0 else f"{moved:+d} days"})')

    nc, bad = cycles(p)
    print(f'cycles: {nc}')
    assert nc == 0, bad[:2]

    pre = collections.defaultdict(int); suc = collections.defaultdict(int)
    for r in p.relations:
        pre[r.successor_uid] += 1; suc[r.predecessor_uid] += 1
    newuids = [a for a in p.activities if a.activity_id.endswith(
        tuple('.' + s for s, *_ in NEW_ROWS))]
    orph = [a.activity_id for a in newuids if pre[a.uid] == 0 or suc[a.uid] == 0]
    print(f'new rows with an open end: {len(orph)}' + (f' {orph}' if orph else ''))

    print('\ngallery spans now, against Holder\'s JER rows:')
    HOLD = {'101': ('2026-07-20', '2027-02-16'), '102': ('2026-07-20', '2027-02-16'),
            '202': ('2026-04-17', '2027-01-15')}
    for gl in GALLERIES:
        w = next(x for x in p.wbs_nodes if (x.name or '').strip() == f'GAL {gl}')
        acts = [a for a in p.activities if a.wbs_uid == w.uid]
        s = min(a.early_start or '9999' for a in acts)
        f = max(a.early_finish or '' for a in acts)
        h = HOLD.get(gl)
        extra = ''
        if h:
            d = (dt.date.fromisoformat(h[1]) - dt.date.fromisoformat(f)).days
            extra = (f'   his {h[0]} -> {h[1]}, we finish {d} days '
                     f'{"early" if d > 0 else "late"}')
        print(f'  GAL {gl}  {s} -> {f}  ({len(acts)} acts){extra}')

    write_p6_xml(p, DST)
    print(f'wrote {DST}')

    from openpyxl import Workbook
    wb = Workbook(); ws = wb.active; ws.title = 'v44 gallery scope'
    ws.append(['Action', 'Room', 'Activity ID', 'Activity Name', 'Load', 'Logic added'])
    for row in log:
        ws.append(list(row))
    for c, wd in zip('ABCDEF', (10, 10, 26, 54, 26, 96)):
        ws.column_dimensions[c].width = wd
    ws.freeze_panes = 'A2'
    out = f'{SCR}/MDC1_v44_gallery_scope.xlsx'
    wb.save(out)
    print(f'wrote {out}  ({len(log)} rows)')


if __name__ == '__main__':
    main()
