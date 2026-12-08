"""MDC2 v1: break the serial procurement chains and wire deliveries properly.

The long lead delivery bars (PHx.LLE.* and PHx.XFMR.*) are daisy chained end
to end, so nineteen transformers at 179 days each run one after another and
the project calculates out to 2039. Lead times run at the same time, not in a
queue. This removes only the ties whose BOTH ends are delivery bars, which is
the chain itself, and leaves every submittal to delivery and delivery to
install tie alone. Each bar then gets the submittal that releases it as a
predecessor and, where it has no install successor, the phase Level 3
Commissioning Start milestone, which is the real gate: the equipment has to be
on site before that phase starts commissioning. That is how MDC3 is wired.
"""
import sys, re, collections, copy
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SRC, DST = sys.argv[1], sys.argv[2]

# equipment keyword -> the submittal row that releases it. Taken from the
# file's own LLE.SUB names, not invented.
RELEASE = [
    (r'transformer',                 'MDC2.LLE.SUB.3320'),
    (r'\bgis\b|switchgear|\bmvs\b|\bmsg\b|\brmu\b', 'MDC2.LLE.SUB.3360'),
    (r'generator',                   'MDC2.LLE.SUB.3450'),
    (r'\bups\b',                     'MDC2.LLE.SUB.3410'),
    (r'crah',                        'MDC2.LLE.SUB.3440'),
    (r'\bcdu',                       'MDC2.LLE.SUB.3470'),
    (r'chiller',                     'MDC2.LLE.SUB.3280'),
    (r'cooling tower',               'MDC2.LLE.SUB.3480'),
    (r'dry cooler|adiabatic',        'MDC2.LLE.SUB.3490'),
    (r'fan wall',                    'MDC2.LLE.SUB.3390'),
    (r'elevator',                    'MDC2.LLE.SUB.3330'),
    (r'msb|\bedp\b|\bcsb\b|\bccs\b|\besb\b|lv switch', 'MDC2.LLE.SUB.3360'),
    (r'\bfcw\b',                     'MDC2.LLE.SUB.3490'),
]
CX_START = {'PH1':'MDC2.MIL.PH1.1000','PH2':'MDC2.MIL.PH2.9000','PH3':'MDC2.MIL.PH3.9000'}

def main():
    p = load_xml(SRC)
    byid = {a.activity_id: a for a in p.activities}
    byuid = {a.uid: a for a in p.activities}

    def is_delivery(a):
        i = a.activity_id or ''
        return bool(re.match(r'MDC2\.PH[123]\.(LLE|XFMR)\.', i))
    deliv = [a for a in p.activities if is_delivery(a)]
    duid = {a.uid for a in deliv}
    print(f'delivery bars {len(deliv)}  '
          f'(LLE {sum(1 for a in deliv if ".LLE." in a.activity_id)}, '
          f'XFMR {sum(1 for a in deliv if ".XFMR." in a.activity_id)})')

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    before_fin = max((a.early_finish or '' for a in p.activities))
    print(f'finish before {before_fin}')

    # 1. drop the chain, which is every tie with a delivery bar on both ends
    chain = [r for r in p.relations
             if r.predecessor_uid in duid and r.successor_uid in duid]
    keep = [r for r in p.relations if r not in chain]
    print(f'\nties removed, both ends a delivery bar: {len(chain)}')
    sample = [(byuid[r.predecessor_uid].activity_id, byuid[r.successor_uid].activity_id)
              for r in chain[:4]]
    for s in sample: print(f'   {s[0]:24} -> {s[1]}')
    print(f'ties kept: {len(keep)} of {len(p.relations)}')
    p.relations = keep

    pre = collections.defaultdict(list); suc = collections.defaultdict(list)
    for r in p.relations:
        pre[r.successor_uid].append(r); suc[r.predecessor_uid].append(r)

    nextR = max(int(r.uid) for r in p.relations if str(r.uid).isdigit()) + 1
    added = []
    def tie(a, b, typ='Finish to Start', lag=0.0):
        nonlocal nextR
        r = copy.deepcopy(p.relations[0]); r.uid = str(nextR); nextR += 1
        r.predecessor_uid = a.uid; r.successor_uid = b.uid; r.type = typ; r.lag = lag
        p.relations.append(r); added.append((a.activity_id, b.activity_id, typ))

    # 2. give every delivery bar the submittal that releases it
    nohit = []
    for a in deliv:
        if pre[a.uid]:            # it already has a real predecessor, leave it
            continue
        nm = (a.name or '').lower()
        rid = next((v for k, v in RELEASE if re.search(k, nm)), None)
        tgt = byid.get(rid) if rid else None
        if tgt is None:
            nohit.append(a); continue
        tie(tgt, a)
    print(f'\nrelease predecessors added: '
          f'{sum(1 for x in added)}   no keyword match: {len(nohit)}')
    for a in nohit[:8]: print(f'   unmatched: {a.activity_id:24} {a.name[:50]}')

    # 3. anything with no install successor feeds its phase Level 3 Cx start
    n_cx = 0
    for a in deliv:
        if suc[a.uid]:
            continue
        ph = (a.activity_id or '').split('.')[1]
        m = byid.get(CX_START.get(ph, ''))
        if m is None: continue
        tie(a, m); n_cx += 1
    print(f'deliveries tied into Level 3 Cx start: {n_cx}')

    # 4. no cycles, by Tarjan
    g = collections.defaultdict(list)
        # successors
    for r in p.relations: g[r.predecessor_uid].append(r.successor_uid)
    idx = {}; low = {}; on = {}; st = []; cnt = [0]; bad = []
    def scc(v):
        work = [(v, iter(g[v]))]
        idx[v] = low[v] = cnt[0]; cnt[0] += 1; st.append(v); on[v] = True
        while work:
            x, it = work[-1]
            adv = False
            for w in it:
                if w not in idx:
                    idx[w] = low[w] = cnt[0]; cnt[0] += 1
                    st.append(w); on[w] = True
                    work.append((w, iter(g[w]))); adv = True; break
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
    for v in list(g):
        if v not in idx: scc(v)
    print(f'cycles: {len(bad)}')
    assert not bad, [[byuid[u].activity_id for u in c[:6]] for c in bad[:2]]

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    fin = max((a.early_finish or '' for a in p.activities))
    print(f'\nfinish after  {fin}   (was {before_fin})')
    pre2 = collections.defaultdict(int); suc2 = collections.defaultdict(int)
    for r in p.relations: pre2[r.successor_uid] += 1; suc2[r.predecessor_uid] += 1
    on_e = sum(1 for a in p.activities if not suc2[a.uid] and not a.actual_finish)
    op_s = sum(1 for a in p.activities if not pre2[a.uid] and not a.actual_start)
    print(f'open ends now: {on_e} with no successor, {op_s} with no predecessor')
    print(f'relations {len(p.relations)}  (added {len(added)})')
    sub = [a for a in deliv if a.early_finish]
    if sub:
        print(f'delivery bars now finish between {min(a.early_finish for a in sub)} '
              f'and {max(a.early_finish for a in sub)}')
    write_p6_xml(p, DST)
    print(f'wrote {DST}')

main()
