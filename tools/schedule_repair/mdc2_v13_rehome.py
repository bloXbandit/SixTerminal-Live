"""MDC2 v13: put the added scope under the existing phase and room folders.

The earlier passes hung new work off folders of their own, 32 of them at the
root. That is wrong. MDC2 already has the right structure and MDC3 shows the
convention: a gallery lives under its phase's data hall, not in a Galleries
folder of its own.

    MDC-3- INT / Phase 1 (Build-Out) / Data Hall & Gallery (DH 202)
                 / Data Hall 202 / GL 203 East

So every added row is re-pointed into the folder it belongs in, new folders
are created only where a room genuinely has none (the HV rooms, the gallery
and data hall sides, ERR rooms, ductbanks, roof MEP, shafts), and every
invented folder is deleted. Fire Alarm and Indirect / Support Labour stay at
the top, which is where MDC3 keeps them.

Only wbs_uid changes. No activity, relation, duration, hour or date is touched.
"""
import sys, re, collections, copy
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SRC, DST, ORIG = sys.argv[1], sys.argv[2], sys.argv[3]

def main():
    p = load_xml(SRC)
    o = load_xml(ORIG)
    oid = {a.activity_id for a in o.activities}
    W = {w.uid: w for w in p.wbs_nodes}
    kids = collections.defaultdict(list)
    for w in p.wbs_nodes: kids[w.parent_uid].append(w)
    root = next(w for w in p.wbs_nodes if w.parent_uid is None or w.parent_uid not in W)
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    fin0 = max((a.early_finish or '' for a in p.activities))
    tot0 = sum(a.planned_labor_units or 0 for a in p.activities)
    n0 = len(p.activities)

    def path(w):
        s = []
        while w is not None: s.append(w.name); w = W.get(w.parent_uid)
        return ' / '.join(reversed(s))
    def find(name, under=None):
        """the one existing folder with this name, optionally under a named ancestor"""
        hits = [w for w in p.wbs_nodes if w.name == name]
        if under:
            hits = [w for w in hits if under in path(w)]
        hits = [w for w in hits if 'Fire Alarm' not in path(w) or under == 'Fire Alarm']
        return hits[0] if len(hits) >= 1 else None

    nextW = max(int(w.uid) for w in p.wbs_nodes if str(w.uid).isdigit()) + 1
    made_nodes = []
    def child(parent, name, code, seq=100):
        """an existing child of this parent by that name, or a new one"""
        nonlocal nextW
        for c in kids.get(parent.uid, []):
            if c.name == name: return c
        tmpl = kids.get(parent.uid, [None])[0] or parent
        w = copy.deepcopy(tmpl); w.uid = str(nextW); nextW += 1
        w.name = name[:100]; w.code = code[:40]; w.parent_uid = parent.uid
        w.sequence_num = seq
        p.wbs_nodes.append(w); kids[parent.uid].append(w); W[w.uid] = w
        made_nodes.append(w); return w

    PH  = {n: find(f'Phase {n} (Build-Out)') for n in (1, 2, 3)}
    DHF = {1: find('Data Hall (DH 202)'), 2: find('Data Hall (DH 201)'),
           3: find('Data Hall (DH 101)')}
    CS  = find('Building Construction (Core & Shell)')
    SU  = find('Structure / Underground')
    SLB = find('Slabs')
    LVL = {n: next(c for c in kids[SLB.uid] if c.name == f'Level {n}') for n in (1, 2, 3)}
    EXT = find('Exterior/Site Utilities')
    ROOF = find('Roof', 'Core & Shell')
    for k, v in (('phases', PH), ('data halls', DHF)):
        assert all(v.values()), f'{k} not all found'
    assert CS and SU and SLB and EXT and ROOF

    def dest(a):
        i = a.activity_id or ''
        m = re.match(r'MDC2\.PH([123])\.GL(\d{3})([EW])\.', i)
        if m:
            n, rm, side = int(m.group(1)), m.group(2), m.group(3)
            par = child(DHF[n], f'GL {rm} {"East" if side=="E" else "West"}',
                        f'GL{rm}{side}', 200 + int(rm))
            return par
        m = re.match(r'MDC2\.PH([123])\.GL(\d{3})\.', i)
        if m:
            n, rm = int(m.group(1)), m.group(2)
            return child(DHF[n], f'GL {rm}', f'GL{rm}', 200 + int(rm))
        m = re.match(r'MDC2\.PH([123])\.GAL(\d{3})\.', i)
        if m:   # the EQP pull and terminate sets, named for the east side
            n, rm = int(m.group(1)), m.group(2)
            return child(DHF[n], f'GL {rm} East', f'GL{rm}E', 200 + int(rm))
        m = re.match(r'MDC2\.PH([123])\.DH(\d{3})([EW])\.', i)
        if m:
            n, rm, side = int(m.group(1)), m.group(2), m.group(3)
            return child(DHF[n], f'DH {rm} {"East" if side=="E" else "West"}',
                         f'DH{rm}{side}', 100 + (1 if side == 'E' else 2))
        m = re.match(r'MDC2\.PH([123])\.HV\.(\d{3})\.', i)
        if m:
            n, rm = int(m.group(1)), m.group(2)
            hv = child(PH[n], 'HV Rooms', f'HVROOMSPH{n}', 55)
            return child(hv, f'HV {rm}', f'HV{rm}', int(rm))
        m = re.match(r'MDC2\.PH([123])\.HVR(\d{3})\.', i)
        if m:
            n, rm = int(m.group(1)), m.group(2)
            hv = child(PH[n], 'HV Rooms', f'HVROOMSPH{n}', 55)
            return child(hv, f'HVR {rm}-R', f'HVR{rm}R', 500 + int(rm))
        m = re.match(r'MDC2\.PH([123])\.ERR(\d{3})\.', i)
        if m:
            n, rm = int(m.group(1)), m.group(2)
            er = next(c for c in kids[PH[n].uid] if c.name == 'Electrical Rooms')
            return child(er, f'ERR {rm}', f'ERR{rm}', 900 + int(rm))
        if re.match(r'MDC2\.PH1\.ADM\.', i):
            adm = next(c for c in kids[PH[1].uid] if c.name == 'Admin Space')
            return next(c for c in kids[adm.uid] if c.name == '1st Floor')
        m = re.match(r'MDC2\.PH([123])\.CUP\.(\d{2})\.', i)
        if m:
            n, ln = int(m.group(1)), int(m.group(2))
            cup = next(c for c in kids[PH[n].uid] if c.name == 'CUP')
            ml = child(cup, 'Mech Line-ups', f'MECHLINEUPS{n}', 20)
            return child(ml, f'Lineup {ln}', f'LINEUP{ln}', ln)
        m = re.match(r'MDC2\.PH([123])\.CUP\.(EH|WH)\.', i)
        if m:
            n = int(m.group(1))
            cup = next(c for c in kids[PH[n].uid] if c.name == 'CUP')
            return child(cup, 'Level 1 -Rough-Ins / Room Builds', f'L1ROUGHIN{n}', 10)
        m = re.match(r'MDC2\.ST\.L([123])\.A(\d+)\.', i)
        if m:
            lv, ar = int(m.group(1)), int(m.group(2))
            return child(LVL[lv], f'Area {ar}', f'AREA{ar}', ar)
        if re.match(r'MDC2\.ST\.SHF\.', i):
            return child(SU, 'Shafts', 'SHAFTS', 60)
        m = re.match(r'MDC2\.UTLI\.(Nrth|Sth)\.', i)
        if m:
            s = 'North' if m.group(1) == 'Nrth' else 'South'
            return child(EXT, f'Ductbanks {s}', f'DUCTBANK{s[0]}', 10 if s == 'North' else 20)
        if re.match(r'MDC2\.ROOF\.MEP\.', i):
            return child(ROOF, 'MEP', 'ROOFMEP', 10)
        if re.match(r'MDC2\.PH3\.CLOUT\.', i):
            return next(c for c in kids[PH[3].uid] if c.name == 'Close-Out')
        return None

    added = [a for a in p.activities if a.activity_id not in oid]
    print(f'rows I added earlier: {len(added)}')
    moved = 0; left = collections.Counter()
    for a in added:
        if (a.activity_id or '').startswith(('MDC2.FA.', 'MDC2.IND.')):
            left['Fire Alarm / Indirect, stay at top level'] += 1; continue
        d = dest(a)
        if d is None:
            left['no rule, left where it is'] += 1
            print(f'   UNMAPPED {a.activity_id:26} {a.name[:44]}')
            continue
        if a.wbs_uid != d.uid: a.wbs_uid = d.uid; moved += 1
    print(f'rows re-pointed into existing structure: {moved}')
    for k, v in left.items(): print(f'   {v:4}  {k}')
    print(f'folders created, only where a room had none: {len(made_nodes)}')
    for w in made_nodes[:40]: print(f'   {path(w)}')
    if len(made_nodes) > 40: print(f'   ... and {len(made_nodes)-40} more')

    # delete every folder that is now empty and was not in the original file
    ocodes = {str(w.code) for w in o.wbs_nodes}
    onames = {(w.name, (W.get(w.parent_uid).name if W.get(w.parent_uid) else None))
              for w in o.wbs_nodes}
    keep_top = {'Fire Alarm', 'Indirect / Support Labour (JER)'}
    for _ in range(8):
        use = collections.Counter(a.wbs_uid for a in p.activities)
        haskid = collections.Counter(w.parent_uid for w in p.wbs_nodes)
        drop = {w.uid for w in p.wbs_nodes
                if not use.get(w.uid) and not haskid.get(w.uid)
                and str(w.code) not in ocodes and w.name not in keep_top
                and w.uid != root.uid}
        if not drop: break
        p.wbs_nodes = [w for w in p.wbs_nodes if w.uid not in drop]
    W2 = {w.uid: w for w in p.wbs_nodes}
    orphan = [a for a in p.activities if a.wbs_uid not in W2]
    print(f'\nactivities left pointing at a deleted folder: {len(orphan)}')
    assert not orphan

    k2 = collections.defaultdict(list)
    for w in p.wbs_nodes: k2[w.parent_uid].append(w)
    print(f'\ntop level now ({len(k2[root.uid])} folders):')
    for c in sorted(k2[root.uid], key=lambda x: (x.sequence_num or 0, x.name)):
        n = 0
        stack = [c]
        while stack:
            x = stack.pop(); n += sum(1 for a in p.activities if a.wbs_uid == x.uid)
            stack += k2.get(x.uid, [])
        print(f'   {c.name[:46]:48} {n:5} activities')

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    tot = sum(a.planned_labor_units or 0 for a in p.activities)
    print(f'\nactivities {n0} -> {len(p.activities)}   hours {tot0:,.0f} -> {tot:,.0f}')
    print(f'wbs nodes {len(o.wbs_nodes)} originally, {len(p.wbs_nodes)} now')
    print(f'finish {fin0} -> {max((a.early_finish or "" for a in p.activities))}')
    assert len(p.activities) == n0 and abs(tot - tot0) < 1
    write_p6_xml(p, DST)
    print(f'wrote {DST}')

main()
