"""TSA checkpoint travel numbers: travelers screened at U.S. airport checkpoints each day.

TSA posts the current year at tsa.gov/travel/passenger-volumes and earlier years at
tsa.gov/travel/passenger-volumes/<year>, as plain HTML tables of date and count.

Writes data/tsa.json: {"rows": [["YYYY-MM-DD", travelers], ...], "generated": ...}, oldest first.
History is kept between runs, so a prior year only has to be read once.
"""
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.request

BASE = "https://www.tsa.gov/travel/passenger-volumes"
# TSA's site turns away requests that don't look like a browser
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def fetch(url, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA, "Accept": "text/html,application/xhtml+xml",
                                                       "Accept-Language": "en-US,en;q=0.9", "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(3 * (i + 1))
    raise last


def parse(page):
    """Every table row holding a date and a count -> {date: travelers}. Tolerant of column order and markup."""
    out = {}
    for row in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", page):
        cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
                 for c in re.findall(r"(?is)<t[hd][^>]*>(.*?)</t[hd]>", row)]
        date, count = None, None
        for c in cells:
            m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", c)
            if m and not date:
                try:
                    date = dt.date(int(m[3]), int(m[1]), int(m[2])).isoformat()
                except ValueError:
                    pass
                continue
            if count is None and re.fullmatch(r"\d{1,3}(,\d{3})+|\d{4,}", c):
                count = int(c.replace(",", ""))
        if date and count and 100_000 <= count <= 5_000_000:  # a plausible day at U.S. checkpoints
            out[date] = count
    return out


def update_tsa(root, meta, today=None):
    today = today or dt.date.today()
    path = os.path.join(root, "data", "tsa.json")
    try:
        with open(path, encoding="utf-8") as f:
            old = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        old = {}
    have = {d: n for d, n in old.get("rows", [])}
    got, errors = {}, []
    # the current year every run; the previous two years until we have them (for year-over-year comparisons)
    urls = [BASE]
    for y in (today.year - 1, today.year - 2):
        if sum(1 for d in have if d.startswith(str(y))) < 330:
            urls.append(f"{BASE}/{y}")
    for u in urls:
        try:
            rows = parse(fetch(u))
            if not rows:
                raise ValueError("no date/count rows found")
            got.update(rows)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{u}: {type(e).__name__}: {e}"[:200])
            print(f"[warn] TSA {u}: {e}", file=sys.stderr)
    if not got and not have:
        meta["tsa"] = {"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "ok": False, "errors": errors}
        raise RuntimeError("TSA: nothing read and no saved history")
    have.update(got)
    cutoff = (today - dt.timedelta(days=3 * 366)).isoformat()
    rows = sorted([d, n] for d, n in have.items() if d >= cutoff)
    data = {"rows": rows, "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "source": BASE}
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))
    os.replace(tmp, path)
    meta["tsa"] = {"at": data["generated"], "ok": bool(got), "days": len(rows), "latest": rows[-1][0] if rows else None,
                   "read_this_run": len(got), "errors": errors}


if __name__ == "__main__":
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    m = {}
    update_tsa(ROOT, m)
    print(json.dumps(m, indent=1))
