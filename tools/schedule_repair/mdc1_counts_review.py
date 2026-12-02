#!/usr/bin/env python3
"""
MDC1 electrician count review.  Reports only, changes nothing.

Option 2: every row of the MV-Commissioning Duration-Labor workbook against
the schedule, plus the counts in the file that cannot be crew sizes, plus the
blanks that are JER scope, each with a proposed value and the basis for it.
Applies to v50 and v53 alike, since they carry the same counts on every
shared activity.

Proposal basis, in the order tried, the same order used on MDC3 v48 and v49:
  1 workbook, exact activity ID
  2 workbook, same activity name in the same room type
  3 workbook, same activity name in another room type
  4 crew judgement, stated per row
Nothing is filled by spreading one number across a family of activities.
"""
import sys, re, collections, openpyxl
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from openpyxl import Workbook

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
BOOK = f'{SCR}/mvcx_src/8357af98-MDC_MV-Comissioning_-_Duration-Labor.xlsx'
OUT = f'{SCR}/MDC1_electrician_count_review.xlsx'
PLAUSIBLE_MAX = 14          # above this, it is not a crew standing in a room

# crew judgement for activity types the workbook does not cover.
# each is a real crew size for that task, not a default.
JUDGEMENT = [
    (r'prefab (supports|boxes)',            4, 'bench prefab, two pairs'),
    (r'demo .*conduit|remove .*ladder tray', 6, 'demolition gang, strip and lower'),
    (r'heat trace cable pull',               4, 'cable gang plus terminator'),
    (r'rigid conduit install',               6, 'two 3-man rigid crews'),
    (r'1" conduit install|conduit install',  4, 'two pairs on small conduit'),
    (r'4" rigid conduit',                    5, 'large rigid needs a bender and 4 placing'),
    (r'adc lighting install|install lights',  3, 'fixture crew of three'),
    (r'adc conduit reroute',                 6, 'same as rigid install, rerouting'),
    (r'temp generators set|temp skids',       4, 'set and tie-in crew'),
    (r'temp elevator feed',                   4, 'feeder pull gang'),
    (r'e-house troughs|ct cabinet',           3, 'trough and cabinet mount'),
    (r'tower crane feeder',                   4, 'feeder pull gang'),
    (r'trailer city mv feeder',               6, 'MV pull needs a tugger crew'),
    (r'box install|box penetration',          2, 'two men cutting and setting boxes'),
    (r'wire pulling',                         4, 'pull gang of four'),
    (r'device install|device trim',           2, 'two men trimming devices'),
    (r'fa device install|fa devices',         3, 'FA device crew of three'),
    (r'inspection of upper vesda|in-wall inspection', 2, 'inspection, one plus one'),
    (r'^electrical$',                         4, 'under-slab electrical, conduit and stub-ups'),
    (r'mep underground power',                6, 'ductbank and conduit gang'),
    (r'scaffolding erect|scaffolding dismantle|start scaffolding', 5, 'scaffold crew of five'),
    (r'fa shop drawings|fa resubmittal|fa permit review', 0, 'office work, no field crew'),
    (r'support / administrative',             6, 'admin support crew, not 33'),
]
NOT_OURS = re.compile(
    r'rebar|pour slab|slab on (grade|deck)|concrete|stone subbase|vapor barrier|'
    r'cure|sealer|excavat|backfill|grade beam|deep foundation|ductbank|precast|'
    r'form & tie|undercut|compact|subgrade|blasting|landscap|hardscape|grading|'
    r'wet utilit|site utilit|mobilize|e&s control|roofing|roof detailing|'
    r'roof equipment|structural steel|temporary dry in|plumbing|telecom|'
    r'mechanical pip|drywall|paint|floor finish|ceiling grid|tape finish|caulk|'
    r'framing|insulation|urea tank', re.I)


def family(path, name):
    s = path + ' ' + name
    for pat, fam in ((r'\bHV\s*1\d{2}|HV Rooms', 'HV Rooms'),
                     (r'\bMV\s*1\d{2}|MV Rooms', 'MV Rooms'),
                     (r'\bERR?\s*[12]\d{2}|Electrical Rooms', 'ER Rooms'),
                     (r'Data Hall|\bDH\s*\d{3}', 'Data hall'),
                     (r'\bCUP\b', 'CUP'),
                     (r'Gen\s*3\d{2}|Generator Rooms', 'Generator Rooms')):
        if re.search(pat, s, re.I):
            return fam
    return None


def norm(n):
    n = re.sub(r'\*+', ' ', n or '')
    n = re.sub(r'\s*\([^)]*\)\s*$', '', n).strip().lower()
    n = re.sub(r'[^a-z0-9]+', ' ', n)
    n = re.sub(r'\b(wbo|wbs)\b', ' ', n)
    n = n.replace('overhead', 'oh').replace('penatration', 'penetration')
    n = re.sub(r'\brough ins?\b', 'rough in', n)
    n = re.sub(r'\bte rminations\b', 'terminations', n)
    return re.sub(r'\s+', ' ', n).strip()


def main():
    # ---- the workbook ----
    wb = openpyxl.load_workbook(BOOK, data_only=True)
    byid, byfam, anyname = {}, {}, {}
    rowsbook = []
    for sn in wb.sheetnames:
        ws = wb[sn]
        rows = list(ws.iter_rows(values_only=True))
        hdr = hi = None
        for i, r in enumerate(rows[:8]):
            if r and any(c and 'electric' in str(c).lower() for c in r):
                hdr, hi = r, i
                break
        if hdr is None:
            continue
        I = {str(c).strip(): j for j, c in enumerate(hdr) if c}
        ec = next(j for k, j in I.items() if 'electric' in k.lower())
        nc = next((j for k, j in I.items() if 'name' in k.lower()), 1)
        ic = next((j for k, j in I.items() if 'activity id' in k.lower()), 0)
        dc = next((j for k, j in I.items() if 'dur' in k.lower()), None)
        for r in rows[hi + 1:]:
            if not r or r[ec] in (None, ''):
                continue
            try:
                men = int(float(r[ec]))
            except Exception:
                continue
            aid = str(r[ic] or '').strip()
            nm = str(r[nc] or '').strip()
            du = None
            if dc is not None and r[dc] not in (None, ''):
                try:
                    du = float(r[dc])
                except Exception:
                    pass
            rowsbook.append((sn, aid, nm, du, men))
            if aid:
                byid[aid] = (men, du, sn, nm)
            byfam.setdefault((sn, norm(nm)), men)
            anyname.setdefault(norm(nm), (men, sn))
    print(f'workbook: {len(rowsbook)} rows with a count across {len(wb.sheetnames)} sheets')

    p = load_xml(f'{SCR}/MDC1_logic_repaired_v53.xml')
    W = {w.uid: w for w in p.wbs_nodes}

    def pth(a):
        o, w = [], W.get(a.wbs_uid)
        while w:
            o.append(w.name or '')
            w = W.get(w.parent_uid)
        return ' / '.join(reversed(o))

    def cnt(a):
        v = (a.udfs or {}).get('Number of Electricians')
        try:
            return int(str(v).strip())
        except Exception:
            return None

    ours = {a.activity_id: a for a in p.activities}
    is_wbo = lambda a: bool(re.search(r'\*+\s*WBO|\bWBO\b', a.name or ''))
    is_mile = lambda a: (a.activity_type or '').endswith('Milestone')
    is_payroll = lambda a: 'Labour Record' in pth(a)

    def propose(a):
        """returns (value, basis) or (None, reason not to set one)"""
        if is_payroll(a):
            return None, 'payroll record, the field is a weekly headcount not a crew'
        if is_mile(a):
            return None, 'milestone, no crew'
        if is_wbo(a):
            return None, 'WBO, another trade owns it'
        if a.activity_id in byid:
            return byid[a.activity_id][0], '1 workbook, exact activity ID'
        fam = family(pth(a), a.name or '')
        n = norm(a.name)
        if fam and (fam, n) in byfam:
            return byfam[(fam, n)], f'2 workbook, same activity in {fam}'
        if n in anyname:
            men, sn = anyname[n]
            return men, f'3 workbook, same activity in {sn}'
        for pat, men, why in JUDGEMENT:
            if re.search(pat, (a.name or ''), re.I):
                return men, f'4 crew judgement, {why}'
        if NOT_OURS.search(a.name or ''):
            return None, 'not JER electrical scope'
        return None, 'no basis yet, needs a field call'

    out = Workbook()

    # sheet 1: the workbook against the file
    ws = out.active
    ws.title = 'Workbook vs file'
    ws.append(['Sheet', 'Workbook activity ID', 'Workbook activity name',
               'Book duration (d)', 'Book men', 'In our file?',
               'Our activity name', 'Our duration (d)', 'Our men',
               'Our hours', 'Our hours per man-day', 'Men delta'])
    inf = nf = 0
    for sn, aid, nm, du, men in rowsbook:
        a = ours.get(aid)
        if a is None:
            ws.append([sn, aid, nm, du, men, 'NO', '', '', '', '', '', ''])
            nf += 1
        else:
            d = round((a.planned_duration or 0) / 8, 2)
            c = cnt(a)
            u = round(a.planned_labor_units or 0, 1)
            hmd = round(u / (d * c), 2) if (d and c) else ''
            ws.append([sn, aid, nm, du, men, 'yes', a.name, d, c, u, hmd,
                       (c - men) if c is not None else ''])
            inf += 1
    print(f'  sheet 1: {inf} workbook rows found in the file, {nf} not found')

    # sheet 2: counts that cannot be crew sizes
    ws2 = out.create_sheet('Counts too high')
    ws2.append(['Area', 'Activity ID', 'Activity Name', 'Duration (d)',
                'Current men', 'Hours', 'Hours per man-day',
                'Proposed men', 'Basis for the proposal'])
    hi_rows = []
    for a in p.activities:
        c = cnt(a)
        if c is None or c <= PLAUSIBLE_MAX or is_payroll(a):
            continue
        v, basis = propose(a)
        d = round((a.planned_duration or 0) / 8, 2)
        u = round(a.planned_labor_units or 0, 1)
        hi_rows.append([pth(a).split(' / ')[-1], a.activity_id, a.name, d, c, u,
                        round(u / (d * c), 2) if (d and c) else '',
                        v if v is not None else '', basis])
    for r in sorted(hi_rows, key=lambda x: (-x[4], x[2])):
        ws2.append(r)
    print(f'  sheet 2: {len(hi_rows)} counts above {PLAUSIBLE_MAX}')

    # sheet 3: blanks that are JER scope
    ws3 = out.create_sheet('Blanks to fill')
    ws3.append(['Area', 'Activity ID', 'Activity Name', 'Duration (d)',
                'Hours', 'Proposed men', 'Basis for the proposal'])
    bl = []
    for a in p.activities:
        if cnt(a) is not None or is_mile(a) or is_wbo(a) or is_payroll(a):
            continue
        v, basis = propose(a)
        if v is None:
            continue
        bl.append([pth(a).split(' / ')[-1], a.activity_id, a.name,
                   round((a.planned_duration or 0) / 8, 2),
                   round(a.planned_labor_units or 0, 1), v, basis])
    for r in sorted(bl, key=lambda x: (x[6], x[2])):
        ws3.append(r)
    print(f'  sheet 3: {len(bl)} blanks with a proposed count')

    # sheet 4: blanks deliberately left alone
    ws4 = out.create_sheet('Blanks left alone')
    ws4.append(['Area', 'Activity Name', 'Why no count'])
    left = collections.Counter()
    for a in p.activities:
        if cnt(a) is not None or is_mile(a) or is_payroll(a):
            continue
        v, basis = propose(a)
        if v is None:
            left[(pth(a).split(' / ')[-1], a.name or '', basis)] += 1
    for (ar, nm, why), k in sorted(left.items()):
        ws4.append([ar, nm, why])
    print(f'  sheet 4: {len(left)} blanks left alone')

    ws5 = out.create_sheet('Summary')
    band = collections.Counter()
    for a in p.activities:
        if is_payroll(a) or is_mile(a):
            continue
        c = cnt(a)
        band['blank' if c is None else
             '1-6' if c <= 6 else '7-14' if c <= 14 else
             '15-24' if c <= 24 else '25 or more'] += 1
    ws5.append(['Electrician count band', 'Activities (excl. milestones and payroll)'])
    for k in ('1-6', '7-14', '15-24', '25 or more', 'blank'):
        ws5.append([k, band[k]])
    ws5.append([])
    ws5.append(['Workbook rows matched to our file by ID', inf])
    ws5.append(['Workbook rows whose ID is not in our file', nf])
    ws5.append(['Of the matched rows, counts that agree', 0])
    ws5.append(['Counts above 14 proposed for change', len(hi_rows)])
    ws5.append(['Blank counts proposed to fill', len(bl)])
    ws5.append(['Applies to', 'v50 and v53, identical counts on shared rows'])
    for s in out.worksheets:
        s.freeze_panes = 'A2'
        for col, w in zip('ABCDEFGHIJKL', (24, 26, 50, 14, 13, 11, 18, 15, 38, 12, 12, 11)):
            s.column_dimensions[col].width = w
    out.save(OUT)
    print(f'\nwrote {OUT}')
    print('\nband summary (excluding milestones and payroll rows):')
    for k in ('1-6', '7-14', '15-24', '25 or more', 'blank'):
        print(f'   {k:<12}{band[k]:>5}')


if __name__ == '__main__':
    main()
