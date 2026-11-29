"""One-screen status of the BD law harvest. Reads status files, csv line counts and the dppold db; no network, no heavy work.

usage: harvest-status.py [HARVEST_ROOT]   (default /mnt/wd-blue/BDLAW-harvest)
Rates come from a snapshot kept in _text/.status-snap, refreshed when it is over 2 minutes old.
"""
import csv, json, sqlite3, subprocess, sys, time
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else "/mnt/wd-blue/BDLAW-harvest")
T = root / "_text"
now = time.time()


def js(p):
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return {}


def lines(p):
    try:
        with open(p, "rb") as f:
            return sum(1 for _ in f)
    except OSError:
        return 0


def active(unit):
    return subprocess.run(["systemctl", "--user", "is-active", unit], capture_output=True, text=True).stdout.strip()


def eta(left, rate):
    if rate <= 0:
        return "?"
    h = left / rate / 60
    return f"{h:.1f} h" if h < 48 else f"{h / 24:.1f} d"


def ocr_pages():
    tot = sum(int(r[2]) for r in csv.reader(open(T / "triage.csv")) if r and r[4] in ("scan", "garbled"))
    done = 0
    if (T / "ocr.csv").exists():
        done = sum(int(r[3]) for r in csv.reader(open(T / "ocr.csv")) if len(r) > 3 and r[2] == "ok")
    return done, tot


snap_p = T / ".status-snap"
snap = js(snap_p)
leg, ocr = lines(T / "legacy.csv"), lines(T / "ocr.csv")
lst, ost = js(T / "legacy-status.json"), js(T / "ocr-status.json")
if not snap or now - snap.get("t", 0) > 120:
    prev = snap
    op = ocr_pages()[0]
    snap = {"t": now, "leg": leg, "ocr": op, "prev": {k: prev.get(k) for k in ("t", "leg", "ocr")} if prev else None}
    try:
        snap_p.write_text(json.dumps(snap))
    except OSError:
        pass
base = snap.get("prev") if now - snap["t"] < 5 and snap.get("prev") else snap
dt = max(now - base["t"], 1) / 60
leg_rate = (leg - base["leg"]) / dt if now - base["t"] > 5 else 0
opg, otp = ocr_pages()
ocr_rate = (opg - base["ocr"]) / dt if now - base["t"] > 5 else 0

out = []
try:
    con = sqlite3.connect(f"file:{root / 'dppold' / 'dppold.db'}?mode=ro", uri=True)
    c = dict(con.execute("select state,count(*) from files group by state").fetchall())
    out.append(f"downloads  ok {c.get('ok', 0):,}  todo {c.get('todo', 0):,}  bad {c.get('bad', 0):,}  [{js(root / 'dppold' / 'status-pdfs.json').get('state', '?')}]")
except Exception as e:
    out.append(f"downloads  db unreadable: {e}")
tri = lines(T / "triage.csv")
out.append(f"triage     {tri:,} PDFs sorted  [{js(T / 'status.json').get('state', 'done')}]")
lt = lst.get("todo") or lst.get("done", 0)
out.append(f"legacy     {leg:,}/{lt:,} ({100 * leg / lt:.1f}%)  {leg_rate:.0f}/min  eta {eta(lt - leg, leg_rate)}  [{('active' if any(active(u) == 'active' for u in ('bdlaw-harvest-legacy3', 'bdlaw-harvest-legacy2')) else 'inactive')}]" if lt else "legacy     not started")
o2 = js(root / "_ocr" / "status.json")
if o2:
    cd, ct = o2.get("done", 0), o2.get("chunks", 0)
    try:
        ts = subprocess.run(["systemctl", "--user", "show", "bdlaw-harvest-ocr3", "-p", "ActiveEnterTimestamp", "--value"], capture_output=True, text=True).stdout.split()
        el = max(now - time.mktime(time.strptime(" ".join(ts[1:3]), "%Y-%m-%d %H:%M:%S")), 1) / 60
    except Exception:
        el = 1
    r2 = cd / el
    out.append(f"ocr        {cd:,}/{ct:,} chunks ({100 * cd / max(ct, 1):.1f}%)  {r2 * 10:.0f} pages/min  eta {eta(ct - cd, r2)}  flagged {o2.get('flagged', 0):,}  [{o2.get('state')}; {o2.get('version')}]")
else:
    out.append("ocr        not started")
rf, pl = js(root / "_polish" / "refix-status.json"), js(root / "_polish" / "polish-status.json")
if rf:
    out.append(f"refix      {rf.get('done', 0):,}/{(rf.get('A', 0) + rf.get('B', 0)):,} Bijoy files redone  [{rf.get('state')}]")
if pl:
    out.append(f"polish     {pl.get('done', 0):,}/{pl.get('total', 0):,} cleaned and linked, {pl.get('links', 0):,} links  [{pl.get('state')}]")
errs = sum(1 for l in open(T / "legacy.csv") if ",error," in l) if (T / "legacy.csv").exists() else 0
out.append(f"errors     {errs} (legacy)")
md = sum(1 for _ in (root / "_md").rglob("*.md")) if (root / "_md").exists() else 0
txt = sum(1 for _ in T.rglob("*.txt"))
out.append(f"text/md    {txt:,} txt, {md:,} md")
out.append(f"disk       {subprocess.run(['df', '-h', '--output=avail', str(root)], capture_output=True, text=True).stdout.split()[-1]} free")
print("\n".join(out))
