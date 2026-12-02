#!/usr/bin/env python3
"""
MDC1 electrician counts: apply the reviewed values to v50 and v53.

v50 keeps its 10/31 data date and becomes the October baseline with correct
counts; v53 becomes v54 at 11/24.  Only the "Number of Electricians" field is
touched.  Durations, logic, actuals and hours are left exactly as they are, so
the effect on the labour curve can be seen before anything is done about hours.

Order of basis, the same as MDC3 v48 and v49:
  1 workbook, exact activity ID
  2 workbook, same activity name in the same room type
  3 workbook, same activity name in another room type
  4 crew judgement, stated per row
  5 Overhead Rough In Electrical/ FA, set to 8 on instruction

Left alone on instruction: everything in the CUP, whatever it currently says.
Left alone on principle: milestones, WBO rows another trade owns, the JER
payroll records whose field is a weekly headcount rather than a crew, and any
activity that is not JER electrical scope.

No number is spread across unrelated activities.  Where one value does repeat,
it is the same activity in different areas, such as the 17 under-slab
Electrical rows, one per slab pour.
"""
import sys, re, collections, openpyxl, datetime as dt
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
BOOK = f'{SCR}/mvcx_src/8357af98-MDC_MV-Comissioning_-_Duration-Labor.xlsx'
JOBS = [('v50', 'v50_counts'), ('v53', 'v54')]
PLAUSIBLE_MAX = 14
OH_ELEC_FA = 8

JUDGEMENT = [
    (r'prefab (supports|boxes)',             4, 'bench prefab, two pairs'),
    (r'demo .*conduit|remove .*ladder tray',  6, 'demolition gang'),
    (r'heat trace cable pull',                4, 'cable gang plus terminator'),
    (r'rigid conduit install',                6, 'two 3-man rigid crews'),
    (r'4" rigid conduit',                     5, 'large rigid, bender plus four placing'),
    (r'1" conduit install|conduit install',   4, 'two pairs on small conduit'),
    (r'adc conduit reroute',                  6, 'rigid install crew, rerouting'),
    (r'adc lighting install|install lights',  3, 'fixture crew of three'),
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
    (r'support / administrative',             6, 'admin support crew'),
]
NOT_OURS = re.compile(
    r'rebar|pour slab|slab on (grade|deck)|concrete|stone subbase|vapor barrier|'
    r'cure|sealer|excavat|backfill|grade beam|deep foundation|ductbank|precast|'
    r'form & tie|undercut|compact|subgrade|blasting|landscap|hardscape|grading|'
    r'wet utilit|site utilit|mobilize|e&s control|roofing|roof detailing|'
    r'roof equipment|structural steel|temporary dry in|plumbing|telecom|'
    r'mechanical pip|drywall|paint|floor finish|ceiling grid|tape finish|caulk|'
    r'framing|insulation|urea tank', re.I)


def norm(n):
    n = re.sub(r'\*+', ' ', n or '')
    n = re.sub(r'\s*\([^)]*\)\s*$', '', n).strip().lower()
    n = re.sub(r'[^a-z0-9]+', ' ', n)
    n = re.sub(r'\b(wbo|wbs)\b', ' ', n)
    n = n.replace('overhead', 'oh').replace('penatration', 'penetration')
    n = re.sub(r'\brough ins?\b', 'rough in', n)
    n = re.sub(r'\bte rminations\b', 'terminations', n)
    return re.sub(r'\s+', ' ', n).strip()


def family(s):
    for pat, fam in ((r'\bHV\s*1\d{2}|HV Rooms', 'HV Rooms'),
                     (r'\bMV\s*1\d{2}|MV Rooms', 'MV Rooms'),
                     (r'\bERR?\s*[12]\d{2}|Electrical Rooms', 'ER Rooms'),
                     (r'Data Hall|\bDH\s*\d{3}', 'Data hall'),
                     (r'\bCUP\b', 'CUP'),
                     (r'Gen\s*3\d{2}|Generator Rooms', 'Generator Rooms')):
        if re.search(pat, s, re.I):
            return fam
    return None


def read_book():
    wb = openpyxl.load_workbook(BOOK, data_only=True)
    byid, byfam, anyname = {}, {}, {}
    for sn in wb.sheetnames:
        rows = list(wb[sn].iter_rows(values_only=True))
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
        for r in rows[hi + 1:]:
            if not r or r[ec] in (None, ''):
                continue
            try:
                men = int(float(r[ec]))
            except Exception:
                continue
            aid = str(r[ic] or '').strip()
            nm = norm(str(r[nc] or ''))
            if aid:
                byid[aid] = men
            byfam.setdefault((sn, nm), men)
            anyname.setdefault(nm, (men, sn))
    return byid, byfam, anyname


def run(src, dst, byid, byfam, anyname):
    p = load_xml(f'{SCR}/MDC1_logic_repaired_{src}.xml')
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

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    before = max((a.early_finish or '' for a in p.activities))

    chg = collections.Counter()
    log = []
    for a in p.activities:
        path = pth(a)
        name = a.name or ''
        if 'Labour Record' in path or (a.activity_type or '').endswith('Milestone'):
            continue
        if re.search(r'\*+\s*WBO|\bWBO\b', name):
            continue
        if re.search(r'\bCUP\b', path + ' ' + name, re.I):
            chg['cup, left alone on instruction'] += 1
            continue
        cur = cnt(a)
        n = norm(name)

        new = basis = None
        if re.search(r'oh rough in electrical fa|oh rough in fa', n):
            new, basis = OH_ELEC_FA, '5 set to 8 on instruction'
        elif a.activity_id in byid:
            new, basis = byid[a.activity_id], '1 workbook, exact activity ID'
        else:
            fam = family(path + ' ' + name)
            if fam and (fam, n) in byfam:
                new, basis = byfam[(fam, n)], f'2 workbook, same activity in {fam}'
            elif n in anyname:
                men, sn = anyname[n]
                new, basis = men, f'3 workbook, same activity in {sn}'
            else:
                for pat, men, why in JUDGEMENT:
                    if re.search(pat, name, re.I):
                        new, basis = men, f'4 crew judgement, {why}'
                        break

        if new is None:
            if cur is None and not NOT_OURS.search(name):
                chg['no basis, left blank'] += 1
            continue
        # only write where it actually changes something that needs changing
        if cur == new:
            chg['already correct'] += 1
            continue
        if cur is not None and cur <= PLAUSIBLE_MAX and basis.startswith('4'):
            chg['plausible already, judgement not imposed'] += 1
            continue
        a.udfs = dict(a.udfs or {})
        a.udfs['Number of Electricians'] = str(new)
        d = (a.planned_duration or 0) / 8
        u = a.planned_labor_units or 0
        log.append((pth(a).split(' / ')[-1], a.activity_id, name,
                    cur if cur is not None else '(blank)', new, basis,
                    round(d, 2), round(u, 1),
                    round(u / (d * new), 2) if (d and new) else ''))
        chg['changed' if cur is not None else 'filled'] += 1

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    after = max((a.early_finish or '' for a in p.activities))
    assert after == before, f'dates moved {before} -> {after}'

    band = collections.Counter()
    for a in p.activities:
        if 'Labour Record' in pth(a) or (a.activity_type or '').endswith('Milestone'):
            continue
        c = cnt(a)
        band['blank' if c is None else '1-6' if c <= 6 else '7-14' if c <= 14
             else '15-24' if c <= 24 else '25+'] += 1
    print(f'\n{src} -> {dst}   data date {p.data_date}, finish {after} (unchanged)')
    for k in sorted(chg):
        print(f'   {k:<42}{chg[k]:>5}')
    print(f'   bands now: ' + '  '.join(f'{k} {band[k]}' for k in
                                        ('1-6', '7-14', '15-24', '25+', 'blank')))
    write_p6_xml(p, f'{SCR}/MDC1_logic_repaired_{dst}.xml')
    print(f'   wrote {SCR}/MDC1_logic_repaired_{dst}.xml')
    return log


def main():
    byid, byfam, anyname = read_book()
    print(f'workbook: {len(byid)} rows keyed by activity ID, '
          f'{len(anyname)} distinct activity names')
    logs = {}
    for src, dst in JOBS:
        logs[dst] = run(src, dst, byid, byfam, anyname)

    from openpyxl import Workbook
    wb = Workbook()
    first = True
    for dst, log in logs.items():
        ws = wb.active if first else wb.create_sheet(dst)
        ws.title = dst
        first = False
        ws.append(['Area', 'Activity ID', 'Activity Name', 'Was', 'Now',
                   'Basis', 'Duration (d)', 'Hours', 'Hours per man-day now'])
        for r in sorted(log, key=lambda x: (x[5], x[2])):
            ws.append(list(r))
        ws.freeze_panes = 'A2'
        for c, w in zip('ABCDEFGHI', (24, 26, 50, 9, 7, 40, 13, 11, 20)):
            ws.column_dimensions[c].width = w
    out = f'{SCR}/MDC1_electrician_counts_applied.xlsx'
    wb.save(out)
    print(f'\nwrote {out}')
    for dst, log in logs.items():
        vals = sorted({r[4] for r in log})
        print(f'  {dst}: {len(log)} rows written, distinct values {vals}, '
              f'{len({r[2] for r in log})} distinct activity names')


if __name__ == '__main__':
    main()
