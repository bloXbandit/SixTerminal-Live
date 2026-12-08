"""Catch-up and two-week lookahead, the MDC1 v29 sheet generalized to any job.

Same three sheets, same columns, same red entry block and Yes/No dropdown the
foremen already know:

  1 Catch-up        overdue AND ready: every predecessor is complete, so the
                    work was available and the date has passed
  2 Running now     in progress and due inside the window
  3 Next two weeks  starting between the data date and the horizon

Blocked rows are deliberately left out. An activity still waiting on an
incomplete predecessor cannot have happened, so its old date is arithmetic,
not a miss, and F9 moves it. Work by others and the labour record rows are
left out too, and so are the indirect bars, which are not field work.

Dates are the EARLY dates. P6 freezes planned dates and does not move them on
a schedule run, which once made this sheet 7 rows when the answer was 95.
"""
import collections, datetime as dt, itertools, re, sys
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
sys.path.insert(0, "/home/user/SixTerminal-Live")
from engine.xml_reader import load_xml
from engine.schedule_model import compute_dates

SRC, OUT, LABEL = sys.argv[1], sys.argv[2], sys.argv[3]
TODAY = dt.date.fromisoformat(sys.argv[4]) if len(sys.argv) > 4 else dt.date.today()

p = load_xml(SRC)
compute_dates(p, hold_unlinked_dates=True, apply_dates=False)
wbs = {w.uid: w for w in p.wbs_nodes}
byu = {a.uid: a for a in p.activities}
PRE = (str(p.activities[0].activity_id or "MDC").split(".")[0])
ROOTNAME = next((w.name for w in p.wbs_nodes
                 if w.parent_uid is None or w.parent_uid not in wbs), "")

def D(v):
    try: return dt.date.fromisoformat(str(v)[:10])
    except (TypeError, ValueError): return None

def path(u):
    o, g = [], 0
    while u in wbs and g < 40:
        o.append(wbs[u].name); u = wbs[u].parent_uid; g += 1
    s = " / ".join(reversed(o))
    return s[len(ROOTNAME) + 3:] if s.startswith(ROOTNAME + " / ") else s

DD = D(p.data_date)
HZ = TODAY + dt.timedelta(days=14)
WBO = re.compile(r"\*+\s*WBO|by others", re.I)
SKIP = re.compile(rf"^{PRE}\.(LAB|IND|UND)\.")
pred = collections.defaultdict(list); succ = collections.defaultdict(list)
for r in p.relations:
    pred[r.successor_uid].append(r.predecessor_uid)
    succ[r.predecessor_uid].append(r.successor_uid)

def ready(a):
    return not [1 for q in pred[a.uid] if q in byu and byu[q].status != "Completed"]

def where(a):
    s = f"{a.activity_id} {a.name} {path(a.wbs_uid)}"
    m = re.search(r"\b((?:ERR|HVR|ER|MV|HV|GEN|GL|GAL|DH|ELEC|POE)"
                  r"[\s\.\-_]*R?[\s\.\-_]*\d{3})\b", s, re.I)
    if m: return re.sub(r"[\s\.\-_]+", " ", m.group(1)).upper()
    return path(a.wbs_uid).split(" / ")[-1][:28]

def scope(a):
    pth = path(a.wbs_uid); aid = str(a.activity_id or "")
    if "Milestones" in pth or aid.startswith(f"{PRE}.MIL"): return "Milestones"
    for key, lab in (("Fire Alarm", "Fire alarm"), ("Generator", "Generator rooms"),
                     ("Galler", "Galleries"), ("GL 1", "Galleries"),
                     ("GL 2", "Galleries"), ("Electrical Room", "Electrical rooms"),
                     ("Data Hall", "Data halls"), ("CUP", "CUP"),
                     ("Admin", "Admin space"), ("Roof", "Roof"),
                     ("Chiller", "Chiller lineups"), ("Lineup", "Chiller lineups"),
                     ("Line-up", "Chiller lineups"), ("MV Room", "MV rooms"),
                     ("HV Room", "HV rooms"), ("Ductbank", "Site utilities"),
                     ("Procurement", "Procurement"), ("Underground", "Underground"),
                     ("Slabs", "Underground"), ("Site", "Site"),
                     ("Structure", "Structure"), ("LLE", "Procurement")):
        if key.lower() in pth.lower(): return lab
    parts = pth.split(" / ")
    return parts[1] if len(parts) > 1 else (pth or "Other")

def releases(a):
    return len([v for v in succ[a.uid] if v in byu and byu[v].status == "Not Started"])

catch, running, look = [], [], []
for a in p.activities:
    if WBO.search(str(a.name)) or a.status == "Completed": continue
    if SKIP.match(str(a.activity_id or "")): continue
    es, ef = D(a.early_start), D(a.early_finish)
    if a.status == "In Progress":
        if ef and ef <= HZ: running.append(a)
        continue
    if es and es < DD and ready(a): catch.append(a)
    elif es and DD <= es <= HZ: look.append(a)

print(f"{LABEL}   data date {DD:%m/%d/%Y}   sheet run {TODAY:%m/%d/%Y}   "
      f"lookahead to {HZ:%m/%d/%Y}")
print(f"  catch-up (overdue AND ready)   {len(catch):>5}")
print(f"  running now, due in the window {len(running):>5}")
print(f"  starting in the next two weeks {len(look):>5}")
blocked = sum(1 for a in p.activities
              if a.status == "Not Started" and not WBO.search(str(a.name))
              and not SKIP.match(str(a.activity_id or ""))
              and D(a.early_start) and D(a.early_start) < DD and not ready(a))
print(f"  left out: {blocked} overdue still waiting on something upstream")
for lst, t in ((catch, "CATCH-UP"), (running, "RUNNING NOW"), (look, "NEXT TWO WEEKS")):
    if not lst: continue
    print(f"  {t} ({len(lst)})")
    for sc, rows in itertools.groupby(sorted(lst, key=scope), key=scope):
        print(f"      {sc:<22}{len(list(rows))}")

COLS = ("Scope", "Activity ID", "Activity", "Where", "Should start",
        "Should finish", "Days", "Days late", "Frees up",
        "Started / Done?", "Actual start", "Actual finish", "Notes")
WID = (20, 24, 48, 11, 13, 13, 6, 9, 9, 17, 14, 14, 34)
ENTRY = ("Started / Done?", "Actual start", "Actual finish", "Notes")
HEAD = Font(bold=True, color="FFFFFF", size=11)
FILL = PatternFill("solid", fgColor="1F3864")
REDH = PatternFill("solid", fgColor="C00000")
REDC = PatternFill("solid", fgColor="FFC7CE")
SUB = Font(bold=True, size=11); SUBF = PatternFill("solid", fgColor="DDEBF7")
thin = Side(style="thin", color="BFBFBF")
BD = Border(left=thin, right=thin, top=thin, bottom=thin)
assert get_column_letter(COLS.index("Started / Done?") + 1) == "J"

catch.sort(key=lambda a: (scope(a), D(a.early_start) or DD, str(a.activity_id)))
running.sort(key=lambda a: (scope(a), D(a.early_finish) or DD))
look.sort(key=lambda a: (D(a.early_start) or DD, scope(a)))

def row(a, late):
    es, ef = D(a.early_start), D(a.early_finish)
    return (scope(a), str(a.activity_id), str(a.name), where(a), es, ef,
            round((a.planned_duration or 0) / 8),
            max(0, (DD - es).days) if (late and es) else None, releases(a))

wb = Workbook()
for lst, title, late in ((catch, "1 Catch-up", True),
                         (running, "2 Running now", False),
                         (look, "3 Next two weeks", False)):
    ws = wb.create_sheet(title)
    ws.append(COLS)
    for i, c in enumerate(ws[1], 1):
        c.font = HEAD
        c.fill = REDH if COLS[i - 1] in ENTRY else FILL
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        c.border = BD
    ws.row_dimensions[1].height = 34
    ecols = [COLS.index(k) + 1 for k in ENTRY]
    last = None
    for a in lst:
        sc = scope(a)
        if sc != last:
            ws.append((f"{sc}",))
            for c in ws[ws.max_row]: c.font, c.fill = SUB, SUBF
            last = sc
        ws.append(row(a, late) + ("", "", "", ""))
        for c in ws[ws.max_row]: c.border = BD
        for j in ecols: ws.cell(row=ws.max_row, column=j).fill = REDC
    for i, w in enumerate(WID, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for j in (5, 6, COLS.index("Actual start") + 1, COLS.index("Actual finish") + 1):
        for rr in ws.iter_rows(min_row=2, min_col=j, max_col=j):
            for c in rr: c.number_format = "mm/dd/yyyy"
    end = max(ws.max_row, 3)
    dv = DataValidation(type="list", formula1='"Yes,No"', allow_blank=True,
                        showDropDown=False, showErrorMessage=True,
                        errorTitle="Pick Yes or No",
                        error="Choose Yes or No from the list.",
                        promptTitle="Started or done?",
                        prompt="Yes if this activity has started or finished, "
                               "No if it has not.")
    ws.add_data_validation(dv); dv.add(f"J3:J{end}")
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLS))}{ws.max_row}"
del wb["Sheet"]
wb.save(OUT)
print(f"  wrote {OUT}  ({len(catch)+len(running)+len(look)} rows)\n")
