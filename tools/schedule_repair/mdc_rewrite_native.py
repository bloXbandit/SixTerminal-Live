"""Rewrite an MDC2 or MDC3 working file so P6 takes it the way it takes its own export.

The earlier files went out through the old writer and carry four defects that
P6 either rejects or quietly mishandles:
  * assignments written after relationships ("appears out of order")
  * Units/Time of zero on every assignment (hours wiped on the first F9)
  * no actual dates on assignments that carry actual hours
  * no primary resource on the activity
They also carried scaffolding global calendars the login cannot create, so the
activities fell back to Standard on import.

This reloads the file, recomputes Units/Time, writes assignments only against
the resource already in the database, then puts back the calendar and resource
blocks from the project's own P6 export, untouched, so nothing global in the
file differs from what P6 already holds.

usage: mdc_rewrite_native.py SRC DST RESOURCE_OBJECT_ID [NATIVE_EXPORT_XML]
"""
import sys, re, collections
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SRC, DST, RES_OID = sys.argv[1], sys.argv[2], sys.argv[3]
NATIVE = sys.argv[4] if len(sys.argv) > 4 else None
G = lambda b, k: (re.search(r'<%s>([^<]*)<' % k, b) or [None, None])[1]


def main():
    src_raw = open(SRC, encoding='utf-8').read()
    src_actcal = collections.Counter(re.findall(r'(?s)<Activity>.*?<CalendarObjectId>(\d+)<', src_raw))
    p = load_xml(SRC)
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    byu = {a.uid: a for a in p.activities}
    for x in (p.resource_assignments or []):
        a = byu.get(x.activity_uid)
        if a is None: continue
        h = x.planned_units or 0
        dur = a.planned_duration or 0
        x.planned_units_per_time = round(h / dur, 4) if dur > 0 else 0.0
        remh = max(0.0, h - (x.actual_units or 0))
        remd = (a.remaining_duration if a.remaining_duration is not None else dur) or 0.0
        x.remaining_units_per_time = round(remh / remd, 4) if remd > 0 else 0.0
    write_p6_xml(p, DST, include_resources=RES_OID)
    raw = open(DST, encoding='utf-8').read()

    # scaffolding globals out
    gids, out = [], []
    for blk in re.split(r'(?s)([ \t]*<Calendar>.*?</Calendar>\n?)', raw):
        if '<Calendar>' in blk and '<Type>Global</Type>' in blk:
            gids.append(G(blk, 'ObjectId')); continue
        out.append(blk)
    raw = ''.join(out)
    for g in gids:
        raw = raw.replace(f'<BaseCalendarObjectId>{g}</BaseCalendarObjectId>',
                          '<BaseCalendarObjectId xsi:nil="true" />')
    print(f'scaffolding global calendars removed: {gids}')

    if NATIVE:
        nat = open(NATIVE, encoding='utf-8').read()
        ncal = [c for c in re.findall(r'(?s)<Calendar>.*?</Calendar>', nat) if '<Type>Global</Type>' in c]
        nres = re.findall(r'(?s)<Resource>.*?</Resource>', nat)
        nrate = re.findall(r'(?s)<ResourceRate>.*?</ResourceRate>', nat)
        nat_actcal = collections.Counter(re.findall(r'(?s)<Activity>.*?<CalendarObjectId>(\d+)<', nat))
        # activities back onto the calendar the export had them on
        if len(nat_actcal) == 1 and len(src_actcal) == 1:
            old, new = next(iter(src_actcal)), next(iter(nat_actcal))
            if old != new:
                n = 0
                def sw(m):
                    nonlocal n
                    b = m.group(0)
                    if f'<CalendarObjectId>{old}</CalendarObjectId>' in b:
                        n += 1
                        return b.replace(f'<CalendarObjectId>{old}</CalendarObjectId>',
                                         f'<CalendarObjectId>{new}</CalendarObjectId>')
                    return b
                raw = re.sub(r'(?s)<Activity>.*?</Activity>', sw, raw)
                print(f'activities moved from calendar {old} back to {new}: {n}')
        anchor = '  <FinancialPeriodTemplate>'
        assert raw.count(anchor) == 1
        ins = ''.join('  ' + re.sub(r'\n\t', '\n  ', b).replace('\t', '  ') + '\n' for b in ncal + nres + nrate)
        raw = raw.replace(anchor, ins + anchor, 1)
        print(f'put back from the P6 export, untouched: {len(ncal)} global calendars, '
              f'{len(nres)} resources, {len(nrate)} rates')
    open(DST, 'w', encoding='utf-8').write(raw)
    print('wrote', DST)

main()
