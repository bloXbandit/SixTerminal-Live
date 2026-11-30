#!/usr/bin/env python3
"""
MDC1 v41.  Reverse ten actuals that JER's own daily report contradicts.

v40 closed or reopened rows against Holder's 11/03 Exhibit S, but protected
ten rows in ER 203, 212, 213 and 214 on the grounds that we had progressed
them between his data date (2026-10-23) and ours (2026-10-31), a window his
report cannot speak to.  That reasoning was sound about Holder and wrong about
the evidence available, because JER's own daily report covers the window and
contradicts those rows outright:

  2026-10-28  installing vesda rack and conduit for vesda feed in south
              ER213, ER212, ER214 on second floor
  2026-10-29  install red fire alarm conduit inside 2nd floor ER212, ER213
  2026-11-05  installing red fire alarm EMT on second floor inside of
              ER212 and ER214
  2026-10-26  installing fire alarm red EMT conduit to pipe out of ER203

Rough-in conduit and VESDA rack install inside a room cannot follow that
room's paint, floor finishes and device trim out.  We carry those three as
complete on 2026-10-29 to 10-31 in all three rooms, so they are wrong.

ER 203 rests on weaker evidence: the 10-26 entry runs conduit out of the room
rather than inside it.  It is reopened because Holder independently has it
not started and planned for 2026-12-16, so both sources point the same way.

The daily also corroborates v40 rather than challenging it in the data halls.
On 2026-10-29 the foreman recorded "Ceiling grid not completed in 2nd floor
southeast data hall closer to fan walls and gallery GL204", which is direct
field confirmation of the DH 201/202 over-claim v40 reopened, and so of the
finish date moving out.  Nothing is changed there.
"""
import sys, re, collections, json
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
SRC = f'{SCR}/MDC1_logic_repaired_v40.xml'
DST = f'{SCR}/MDC1_logic_repaired_v41.xml'
DAILY = f'{SCR}/work/mdc1_daily.json'

ROOM_SUFFIX = re.compile(r'\(([A-Za-z]{2,4}\s*\d{3}[A-Za-z]?)\)\s*$')
ROOM_ANY    = re.compile(r'\b([A-Za-z]{2,4}\s*\d{3}[A-Za-z]?)\b')

# the rows the daily contradicts, by room and by the name as our file spells it
CONTRADICTED = {
    'ER 212': ('Device Trim Out', 'Paint *WBO', 'Floor Finishes *WBO'),
    'ER 213': ('Device Trim Out', 'Paint *WBO', 'Floor Finishes *WBO'),
    'ER 214': ('Device Trim Out', 'Paint *WBO', 'Floor Finishes *WBO'),
    'ER 203': ('Device Trim Out',),
}
EVIDENCE = {
    'ER 212': '2026-10-28 vesda rack + conduit, 10-29 and 11-05 FA conduit inside the room',
    'ER 213': '2026-10-28 vesda rack + conduit, 10-29 FA conduit inside the room',
    'ER 214': '2026-10-28 vesda rack + conduit, 11-05 FA conduit inside the room',
    'ER 203': '2026-10-26 FA conduit piped out of the room; Holder also has it not started',
}
log = []


def norm_room(s):
    return re.sub(r'\s+', ' ', s.upper()).strip()


def base_name(n):
    n = re.sub(r'\*+', ' ', n or '')
    n = re.sub(r'\s*\([^)]*\)\s*$', '', n).strip().lower()
    n = re.sub(r'[^a-z0-9]+', ' ', n).strip()
    n = re.sub(r'\b(wbo|wbs)\b', ' ', n)
    return re.sub(r'\s+', ' ', n).strip()


def reopen(a):
    a.status = 'Not Started'
    a.actual_start = a.actual_finish = None
    a.actual_duration = 0.0
    a.percent_complete = 0.0
    a.remaining_duration = a.planned_duration
    a.actual_labor_units = 0.0
    a.remaining_labor_units = a.planned_labor_units


def finish_of(p):
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    return max((a.early_finish or '' for a in p.activities))


def cycles(p):
    g = collections.defaultdict(list)
    for r in p.relations:
        g[r.predecessor_uid].append(r.successor_uid)
    idx, low, on, st, cnt, n = {}, {}, set(), [], [0], 0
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
                    n += 1
    return n


def main():
    daily = json.load(open(DAILY))
    print(f'daily report: {len(daily)} foreman entries, '
          f'{min(r["date"] for r in daily)} to {max(r["date"] for r in daily)}, '
          f'{len([r for r in daily if r["date"] > "2026-10-23"])} after Holder\'s data date')

    p = load_xml(SRC)
    W = {w.uid: w for w in p.wbs_nodes}

    def room_of(a):
        m = ROOM_SUFFIX.search(a.name or '')
        if m:
            return norm_room(m.group(1))
        w = W.get(a.wbs_uid)
        while w:
            m = ROOM_ANY.search(w.name or '')
            if m:
                return norm_room(m.group(1))
            w = W.get(w.parent_uid)
        return None

    before = finish_of(p)
    print(f'v40 in   {len(p.activities)} activities, {len(p.relations)} relations, '
          f'finish {before}')

    by_room = collections.defaultdict(list)
    uid2room, byuid = {}, {}
    for a in p.activities:
        byuid[a.uid] = a
        r = room_of(a)
        if r:
            by_room[r].append(a)
            uid2room[a.uid] = r

    # ---- 1: reopen what the daily contradicts -----------------------------
    n1, missing = 0, []
    for rm, names in CONTRADICTED.items():
        want = {base_name(x) for x in names}
        hit = {}
        for a in by_room.get(rm, []):
            b = base_name(a.name)
            if b in want:
                hit.setdefault(b, []).append(a)
        for b in want:
            rows = hit.get(b, [])
            if not rows:
                missing.append((rm, b))
                continue
            for a in rows:
                if not a.actual_finish:
                    print(f'  {rm} {a.name}: already open, nothing to do')
                    continue
                log.append(('1 reopen, daily contradicts', rm, a.activity_id,
                            a.name, f'was complete {a.actual_finish}',
                            EVIDENCE[rm]))
                reopen(a)
                n1 += 1
    print(f'  step 1  reopened {n1} rows the daily report contradicts')
    if missing:
        print(f'          {len(missing)} expected rows not found: {missing}')

    # ---- 2: nothing may stay complete on top of them ----------------------
    n2 = 0
    for _ in range(8):
        pred_of = collections.defaultdict(list)
        for r in p.relations:
            pred_of[r.successor_uid].append(r)
        fixed = 0
        for a in p.activities:
            rm = uid2room.get(a.uid)
            if not a.actual_finish or rm is None:
                continue
            open_pre = [byuid[r.predecessor_uid] for r in pred_of[a.uid]
                        if byuid.get(r.predecessor_uid) is not None
                        and uid2room.get(r.predecessor_uid) == rm
                        and not byuid[r.predecessor_uid].actual_finish]
            if not open_pre or rm not in CONTRADICTED:
                continue
            log.append(('2 reopen stranded', rm, a.activity_id, a.name,
                        f'was complete {a.actual_finish}',
                        'in-room predecessor '
                        + ', '.join(q.name for q in open_pre) + ' is open'))
            reopen(a)
            fixed += 1
            n2 += 1
        if not fixed:
            break
    print(f'  step 2  reopened {n2} rows left stranded in those four rooms')

    after = finish_of(p)
    print(f'\nv41 out  {len(p.activities)} activities, {len(p.relations)} relations, '
          f'finish {after}   '
          f'({"no change" if after == before else "moved from " + before})')

    c = cycles(p)
    print(f'cycles: {c}')
    assert c == 0, 'v41 introduced a circular relationship'

    # no row in the four rooms may be complete over an open predecessor
    pred_of = collections.defaultdict(list)
    for r in p.relations:
        pred_of[r.successor_uid].append(r)
    bad = []
    for a in p.activities:
        rm = uid2room.get(a.uid)
        if not a.actual_finish or rm not in CONTRADICTED:
            continue
        for r in pred_of[a.uid]:
            q = byuid.get(r.predecessor_uid)
            if q is not None and uid2room.get(q.uid) == rm and not q.actual_finish:
                bad.append((rm, a.name, q.name))
    print(f'out-of-sequence rows left in the four rooms: {len(bad)}')
    assert not bad, bad[:5]

    write_p6_xml(p, DST)
    print(f'wrote {DST}')

    from openpyxl import Workbook
    wb = Workbook(); ws = wb.active; ws.title = 'v41 changes'
    ws.append(['Step', 'Room', 'Activity ID', 'Activity Name', 'Before',
               'Evidence from the daily report'])
    for row in log:
        ws.append(list(row))
    for c2, w in zip('ABCDEF', (28, 10, 26, 46, 30, 74)):
        ws.column_dimensions[c2].width = w
    ws.freeze_panes = 'A2'
    out = f'{SCR}/MDC1_v41_daily_change_log.xlsx'
    wb.save(out)
    print(f'wrote {out}  ({len(log)} rows)')


if __name__ == '__main__':
    main()
