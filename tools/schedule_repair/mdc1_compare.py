"""MDC1: the estimators' original baseline against the schedule, side by side."""
import sys, collections, datetime as dt
sys.path.insert(0,'/home/user/SixTerminal-Live')
from engine.xml_reader import load_xml
from engine.schedule_model import compute_dates
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.chart import LineChart, BarChart, Reference
from openpyxl.chart.marker import Marker
from openpyxl.drawing.line import LineProperties
from openpyxl.chart.shapes import GraphicalProperties

XML, CURVE, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
MON = {m: i+1 for i, m in enumerate(
    ['January','February','March','April','May','June','July','August',
     'September','October','November','December'])}
# dataviz reference palette, categorical slots 1-4, validated for light surface
C = ['257DE0', 'F47230', '00B894', 'F2A600']
SER = ['Original baseline', 'P6 budgeted units', 'Payroll actual', 'Our schedule']

def main():
    ws = load_workbook(CURVE, data_only=True)['Sheet1']
    base = {}; bud = {}; act = {}
    for r in list(ws.values)[3:]:
        if not r or not r[0]: continue
        try: d = dt.date(int(r[0]), MON[str(r[2])], int(r[3]))
        except Exception: continue
        for col, t in ((4, base), (6, bud), (5, act)):
            if isinstance(r[col], (int, float)) and r[col]: t[d] = float(r[col])

    p = load_xml(XML)
    compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
    DD = dt.date.fromisoformat(str(p.data_date)[:10])
    WD = next(iter(base)).weekday()
    def wk(d): return d + dt.timedelta(days=(WD - d.weekday()) % 7)
    def D(x):
        try: return dt.date.fromisoformat(str(x)[:10])
        except Exception: return None
    ours = collections.Counter()
    for a in p.activities:
        h = a.planned_labor_units or 0
        if h <= 0: continue
        if a.actual_finish or a.actual_start:
            s = D(a.actual_start) or D(a.early_start); e = D(a.actual_finish) or DD
        else:
            s = D(a.early_start); e = D(a.early_finish) or s
        if not s: continue
        if not e or e < s: e = s
        days = [d for d in (s + dt.timedelta(n) for n in range((e - s).days + 1))
                if d.weekday() < 6] or [s]
        per = h / len(days)
        for d in days: ours[wk(d)] += per

    def bymonth(c):
        m = collections.Counter()
        for d, v in c.items(): m[(d.year, d.month)] += v
        return m
    mb, mu, ma, mo = bymonth(base), bymonth(bud), bymonth(act), bymonth(ours)
    months = sorted(set(mb) | set(mu) | set(ma) | set(mo))
    weeks = sorted(set(base) | set(bud) | set(act) | set(ours))

    wb = Workbook()
    HEAD = Font(bold=True, color='FFFFFF', size=11)
    FILL = PatternFill('solid', fgColor='1F3864')
    thin = Side(style='thin', color='D9D9D9')
    BD = Border(left=thin, right=thin, top=thin, bottom=thin)

    def sheet(title, rows, keylab, keyfmt):
        s = wb.create_sheet(title)
        cols = ([keylab] + [f'{x} - period' for x in SER]
                + [f'{x} - cumulative' for x in SER])
        s.append(cols)
        for c in s[1]:
            c.font = HEAD; c.fill = FILL; c.border = BD
            c.alignment = Alignment(wrap_text=True, horizontal='center', vertical='center')
        s.row_dimensions[1].height = 40
        src = ((mb, mu, ma, mo) if title.startswith('Monthly')
               else (base, bud, act, ours))
        # the last period each series has anything in. Past it the cumulative
        # cell is left empty so the line ends instead of running flat, which
        # would read as a series that has stopped spending rather than one
        # whose data stops here.
        last = [max((k for k in rows if c.get(k, 0)), default=None) for c in src]
        run = [0.0] * 4
        for k in rows:
            vals = [c.get(k, 0) for c in src]
            for i, v in enumerate(vals): run[i] += v
            cums = [round(run[i]) if (last[i] is not None and k <= last[i]) else None
                    for i in range(4)]
            s.append([keyfmt(k)] + [round(v) for v in vals] + cums)
            for c in s[s.max_row]: c.border = BD
        s.append(['TOTAL'] + [round(sum(src[i].get(k, 0) for k in rows))
                              for i in range(4)] + [''] * 4)
        for c in s[s.max_row]: c.font = Font(bold=True)
        s.column_dimensions['A'].width = 14
        for i in range(2, 10):
            s.column_dimensions[get_column_letter(i)].width = 15
            for rr in s.iter_rows(min_row=2, min_col=i, max_col=i):
                for c in rr: c.number_format = '#,##0'
        s.freeze_panes = 'B2'
        return s

    sm = sheet('Monthly', months, 'Month', lambda k: f'{k[0]}-{k[1]:02d}')
    sw = sheet('Weekly', weeks, 'Week ending', lambda k: k)
    for rr in sw.iter_rows(min_row=2, min_col=1, max_col=1):
        for c in rr: c.number_format = 'mm/dd/yyyy'

    def style(ch, title, ylab):
        ch.title = title
        ch.y_axis.title = ylab
        ch.x_axis.title = None
        ch.height = 10; ch.width = 30
        ch.y_axis.majorGridlines.spPr = GraphicalProperties(
            ln=LineProperties(solidFill='E6E6E6', w=9525))
        ch.x_axis.majorGridlines = None
        ch.legend.position = 'b'
        return ch

    n = len(months)
    cum = LineChart()
    for i in range(4):
        ref = Reference(sm, min_col=6 + i, min_row=1, max_row=1 + n)
        cum.add_data(ref, titles_from_data=True)
    cum.set_categories(Reference(sm, min_col=1, min_row=2, max_row=1 + n))
    for i, s in enumerate(cum.series):
        s.graphicalProperties = GraphicalProperties(
            ln=LineProperties(solidFill=C[i], w=22225))
        s.marker = Marker(symbol='none')
        s.smooth = False
    style(cum, 'MDC-1 cumulative labour hours: estimate, budget, payroll and schedule',
          'Cumulative hours')
    sm.add_chart(cum, 'A28')

    per = BarChart(); per.type = 'col'; per.grouping = 'clustered'; per.gapWidth = 40
    for i in range(4):
        ref = Reference(sm, min_col=2 + i, min_row=1, max_row=1 + n)
        per.add_data(ref, titles_from_data=True)
    per.set_categories(Reference(sm, min_col=1, min_row=2, max_row=1 + n))
    for i, s in enumerate(per.series):
        s.graphicalProperties = GraphicalProperties(solidFill=C[i])
        s.graphicalProperties.line = LineProperties(solidFill='FFFFFF', w=25400)
    style(per, 'MDC-1 labour hours by month: estimate, budget, payroll and schedule',
          'Hours in the month')
    sm.add_chart(per, 'A50')

    s0 = wb['Sheet']; s0.title = 'Read me'
    notes = [
        ('MDC-1 labour hours, four series compared', ''),
        ('', ''),
        ('Original baseline', f'{sum(base.values()):,.0f} h   what the estimators '
         f'first said the job would take. Ends {max(base):%m/%d/%Y}.'),
        ('P6 budgeted units', f'{sum(bud.values()):,.0f} h   what P6 was budgeting when '
         f'you pulled the report. Ends {max(bud):%m/%d/%Y}.'),
        ('Payroll actual', f'{sum(act.values()):,.0f} h   hours actually paid, through '
         f'{max(act):%m/%d/%Y}. Nothing after that date.'),
        ('Our schedule', f'{sum(ours.values()):,.0f} h   the repaired schedule at '
         f'completion, data date {DD:%m/%d/%Y}.'),
        ('', ''),
        ('Where the series come from',
         'The first three are columns in P6_Projected_Hours_and_Pay_Roll_Actual_Hours_2-mdc1.xlsx. '
         'The fourth is read out of the schedule XML and spread across each activity\'s own dates.'),
        ('A caveat on the fourth', 'Hours up to the data date sit on actual dates; after it '
         'they sit on early dates, so the forward shape moves when the schedule is rerun.'),
        ('Why a line stops', 'Each cumulative line ends at the last period that series has '
         'data for, rather than running flat to the right edge. A flat payroll line would '
         'read as a job that stopped spending instead of a report that stops here.'),
        ('Why the baseline stops early', f'The estimate assumed the job finished '
         f'{max(base):%m/%d/%Y}. The schedule runs to '
         f'{max((a.early_finish or "") for a in p.activities)[:10]}, about six months later, '
         f'so the last stretch has a schedule line and no baseline to compare against.'),
    ]
    for a, b in notes:
        s0.append([a, b])
    s0.column_dimensions['A'].width = 26
    s0.column_dimensions['B'].width = 110
    s0['A1'].font = Font(bold=True, size=14)
    for r in range(3, 7): s0.cell(row=r, column=1).font = Font(bold=True)
    for r in range(8, 12): s0.cell(row=r, column=1).font = Font(bold=True)
    for rr in s0.iter_rows(min_col=2, max_col=2):
        for c in rr: c.alignment = Alignment(wrap_text=True, vertical='top')
    wb.move_sheet('Read me', -2)
    wb.save(OUT)
    print(f'{"series":22}{"total":>12}  through')
    for lab, c in zip(SER, (base, bud, act, ours)):
        print(f'{lab:22}{sum(c.values()):>12,.0f}  {max(c)}')
    print(f'\n{len(months)} months, {len(weeks)} weeks, 2 charts')
    print(f'wrote {OUT}')

main()
