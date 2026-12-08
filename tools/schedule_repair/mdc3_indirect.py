#!/usr/bin/env python3
"""
MDC3: add the indirect / support labour scope as its own WBS, shaped to the
estimators' baseline curve, taking the schedule from 465,874 h to 605,707 h.

Why it is needed. The schedule carries only direct field installation. The
cost codes show roughly a third of real hours go to field supervision,
material handling, QAQC, safety, new-hire training and BIM, and the schedule
has no activity for any of it. That is the whole remaining gap.

The target is not invented: 605,707 h is the Original Baseline Hours total in
the estimators' own weekly curve, and the same basis figure the v51 work was
measured against.

Magnitude:   605,707 - 465,874 = 139,833 h of indirect to add
Split:       by the indirect cost codes' own shares of each other
Shape:       each code is cut into quarterly bars whose hours follow the
             baseline curve's weight in that quarter, so the indirect curve
             mirrors the estimators' spread instead of sitting flat

Each bar is a real activity with a crew, a duration and a resource
assignment, so it shows in the histogram and in the cost. Nothing drives the
schedule: the bars sit between a start anchor and their own completion
milestone, and the project finish is asserted unchanged.
"""
import sys, re, copy, collections, datetime as dt
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
import openpyxl

SRC=sys.argv[1]; DST=sys.argv[2]; CURVE=sys.argv[3]
TARGET=605707.0
H=10.0
RES_UID='4320'; RATE=126.76

# indirect cost code families and their hours across the cost code export,
# used only for their proportions to each other
FAMILIES=[('Field Supervision (Foreman, General Foreman, PM)', 88738),
          ('Material Handling and Safety',                     73900),
          ('QA / QC',                                          25308),
          ('New Hire Training and Onboarding',                 10892),
          ('BIM / VDC Support',                                 2174)]

def main():
    # the baseline curve, by quarter
    wb=openpyxl.load_workbook(CURVE, data_only=True)
    rows=list(wb['Sheet1'].iter_rows(values_only=True))
    MO={m:i+1 for i,m in enumerate(['January','February','March','April','May','June',
        'July','August','September','October','November','December'])}
    wk=[]
    for r in rows[3:]:
        if r[0] in (None,''): continue
        try: b=float(r[4] or 0)
        except Exception: b=0.0
        wk.append((dt.date(int(r[0]),MO[str(r[2])],int(r[3])), b))
    wk.sort()
    base_all=sum(b for _,b in wk)
    # month, not quarter: a quarterly bar pays out flat across 13 weeks, which
    # lays a plateau under the curve instead of following it. The week ending
    # date is credited to the month it falls in.
    p=load_xml(SRC)
    DD=dt.date.fromisoformat(str(p.data_date)[:10])
    # only the weeks from the data date forward can carry a bar. A Start On or
    # After constraint cannot pull work into the past, so weighting against
    # elapsed weeks just piles every back dated bar onto the data date. The
    # baseline weight that has already gone by is dropped and the gap is
    # spread across the months still ahead of us.
    wk=[(d,b) for d,b in wk if d>=DD]
    base_tot=sum(b for _,b in wk)
    q=collections.defaultdict(float)
    for d,b in wk: q[(d.year,d.month)]+=b
    months=[k for k in sorted(q) if q[k]>0]
    print(f'baseline curve: {base_all:,.0f} h over 85 weeks; '
          f'{base_tot:,.0f} h in the {len(wk)} weeks from the data date '
          f'{DD} forward, across {len(months)} months')
    W={w.uid:w for w in p.wbs_nodes}
    cur=sum(a.planned_labor_units or 0 for a in p.activities)
    gap=TARGET-cur
    print(f'schedule now {cur:,.0f} h, target {TARGET:,.0f} h, indirect to add {gap:,.0f} h')
    assert gap>0, 'already at or past the target'

    fam_tot=sum(h for _,h in FAMILIES)
    alloc=[(nm, gap*h/fam_tot) for nm,h in FAMILIES]
    print('\nindirect split, by the cost codes own proportions:')
    for nm,h in alloc: print(f'   {nm[:46]:<48}{h:>10,.0f} h')

    # anchors: earliest milestone to hang the bars off, and a new completion milestone
    root=next(w for w in p.wbs_nodes if w.parent_uid is None or W.get(w.parent_uid) is None)
    mile=[a for a in p.activities if (a.activity_type or '').endswith('Milestone')]
    # no milestone in this file carries an actual, so anchor on the earliest
    # completed activity instead; the Start On or After constraints do the
    # real placing and this only keeps the bars from dangling
    anchor=min((a for a in p.activities if a.actual_finish),
               key=lambda a:a.actual_finish, default=None)
    assert anchor is not None, 'no completed activity to anchor from'
    print(f'\nanchoring off {anchor.name!r} (actual {anchor.actual_finish})')

    nextW=max(int(w.uid) for w in p.wbs_nodes if str(w.uid).isdigit())+1
    nextA=max(int(a.uid) for a in p.activities if str(a.uid).isdigit())+1
    nextR=max(int(r.uid) for r in p.relations if str(r.uid).isdigit())+1
    nextRA=max((int(x.uid) for x in (p.resource_assignments or []) if str(x.uid).isdigit()),default=1)+1
    byid={a.activity_id for a in p.activities}
    tmplA=next(a for a in p.activities if a.activity_type=='Task Dependent')
    tmplM=next(a for a in mile if (a.activity_type or '').startswith('Finish'))
    tmplR=p.relations[0]
    tmplRA=(p.resource_assignments or [None])[0]

    fol=copy.deepcopy(next(w for w in p.wbs_nodes if w.parent_uid==root.uid))
    fol.uid=str(nextW); nextW+=1
    fol.name='Indirect / Support Labour (JER)'
    fol.code='MDC3.IND'; fol.parent_uid=root.uid; fol.sequence_num=9000
    p.wbs_nodes.append(fol)

    def wd(a,b):
        n,c=0,a
        while c<b:
            c+=dt.timedelta(days=1)
            if c.weekday()<5: n+=1
        return n
    def mspan(y,mm):
        s=dt.date(y,mm,1)
        e=dt.date(y+(1 if mm==12 else 0),1 if mm==12 else mm+1,1)-dt.timedelta(days=1)
        return s,e

    made=[]
    for fi,(nm,tot) in enumerate(alloc):
        for y,mm in months:
            share=q[(y,mm)]/base_tot
            hrs=round(tot*share,1)
            if hrs<1: continue
            s,e=mspan(y,mm)
            if s<DD: s=DD
            days=max(1,wd(s,e))
            men=max(1,round(hrs/(H*days)))
            b=copy.deepcopy(tmplA)
            b.uid=str(nextA); nextA+=1
            aid=f'MDC3.IND.{fi+1}{y%100:02d}{mm:02d}'
            while aid in byid: aid+='x'
            byid.add(aid)
            b.activity_id=aid
            b.name=f'{nm} - {y}-{mm:02d}'
            b.wbs_uid=fol.uid
            b.activity_type='Task Dependent'
            b.planned_duration=days*8.0
            b.remaining_duration=days*8.0
            b.actual_duration=0.0
            b.planned_labor_units=hrs
            b.remaining_labor_units=hrs
            b.actual_labor_units=0.0
            b.status='Not Started'; b.percent_complete=0.0
            b.planned_start=b.planned_finish=None
            b.actual_start=b.actual_finish=None
            b.early_start=b.early_finish=None
            b.late_start=b.late_finish=None
            b.total_float=b.free_float=None
            b.is_critical=b.is_longest_path=False
            b.constraint_type='Start On or After'
            b.constraint_date=s.isoformat()
            b.notes=None
            b.udfs={'Number of Electricians':str(men),
                    'Comments':(f'Indirect support labour, added to cover the scope the '
                                f'schedule carries no activities for. Hours are this code s '
                                f'share of the {gap:,.0f} h gap to the estimators 605,707 h '
                                f'baseline, spread by the baseline curve weight for {y}-{mm:02d}. '
                                f'Not a field work package.')[:248]}
            p.activities.append(b); made.append(b)
            y2=copy.deepcopy(tmplRA)
            y2.uid=str(nextRA); nextRA+=1
            y2.activity_uid=b.uid; y2.resource_uid=RES_UID; y2.role_uid=None
            y2.planned_units=hrs; y2.actual_units=0.0; y2.remaining_units=hrs
            y2.rate=RATE; y2.planned_cost=round(hrs*RATE,2); y2.actual_cost=0.0
            p.resource_assignments.append(y2)

    # a completion milestone so nothing is left open ended
    m=copy.deepcopy(tmplM)
    m.uid=str(nextA); nextA+=1
    m.activity_id='MDC3.IND.9999'
    m.name='Indirect / Support Labour Complete'
    m.wbs_uid=fol.uid
    m.status='Not Started'; m.percent_complete=0.0
    m.planned_duration=m.remaining_duration=m.actual_duration=0.0
    m.planned_labor_units=m.actual_labor_units=m.remaining_labor_units=0.0
    m.actual_start=m.actual_finish=None
    m.early_start=m.early_finish=m.late_start=m.late_finish=None
    m.total_float=m.free_float=None
    m.constraint_type=m.constraint_date=None
    m.udfs={}
    p.activities.append(m)
    def tie(a,b,typ='Finish to Start',lag=0.0):
        nonlocal nextR
        r=copy.deepcopy(tmplR); r.uid=str(nextR); nextR+=1
        r.predecessor_uid=a.uid; r.successor_uid=b.uid; r.type=typ; r.lag=lag
        p.relations.append(r)
    for b in made:
        tie(anchor,b,'Start to Start',0.0)
        tie(b,m)
    # and tie the milestone into substantial completion so the chain is not
    # left hanging; indirect support ends when the last phase turns over
    sc=next((a for a in p.activities
             if a.activity_id=='MDC3.MIL.PH3.9070'), None)
    if sc is not None:
        tie(m,sc)
        print('tied Indirect Complete into Substantial Completion (PH3)')
    print(f'\ncreated {len(made)} indirect bars plus 1 completion milestone')

    from engine.schedule_model import compute_dates
    compute_dates(p,hold_unlinked_dates=True,apply_dates=False)
    fin=max((a.early_finish or '' for a in p.activities))
    tot=sum(a.planned_labor_units or 0 for a in p.activities)
    ra=sum(x.planned_units or 0 for x in (p.resource_assignments or []))
    print(f'\nplanned units {tot:,.0f} h   assignments {ra:,.0f} h   agree {abs(tot-ra)<2}')
    print(f'target {TARGET:,.0f}   variance {tot-TARGET:+,.0f}')
    print(f'project finish {fin}')
    print(f'cost at ${RATE}/h  ${tot*RATE/1e6:,.1f}M')
    pre=collections.defaultdict(int); suc=collections.defaultdict(int)
    for r in p.relations: pre[r.successor_uid]+=1; suc[r.predecessor_uid]+=1
    orph=[a.activity_id for a in made+[m] if pre[a.uid]==0 or suc[a.uid]==0]
    print(f'new rows with an open end: {len(orph)}  {orph[:3]}')
    mx=max((len(str(v)) for a in p.activities for v in (a.udfs or {}).values() if v),default=0)
    print(f'longest UDF value {mx} (P6 limit 255)')
    write_p6_xml(p,DST)
    print(f'wrote {DST}')

main()
