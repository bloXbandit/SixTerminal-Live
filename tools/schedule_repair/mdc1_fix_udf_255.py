#!/usr/bin/env python3
"""
Trim the COMMENTS user field to P6's 255 character limit.

P6 refuses the import outright:
    Field "Text" in UDFValue may not contain more than 255 characters.

Only COMMENTS is affected: 98 values in v56 and 11 in v50_final_10hr, the
longest 585 characters. Every other field was checked against its P6 limit and
is well inside: activity ID 24 against 40, activity name 76 against 120, WBS
name 33 against 100, WBS code 18 against 40, and no activity carries notes.

Trimming to 250 leaves a small margin and cuts on a word boundary with a
trailing ellipsis rather than mid-word. The comments were written newest first,
each pass prepending its own note, so the part that survives is the most recent
reasoning, which is the part worth keeping in the field.

Nothing is lost outright. The full text of every trimmed comment is written to
a workbook keyed on activity ID, so the audit trail stays readable next to the
file even though P6 cannot hold it.

Durations, logic, dates, counts and hours are untouched, and each file asserts
its finish date did not move.
"""
import sys, collections
sys.path.insert(0, '/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.xml_writer import write_p6_xml
from engine.schedule_model import compute_dates

SCR = '/tmp/claude-0/-home-user-SixTerminal-Live/bd14e389-f5e4-5638-b9b0-8ffe79025c5f/scratchpad'
JOBS = [('v50_final_10hr', 'v50_final_10hr_p6'), ('v56', 'v56_p6')]
LIMIT = 250          # P6 allows 255; leave a margin
FIELDS = ('COMMENTS',)
full = []


def trim(s, limit=LIMIT):
    s = ' '.join(str(s).split())        # collapse newlines, P6 dislikes them
    if len(s) <= limit:
        return s
    cut = s[:limit - 3]
    sp = cut.rfind(' ')
    if sp > limit * 0.6:                # only honour a word break if it is near
        cut = cut[:sp]
    return cut.rstrip(' ,;.') + '...'


def run(src, dst):
    p = load_xml(f'{SCR}/MDC1_logic_repaired_{src}.xml')
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    before = max((a.early_finish or '' for a in p.activities))

    n = nl = 0
    worst = 0
    for a in p.activities:
        if not a.udfs:
            continue
        for k in FIELDS:
            if k not in a.udfs or a.udfs[k] is None:
                continue
            old = str(a.udfs[k])
            new = trim(old)
            if new == old:
                continue
            worst = max(worst, len(old))
            if len(old) > 255:
                nl += 1
            a.udfs = dict(a.udfs)
            a.udfs[k] = new
            full.append((dst, a.activity_id, (a.name or '')[:60], k,
                         len(old), len(new), old))
            n += 1

    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    after = max((a.early_finish or '' for a in p.activities))
    assert after == before, f'dates moved {before} -> {after}'

    # nothing may exceed the limit now
    bad = [(a.activity_id, k, len(str(v)))
           for a in p.activities for k, v in (a.udfs or {}).items()
           if v is not None and len(str(v)) > 255]
    assert not bad, bad[:4]
    mx = max((len(str(v)) for a in p.activities
              for v in (a.udfs or {}).values() if v is not None), default=0)

    print(f'\n{src} -> {dst}   data date {p.data_date}, finish {after} (unchanged)')
    print(f'   values rewritten          {n:>5}  ({nl} of them were over 255)')
    print(f'   longest before            {worst:>5} chars')
    print(f'   longest UDF value now     {mx:>5} chars')
    write_p6_xml(p, f'{SCR}/MDC1_logic_repaired_{dst}.xml')
    print(f'   wrote {SCR}/MDC1_logic_repaired_{dst}.xml')


def main():
    for src, dst in JOBS:
        run(src, dst)
    from openpyxl import Workbook
    wb = Workbook(); ws = wb.active; ws.title = 'Full comments'
    ws.append(['File', 'Activity ID', 'Activity Name', 'Field',
               'Length before', 'Length after', 'Full original text'])
    for r in full:
        ws.append(list(r))
    ws.freeze_panes = 'A2'
    for c, w in zip('ABCDEFG', (18, 24, 56, 13, 14, 13, 160)):
        ws.column_dimensions[c].width = w
    out = f'{SCR}/MDC1_full_comments.xlsx'
    wb.save(out)
    print(f'\nwrote {out}  ({len(full)} full comment texts preserved)')
    print('\nNote: the earlier files in this series share the same problem if')
    print('you upload any of them. v53, v54, v55, v50_counts and v50_final all')
    print('carry the same long COMMENTS. Say the word and I will trim those too.')


if __name__ == '__main__':
    main()
