#!/usr/bin/env python3
"""
MDC3 INT-52: load the labour hours.

Four steps, each grounded in something other than a target number:

  1  restate the 2,337 already-loaded rows from 8 to 10 h/man-day (your rate)
  2  load 142 JER rows whose count is inferable from a loaded row of the same
     activity in this same file, once equipment tags are stripped from names
  3  load six named groups with crews proposed per activity
  4  report the gap to 600k rather than close it by inflating crews

CUP is left exactly as is. WBO rows and other trades are not touched.
Hours are written to BOTH the activity and its resource assignment, because
the file carries 9,333 assignments against MDC-3-Direct Labor and the two
must agree. New rows get a new assignment against that same resource.
"""
import sys, re, collections, copy
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml

SRC=sys.argv[1]; DST=sys.argv[2]
H=10.0
RES_UID='4320'          # MDC-3-Direct Labor
RATE=126.76
log=[]

GROUPS=[  # shape regex, men, why
 (r'^red tag', 2, 'contractor verification walk-down, two men with a checklist'),
 (r'hes stub ups verification', 2, 'stub-up verification, two men'),
 (r'set fan walls', 4, 'electrical connection crew on the fan wall set'),
 (r'install mep overhead', 6, 'overhead support and rough-in gang'),
 (r'set skid', 4, 'skid set and connect'),
 (r'form base', 3, 'equipment base forming'),
]

def main():
    p=load_xml(SRC)
    W={w.uid:w for w in p.wbs_nodes}
    def chain(a):
        o=[];w=W.get(a.wbs_uid)
        while w: o.append(w.name or ''); w=W.get(w.parent_uid)
        return list(reversed(o))
    def area(a): return ' / '.join(chain(a))
    def cnt(a):
        v=(a.udfs or {}).get('Number of Electricians')
        try: return int(str(v).strip())
        except Exception: return None
    def days(a): return (a.planned_duration or 0)/8
    def shape(n):
        n=re.sub(r'\*+',' ',n or '')
        n=re.sub(r'\b[A-Z]{2,5}[-–][A-Z0-9]{1,8}(?:[-–][A-Z0-9]{1,8})*\b',' TAG ',n)
        n=re.sub(r'\b[A-Z]{2,5}\d{1,4}\b',' TAG ',n)
        n=re.sub(r'\s*\([^)]*\)',' ',n)
        n=re.sub(r'\s*-\s*(Data Cent\w*.*|Mech Line ?Up.*|L\d.*|DH \d+.*|GL \d+.*|Segment.*|Pour.*)$','',n,flags=re.I)
        n=re.sub(r'\b(ER|ERR|MV|HV|GL|DH|GEN)\s*\d{1,3}\b',' ',n,flags=re.I)
        n=re.sub(r'\d+',' ',n)
        n=re.sub(r'[^a-z ]+',' ',n.lower())
        return re.sub(r'\s+',' ',n).strip()
    WBO=re.compile(r'\*+\s*WBO|\bWBO\b')
    MILE=lambda a:(a.activity_type or '').endswith('Milestone')
    CUP=lambda a: bool(re.search(r'\bCUP\b', area(a)+' '+(a.name or ''), re.I))

    asg=collections.defaultdict(list)
    for x in (p.resource_assignments or []): asg[x.activity_uid].append(x)
    nextRA=max((int(x.uid) for x in (p.resource_assignments or []) if str(x.uid).isdigit()), default=1)+1

    def set_hours(a, men, basis):
        nonlocal nextRA
        d=days(a)
        if d<=0 or men<=0: return False
        new=round(men*H*d,1)
        old=a.planned_labor_units or 0
        pct=0.0
        if a.actual_finish: pct=1.0
        elif old>0: pct=min(1.0,(a.actual_labor_units or 0)/old)
        elif (a.percent_complete or 0): pct=(a.percent_complete or 0)/100.0
        a.udfs=dict(a.udfs or {}); a.udfs['Number of Electricians']=str(men)
        a.planned_labor_units=new
        a.actual_labor_units=round(new*pct,2)
        a.remaining_labor_units=round(new-a.actual_labor_units,2)
        ex=asg.get(a.uid)
        if ex:
            tot=sum(y.planned_units or 0 for y in ex) or 1.0
            for y in ex:
                sh=(y.planned_units or 0)/tot
                y.planned_units=round(new*sh,2)
                y.actual_units=round(a.actual_labor_units*sh,2)
                y.remaining_units=round(y.planned_units-y.actual_units,2)
                y.rate=y.rate or RATE
                y.planned_cost=round(y.planned_units*(y.rate or RATE),2)
                y.actual_cost=round(y.actual_units*(y.rate or RATE),2)
        else:
            RA=type((p.resource_assignments or [None])[0])
            y=copy.deepcopy((p.resource_assignments or [None])[0])
            y.uid=str(nextRA); nextRA+=1
            y.activity_uid=a.uid; y.resource_uid=RES_UID; y.role_uid=None
            y.planned_units=new
            y.actual_units=a.actual_labor_units
            y.remaining_units=round(new-a.actual_labor_units,2)
            y.rate=RATE
            y.planned_cost=round(new*RATE,2); y.actual_cost=round(y.actual_units*RATE,2)
            p.resource_assignments.append(y); asg[a.uid].append(y)
        log.append((area(a).split(' / ')[1] if len(area(a).split(' / '))>1 else '-',
                    a.activity_id, a.name, men, round(d,2), round(old,1), new, basis))
        return True

    before=sum(a.planned_labor_units or 0 for a in p.activities)
    print(f'in : {before:,.0f} h on {sum(1 for a in p.activities if a.planned_labor_units or 0)} loaded rows')

    # step 1
    n1=0
    for a in p.activities:
        if CUP(a) or MILE(a) or WBO.search(a.name or ''): continue
        c=cnt(a)
        if c and (a.planned_labor_units or 0) and days(a)>0:
            if set_hours(a,c,'1 restated 8 to 10 h/man-day'): n1+=1
    print(f'step 1  restated {n1} rows to {H:.0f} h/man-day  -> {sum(a.planned_labor_units or 0 for a in p.activities):,.0f} h')

    # templates from the now-restated loaded rows
    tmpl={}
    for a in p.activities:
        c=cnt(a)
        if c and (a.planned_labor_units or 0) and days(a)>0:
            tmpl.setdefault(shape(a.name),collections.Counter())[c]+=1

    # step 2
    n2=0
    for a in p.activities:
        if CUP(a) or MILE(a) or WBO.search(a.name or '') or (a.planned_labor_units or 0): continue
        if re.search(r'\bLLE\b', area(a)): continue
        s=shape(a.name)
        if s in tmpl and days(a)>0:
            if set_hours(a,tmpl[s].most_common(1)[0][0],f'2 inferred from loaded "{s[:30]}"'): n2+=1
    print(f'step 2  loaded {n2} inferable rows              -> {sum(a.planned_labor_units or 0 for a in p.activities):,.0f} h')

    # step 3
    n3=0
    for pat,men,why in GROUPS:
        for a in p.activities:
            if CUP(a) or MILE(a) or WBO.search(a.name or '') or (a.planned_labor_units or 0): continue
            if re.search(pat, shape(a.name)) or re.search(pat,(a.name or ''),re.I):
                if set_hours(a,men,f'3 crew judgement, {why}'): n3+=1
    print(f'step 3  loaded {n3} rows in the named groups    -> {sum(a.planned_labor_units or 0 for a in p.activities):,.0f} h')

    after=sum(a.planned_labor_units or 0 for a in p.activities)
    ra=sum(x.planned_units or 0 for x in (p.resource_assignments or []))
    print(f'\nout: {after:,.0f} h   assignments {len(p.resource_assignments or []):,} summing {ra:,.0f} h')
    assert abs(after-ra)<2, f'activity units {after} and assignment units {ra} disagree'
    print(f'activity units and assignment units agree')
    print(f'cost at ${RATE}/h: ${after*RATE/1e6:,.1f}M')
    # what is still unloaded
    un=[a for a in p.activities if not (a.planned_labor_units or 0) and not MILE(a)]
    print(f'\nstill unloaded: {len(un)} rows')
    for k,v in collections.Counter(
        'CUP' if CUP(a) else 'WBO' if WBO.search(a.name or '') else
        'LLE' if re.search(r"\bLLE\b",area(a)) else 'other / needs a call'
        for a in un).most_common():
        print(f'   {k:<24}{v:>5}')
    print(f'\ngap to 600,000 h: {600000-after:,.0f}')
    write_p6_xml(p,DST)
    print(f'wrote {DST}')
    import json
    json.dump([list(r) for r in log], open('/tmp/claude-0/s/872804745886/scratchpad/work/mdc3_load_log.json','w'))

main()
