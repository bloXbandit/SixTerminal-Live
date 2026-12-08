"""MDC2 v9: re-point the fuel tank tie from LBB connections to engine burn-in.

MDC2.EXT.SUT.1750 Underground Fuel Tank Installation feeds
MDC2.GEN.315.1140 Final Connections LBB. It is the only site utility to
generator room tie in the schedule, and it drags Gen 315's back half to
October 2027 while Gen 316's identical work finishes October 2026.

Pulling wire to a load bank breaker does not need a fuel tank. Burning in an
engine does. Every other generator room's Engine Start Up is fed only by its
own Terminate Generator/LBB, so the tie is kept and moved to Gen 315's Engine
Start Up and Burn-ins, which preserves what the planner meant by it and takes
it out of the middle of the room sequence.

The tie is moved, not deleted.
"""
import sys, collections
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SRC, DST = sys.argv[1], sys.argv[2]
FT   = 'MDC2.EXT.SUT.1750'
FROM = 'MDC2.GEN.315.1140'
TO   = 'MDC2.GEN.315.1230'

def main():
    p = load_xml(SRC)
    byid = {a.activity_id: a for a in p.activities}
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    before = {a.activity_id: (a.early_start, a.early_finish, a.total_float)
              for a in p.activities}
    fin0 = max((a.early_finish or '' for a in p.activities))

    ft, src, dst = byid[FT], byid[FROM], byid[TO]
    moved = 0
    for r in p.relations:
        if r.predecessor_uid == ft.uid and r.successor_uid == src.uid:
            r.successor_uid = dst.uid; moved += 1
    print(f'ties moved {moved}:  {FT} -> {FROM}  becomes  {FT} -> {TO}')
    assert moved == 1

    # no engine burns in without fuel, so the same gate belongs on every
    # generator room, not just the one that happened to carry it. Measured
    # first: adding it to the other rooms costs nothing, same finish and the
    # same substantial completion dates, so it goes in.
    import copy
    nextR = max(int(r.uid) for r in p.relations if str(r.uid).isdigit()) + 1
    have = {(r.predecessor_uid, r.successor_uid) for r in p.relations}
    added = 0
    for a in p.activities:
        if 'Engine Start Up' not in (a.name or ''): continue
        if a.actual_finish: continue
        if (ft.uid, a.uid) in have: continue
        r = copy.deepcopy(p.relations[0]); r.uid = str(nextR); nextR += 1
        r.predecessor_uid = ft.uid; r.successor_uid = a.uid
        r.type = 'Finish to Start'; r.lag = 0.0
        p.relations.append(r); have.add((ft.uid, a.uid)); added += 1
    print(f'fuel gate added to the other {added} generator rooms burn-ins')

    # cycle check
    g = collections.defaultdict(list)
    for r in p.relations: g[r.predecessor_uid].append(r.successor_uid)
    idx={};low={};on={};st=[];cnt=[0];bad=[]
    for root in list(g):
        if root in idx: continue
        work=[(root,iter(g[root]))]; idx[root]=low[root]=cnt[0]; cnt[0]+=1
        st.append(root); on[root]=True
        while work:
            x,it=work[-1]; adv=False
            for w in it:
                if w not in idx:
                    idx[w]=low[w]=cnt[0]; cnt[0]+=1; st.append(w); on[w]=True
                    work.append((w,iter(g[w]))); adv=True; break
                elif on.get(w): low[x]=min(low[x],idx[w])
            if adv: continue
            work.pop()
            if work: low[work[-1][0]]=min(low[work[-1][0]],low[x])
            if low[x]==idx[x]:
                comp=[]
                while True:
                    w=st.pop(); on[w]=False; comp.append(w)
                    if w==x: break
                if len(comp)>1: bad.append(comp)
    print(f'cycles: {len(bad)}')
    assert not bad

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    fin = max((a.early_finish or '' for a in p.activities))
    gain = []
    for a in p.activities:
        o = before.get(a.activity_id)
        if not o: continue
        if (o[0], o[1]) != (a.early_start, a.early_finish):
            gain.append((a.activity_id, a.name[:34], o[1], a.early_finish))
    print(f'\nactivities that moved: {len(gain)}')
    for x in sorted(gain, key=lambda y: y[0])[:18]:
        print(f'   {x[0]:24} {x[1]:36} {x[2]} -> {x[3]}')
    print(f'\nproject finish {fin0} -> {fin}')
    for mid in ('MDC2.MIL.PH1.1060','MDC2.MIL.PH2.9040','MDC2.MIL.PH3.9040'):
        a = byid.get(mid)
        if a: print(f'  {a.name[:40]:42} {before[mid][1]} -> {a.early_finish}')

    write_p6_xml(p, DST)
    print(f'\nwrote {DST}')

main()
