"""MDC1: name the resource MDC-1-DIR so P6 matches the one already in the pool.

The file went out with no Resource block, because the original export had
none: resource 4147 lives in the global pool, so P6 exported assignments that
only referenced it. That was the wrong read. On import P6 matches resources by
Resource ID, the short code, not by ObjectId, so with nothing to match it
dropped all 1,853 assignments. The activity level hours survived, which is why
the hours and the curve showed but the Resources tab was empty.

So the file now carries one Resource block with Id MDC-1-DIR, which is the
resource in the target database. P6 matches on that Id and attaches the
assignments to the resource already there.

Set the Resource import action to Keep Existing. Then only the assignments
come in and nothing about the resource definition, its name, calendar or
rate, is touched.
"""
import sys, re, collections
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SRC, DST, RES_ID = sys.argv[1], sys.argv[2], sys.argv[3]

def main():
    p = load_xml(SRC)
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    plan0 = sum(a.planned_labor_units or 0 for a in p.activities)
    res = p.resources[0]
    print(f'resource was  id={res.id!r} name={res.name!r} '
          f'calendar={res.calendar_uid} rate={res.rate}')
    # kept on the object for the assignment mapping, not written to the file
    res.id = RES_ID
    res.name = RES_ID
    res.type = 'Labor'
    res.is_active = True
    if res.max_units in (None, 0): res.max_units = 1.0
    # Leave the calendar alone. A resource calendar in P6 has to be a global
    # or resource calendar, and the project's own 6 day 10 hour calendar is
    # now Project type, so pointing the resource at it would be an invalid
    # reference. Left unset, the writer uses its own global default, which is
    # a valid reference, and with the resource import action on Keep Existing
    # the real resource's calendar is untouched anyway.
    res.calendar_uid = None
    print(f'resource now  id={res.id!r} name={res.name!r} '
          f'calendar left unset for the writer to default')

    # Units/Time has to be recomputed here. The reader does not restore it
    # onto the assignment, so loading a file that had it and writing again
    # silently sends every assignment out with a rate of zero, which is what
    # lets P6 wipe the hours on the first F9.
    byu = {a.uid: a for a in p.activities}
    fixed = 0
    for x in (p.resource_assignments or []):
        a = byu.get(x.activity_uid)
        if a is None: continue
        h = x.planned_units or 0
        dur = a.planned_duration or 0
        x.planned_units_per_time = round(h / dur, 4) if dur > 0 else 0.0
        remh = max(0.0, h - (x.actual_units or 0))
        remd = (a.remaining_duration if a.remaining_duration is not None else dur) or 0.0
        x.remaining_units_per_time = round(remh / remd, 4) if remd > 0 else 0.0
        if x.planned_units_per_time: fixed += 1
    print(f'Units/Time recomputed on {fixed} of {len(p.resource_assignments or [])} assignments')

    # Assignments only, pointed at the resource already in the database.
    # Their P6 login has no create privilege on Resource, so a Resource block
    # makes the import die with BoSecurityException rather than match the
    # existing one. With nothing to create there is no privilege to check.
    write_p6_xml(p, DST, include_resources=str(res.uid))

    # Their P6 login cannot create global calendars either, so the writer's
    # four scaffolding globals each log "not created as security privilege is
    # not assigned" and leave the project calendars pointing at a base that
    # does not exist. Nothing uses them: the only references are
    # BaseCalendarObjectId on the project calendars, and each of those carries
    # its own work days and holidays, so inheritance buys nothing. Dropped,
    # and those base references cleared, so the file asks P6 to create nothing
    # outside the project.
    raw = open(DST, encoding='utf-8').read()
    gids = []
    out = []
    for blk in re.split(r'(?s)(<Calendar>.*?</Calendar>)', raw):
        if blk.startswith('<Calendar>') and re.search(r'<Type>Global</Type>', blk):
            m = re.search(r'<ObjectId>(\d+)</ObjectId>', blk)
            if m: gids.append(m.group(1))
            continue
        out.append(blk)
    raw = ''.join(out)
    for g in gids:
        raw = raw.replace(f'<BaseCalendarObjectId>{g}</BaseCalendarObjectId>',
                          '<BaseCalendarObjectId xsi:nil="true" />')
    left = re.findall(r'<BaseCalendarObjectId>(\d+)</BaseCalendarObjectId>', raw)
    open(DST, 'w', encoding='utf-8').write(raw)
    print(f'dropped {len(gids)} unused global calendars {gids}; '
          f'base references still pointing at one: {len(left)}')

    raw = open(DST, encoding='utf-8', errors='replace').read()
    blocks = re.findall(r'<Resource>.*?</Resource>', raw, re.S)
    print(f'\nResource blocks written: {len(blocks)}')
    for b in blocks:
        g = lambda t: (re.search(rf'<{t}>(.*?)</{t}>', b) or [None, '(nil)'])[1]
        print(f'   Id={g("Id")!r}  Name={g("Name")!r}  ObjectId={g("ObjectId")}  '
              f'Type={g("ResourceType")}  Calendar={g("CalendarObjectId")}')
    ras = re.findall(r'<ResourceAssignment>.*?</ResourceAssignment>', raw, re.S)
    oids = collections.Counter(
        (re.search(r'<ResourceObjectId>(\d+)</ResourceObjectId>', r) or [None, '?'])[1]
        for r in ras)
    print(f'assignments {len(ras)}, all pointing at resource ObjectId {dict(oids)}')
    cals = re.findall(r'<Calendar>.*?</Calendar>', raw, re.S)
    print(f'\ncalendars in the file: {len(cals)}')
    for c in cals:
        g = lambda t: (re.search(rf'<{t}>(.*?)</{t}>', c) or [None, '?'])[1]
        print(f'   {g("Type"):8} {g("HoursPerDay"):>3}h/d  {g("Name")}')
    q = load_xml(DST)
    plan = sum(a.planned_labor_units or 0 for a in q.activities)
    ra = sum(x.planned_units or 0 for x in (q.resource_assignments or []))
    aa = sum(x.actual_units or 0 for x in (q.resource_assignments or []))
    print(f'\nplanned {plan0:,.0f} -> {plan:,.0f} h   assignments planned {ra:,.0f}  '
          f'actual {aa:,.0f}   agree {abs(plan-ra) < 2}')
    print(f'wrote {DST}')

main()
