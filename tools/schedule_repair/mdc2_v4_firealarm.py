"""MDC2 v4: build the Fire Alarm WBS, mirroring MDC1 and MDC3.

MDC3 holds its fire alarm scope in its own branch, Fire Alarm / Level N /
room family / room, with four row types at a 10 hour man-day:

  Install VESDA Rack            3d   3 men    90 h   one per electrical room
  Install FA Panel             10d   2 men   200 h
  FA Device Install             5d   2 men   100 h
  FA Testing & Commissioning    5d   2 men   100 h
  Start Scaffolding            45d   4 men  1800 h   one per building

MDC2 has the same room families with the same sequence and the same suffix
numbering, so the insertion points carry over: the VESDA rack goes in after
Paint and before Testing and Inspections, which is where MDC3 puts it. MDC2
has fifteen MV rooms where MDC3 has twelve valve rooms, so those take the
three row panel, device, test set and chain room to room.

Nothing existing is removed. The overhead rough-in rows that already carry FA
in their name stay exactly as they are; this is the device and panel scope
that was never in the schedule.
"""
import sys, re, collections, copy
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SRC, DST = sys.argv[1], sys.argv[2]
H = 10.0          # hours per man day, as MDC1 and MDC3 now carry
CAL = 8.0         # the file's calendar, hours per day

def main():
    p = load_xml(SRC)
    byid = {a.activity_id: a for a in p.activities}
    byuid = {a.uid: a for a in p.activities}
    W = {w.uid: w for w in p.wbs_nodes}
    root = next(w for w in p.wbs_nodes if w.parent_uid is None or w.parent_uid not in W)
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    fin0 = max((a.early_finish or '' for a in p.activities))

    nextW = max(int(w.uid) for w in p.wbs_nodes if str(w.uid).isdigit()) + 1
    nextA = max(int(a.uid) for a in p.activities if str(a.uid).isdigit()) + 1
    nextR = max(int(r.uid) for r in p.relations if str(r.uid).isdigit()) + 1
    ids = {a.activity_id for a in p.activities}
    tmplA = next(a for a in p.activities if a.activity_type == 'Task Dependent')
    tmplW = next(w for w in p.wbs_nodes if w.parent_uid == root.uid)
    tmplR = p.relations[0]

    wbs_by_code = {}
    def node(code, name, parent, seq):
        nonlocal nextW
        if code in wbs_by_code: return wbs_by_code[code]
        w = copy.deepcopy(tmplW); w.uid = str(nextW); nextW += 1
        w.code = code; w.name = name; w.parent_uid = parent.uid; w.sequence_num = seq
        p.wbs_nodes.append(w); wbs_by_code[code] = w
        return w

    fa = node('MDC2.FA', 'Fire Alarm', root, 8000)

    made = []
    def act(aid, name, wbs, days, men, note):
        nonlocal nextA
        a = copy.deepcopy(tmplA); a.uid = str(nextA); nextA += 1
        while aid in ids: aid += 'x'
        ids.add(aid)
        a.activity_id = aid; a.name = name; a.wbs_uid = wbs.uid
        a.activity_type = 'Task Dependent'
        a.planned_duration = a.remaining_duration = days * CAL
        a.actual_duration = 0.0
        a.status = 'Not Started'; a.percent_complete = 0.0
        a.planned_labor_units = a.remaining_labor_units = round(men * H * days, 1)
        a.actual_labor_units = 0.0
        a.planned_start = a.planned_finish = None
        a.actual_start = a.actual_finish = None
        a.early_start = a.early_finish = a.late_start = a.late_finish = None
        a.total_float = a.free_float = None
        a.is_critical = a.is_longest_path = False
        a.constraint_type = a.constraint_date = None
        a.notes = None
        a.udfs = {'Number of Electricians': str(men), 'Comments': note[:248]}
        p.activities.append(a); made.append(a); byid[aid] = a
        return a

    have = {(r.predecessor_uid, r.successor_uid) for r in p.relations}
    fwd = collections.defaultdict(set)
    for r in p.relations: fwd[r.predecessor_uid].add(r.successor_uid)
    def reaches(src, dst):
        seen = {src}; stack = [src]
        while stack:
            x = stack.pop()
            for y in fwd.get(x, ()):
                if y == dst: return True
                if y not in seen: seen.add(y); stack.append(y)
        return False
    ties = []; refused = []
    def tie(a, b, typ='Finish to Start', lag=0.0):
        nonlocal nextR
        if a is None or b is None or a.uid == b.uid: return False
        if (a.uid, b.uid) in have: return False
        if reaches(b.uid, a.uid):
            refused.append((a.activity_id, b.activity_id)); return False
        r = copy.deepcopy(tmplR); r.uid = str(nextR); nextR += 1
        r.predecessor_uid = a.uid; r.successor_uid = b.uid
        r.type = typ; r.lag = float(lag)
        p.relations.append(r); have.add((a.uid, b.uid)); fwd[a.uid].add(b.uid)
        ties.append((a.activity_id, b.activity_id, typ)); return True

    def inroom(prefix, needle):
        """the row in this room whose name contains needle"""
        for a in p.activities:
            if (a.activity_id or '').startswith(prefix) and needle.lower() in (a.name or '').lower():
                return a
        return None

    # ---- electrical rooms: one VESDA rack each, after Paint, before Testing
    er = sorted({(m.group(1), m.group(2)) for m in
                 (re.match(r'MDC2\.(PH[123])\.ER\.(\d{3})\.', a.activity_id or '')
                  for a in p.activities) if m}, key=lambda x: x[1])
    lvl = {}
    n_er = 0
    for ph, rm in er:
        L = 'L1' if rm.startswith('1') else 'L2'
        ln = node(f'MDC2.FA.{L}', f'Level {L[1]}', fa, 10 if L == 'L1' else 20)
        fam = node(f'MDC2.FA.{L}.ER', 'Electrical Rooms', ln, 10)
        rn = node(f'MDC2.FA.{L}.ER.{rm}', f'ER {rm}', fam, int(rm))
        lvl[rm] = L
        pre_row = inroom(f'MDC2.{ph}.ER.{rm}.', 'Paint')
        suc_row = inroom(f'MDC2.{ph}.ER.{rm}.', 'Testing and Inspections')
        a = act(f'MDC2.FA.ER.{rm}.1000', f'Install VESDA Rack (ER {rm})', rn, 3, 3,
                'VESDA rack and sampling pipe in the electrical room. Follows paint '
                'and feeds testing and inspections, the same place MDC3 carries it.')
        tie(pre_row, a); tie(a, suc_row); n_er += 1
    print(f'electrical rooms: {n_er} VESDA racks')

    # ---- generator rooms: device install, after OH Lighting, before Final Branch Tie-Ins
    gens = sorted({m.group(1) for m in
                   (re.match(r'MDC2\.GEN\.(\d{3})\.', a.activity_id or '')
                    for a in p.activities) if m})
    ph_n = node('MDC2.FA.PH', 'Penthouse', fa, 30)
    gfam = node('MDC2.FA.PH.GEN', 'Generator Rooms', ph_n, 10)
    for rm in gens:
        rn = node(f'MDC2.FA.PH.GEN.{rm}', f'Gen {rm}', gfam, int(rm))
        a = act(f'MDC2.FA.GEN.{rm}.1000', f'FA Device Install (Gen {rm})', rn, 5, 2,
                'Fire alarm devices in the generator room. Follows overhead lighting '
                'and feeds the final branch tie-ins.')
        tie(inroom(f'MDC2.GEN.{rm}.', 'OH Lighting'), a)
        tie(a, inroom(f'MDC2.GEN.{rm}.', 'Final Branch Tie-Ins'))
    print(f'generator rooms: {len(gens)} device installs')

    # ---- MV rooms: panel, devices, test, chained room to room
    mv = sorted({m.group(1) for m in
                 (re.match(r'MDC2\.MV\.(\d{3})\.', a.activity_id or '')
                  for a in p.activities) if m})
    mfam = node('MDC2.FA.MV', 'MV Rooms', fa, 40)
    prev_last = None; prev_first = None
    for rm in mv:
        rn = node(f'MDC2.FA.MV.{rm}', f'MV {rm}', mfam, int(rm))
        a1 = act(f'MDC2.FA.MV.{rm}.1000', f'Install FA Panel (MV {rm})', rn, 10, 2,
                 'Fire alarm panel in the MV room, the three row set MDC3 carries in '
                 'its valve rooms: panel, then devices, then test.')
        a2 = act(f'MDC2.FA.MV.{rm}.1010', f'FA Device Install (MV {rm})', rn, 5, 2,
                 'Fire alarm devices in the MV room, after the panel is set.')
        a3 = act(f'MDC2.FA.MV.{rm}.1020', f'FA Testing & Commissioning (MV {rm})', rn, 5, 2,
                 'Fire alarm test and commissioning for the MV room.')
        tie(a1, a2); tie(a2, a3)
        anchor = (inroom(f'MDC2.MV.{rm}.', 'Overhead Rough In/ FA')
                  or inroom(f'MDC2.MV.{rm}.', 'Overhead Rough In'))
        tie(anchor, a1)
        # room to room is one FA crew walking the building, not fifteen rooms
        # in a queue. Chaining the test of one room to the panel of the next
        # makes 15 rooms x 20 days a 300 day serial line and drives the
        # project. The panel crew moves on as the device crew follows, so the
        # next room's panel starts when this room's panel finishes: Start to
        # Start with the panel duration as the lag.
        if prev_first is not None:
            tie(prev_first, a1, 'Start to Start', 10 * CAL)
        prev_first = a1
        prev_last = a3
    print(f'MV rooms: {len(mv)} x 3 rows')

    # every MV room's test feeds its phase Level 3 Cx start, from the file's
    # own WBS branch, so no room is left dangling
    CXM = {'Phase 1':'MDC2.MIL.PH1.1000','Phase 2':'MDC2.MIL.PH2.9000',
           'Phase 3':'MDC2.MIL.PH3.9000'}
    def phase_of(a):
        w = W.get(a.wbs_uid); names = []
        while w is not None: names.append(w.name); w = W.get(w.parent_uid)
        for n in names:
            for k in CXM:
                if n.startswith(k): return k
        return None
    n_mvcx = 0
    for rm in mv:
        t = byid.get(f'MDC2.FA.MV.{rm}.1020')
        src = inroom(f'MDC2.MV.{rm}.', 'Overhead Rough In')
        ph = phase_of(src) if src is not None else None
        m = byid.get(CXM.get(ph or '', 'MDC2.MIL.PH1.1000'))
        if tie(t, m): n_mvcx += 1
    print(f'MV fire alarm tests tied into Level 3 Cx start: {n_mvcx}')

    # ---- data halls: devices then test, one set per phase
    dh = sorted({m.group(1) for m in
                 (re.match(r'MDC2\.(PH[123])\.DA\.HA\.', a.activity_id or '')
                  for a in p.activities) if m})
    for ph in dh:
        L = {'PH3': 'L1', 'PH2': 'L2', 'PH1': 'L2'}[ph]
        ln = node(f'MDC2.FA.{L}', f'Level {L[1]}', fa, 10 if L == 'L1' else 20)
        fam = node(f'MDC2.FA.{L}.DH', 'Data Halls & Galleries', ln, 20)
        rn = node(f'MDC2.FA.{L}.DH.{ph}', f'Data Hall {ph}', fam, int(ph[-1]))
        a1 = act(f'MDC2.FA.DH.{ph}.1000', f'FA Device Install (Data Hall {ph})', rn, 20, 4,
                 'Fire alarm devices across the data hall. Follows the ceiling grid '
                 'and device install and feeds the hall finishes.')
        a2 = act(f'MDC2.FA.DH.{ph}.1010', f'FA Testing & Commissioning (Data Hall {ph})',
                 rn, 10, 2,
                 'Fire alarm test and commissioning for the data hall.')
        tie(a1, a2)
        # the devices go up with the rest of the ceiling work, not after it.
        # An FS tie here puts 30 days inside the ceiling to paint run, which is
        # the critical path, and pushes the whole job three weeks for no reason
        # a foreman would recognise. Start to Start off the ceiling device
        # install, test after the trim out, then paint.
        tie(inroom(f'MDC2.{ph}.DA.HA.', 'Ceiling Mounted Device Install'), a1,
            'Start to Start', 0.0)
        tie(inroom(f'MDC2.{ph}.DA.HA.', 'Lighting / MEP Trim Out'), a2)
        # the test belongs with commissioning, not inside the paint and floor
        # finish run. Putting it before Final Paint buys the job two weeks of
        # delay for a test nobody waits on to paint a wall.
        tie(a2, byid.get({'PH1':'MDC2.MIL.PH1.1000','PH2':'MDC2.MIL.PH2.9000',
                          'PH3':'MDC2.MIL.PH3.9000'}[ph]))
    print(f'data halls: {len(dh)} x 2 rows')

    # ---- scaffolding, one row, off Finish Precast
    sc = node('MDC2.FA.SCAF', 'Scaffolding', fa, 5)
    s = act('MDC2.FA.SCAF.1000', 'Start Scaffolding - Fire Alarm', sc, 45, 4,
            'Scaffolding for the high fire alarm device work, the same single row '
            'MDC3 carries at level 1.')
    tie(byid.get('MDC2.MIL.1390'), s)
    for rm in mv[:1]:
        tie(s, byid.get(f'MDC2.FA.MV.{rm}.1000'))

    hrs = sum(a.planned_labor_units or 0 for a in made)
    print(f'\nFA activities created {len(made)}, ties {len(ties)}, refused {len(refused)}')
    print(f'FA hours {hrs:,.0f} h   (MDC3 carries 13,140 h)')
    g = collections.Counter(re.sub(r'\s*\([^)]*\)', '', a.name).strip() for a in made)
    for k, v in g.most_common(): print(f'   {v:4}  {k}')
    danglers = [a.activity_id for a in made
                if not any(r.successor_uid == a.uid for r in p.relations)
                or not any(r.predecessor_uid == a.uid for r in p.relations)]
    print(f'FA rows with an open end: {len(danglers)}  {danglers[:6]}')

    # cycles
    gg = collections.defaultdict(list)
    for r in p.relations: gg[r.predecessor_uid].append(r.successor_uid)
    idx = {}; low = {}; on = {}; st = []; cnt = [0]; bad = []
    for rt in list(gg):
        if rt in idx: continue
        work = [(rt, iter(gg[rt]))]
        idx[rt] = low[rt] = cnt[0]; cnt[0] += 1; st.append(rt); on[rt] = True
        while work:
            x, it = work[-1]; adv = False
            for w in it:
                if w not in idx:
                    idx[w] = low[w] = cnt[0]; cnt[0] += 1
                    st.append(w); on[w] = True
                    work.append((w, iter(gg[w]))); adv = True; break
                elif on.get(w): low[x] = min(low[x], idx[w])
            if adv: continue
            work.pop()
            if work: low[work[-1][0]] = min(low[work[-1][0]], low[x])
            if low[x] == idx[x]:
                comp = []
                while True:
                    w = st.pop(); on[w] = False; comp.append(w)
                    if w == x: break
                if len(comp) > 1: bad.append(comp)
    print(f'cycles: {len(bad)}')
    assert not bad

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    fin = max((a.early_finish or '' for a in p.activities))
    print(f'finish {fin0} -> {fin}')
    for mid in ('MDC2.MIL.PH1.1060','MDC2.MIL.PH2.9040','MDC2.MIL.PH3.9040'):
        a = byid.get(mid)
        if a: print(f'  {a.name[:40]:42} {a.early_finish}')
    mx = max((len(str(v)) for a in p.activities for v in (a.udfs or {}).values() if v), default=0)
    print(f'activities {len(p.activities):,}  relations {len(p.relations):,}  longest UDF {mx}')
    write_p6_xml(p, DST)
    print(f'wrote {DST}')

main()
