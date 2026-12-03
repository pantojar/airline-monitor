"""National Mediation Board activity: weekly activity reports and representation determinations.

- Weekly Activity Reports (nmb.gov .../weekly-activity-report-2/): new mediation dockets, reassigned cases,
  ratifications and closed cases, new representation applications, ballots mailed, elections underway,
  representation cases closed. The reports are hand-formatted web pages (tables in some weeks, plain
  paragraphs in others), so each section is read as lines and split into entries at case numbers.
- Determinations (.../agency-determinations/fy20XX-determinations/): one table per fiscal year
  (page cite, date, case, carrier, union, craft or class, disposition, link to the decision).

Entries are matched to the dashboard's carriers with the same name patterns the bargaining tracker
uses (config/labor_names.json). Writes data/nmb.json.
"""
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.request

SITE = "https://nmb.gov/NMB_Application/index.php"
WEEKLY_INDEX = SITE + "/weekly-activity-report-2/"
DETERMINATIONS_INDEX = SITE + "/agency-determinations/"
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

# section headings in a weekly report -> short label for the page
SECTIONS = [
    (r"new\s+dockets?", "New mediation case"),
    (r"mediation\s+cases?\s+(?:assigned\s*/\s*)?reassigned", "Mediator reassigned"),
    (r"ratifications?\s*/\s*closed\s+cases?", "Ratified or closed (mediation)"),
    (r"(?:meetings,\s*)?training,?\s+and\s+facilitation", "Training or facilitation"),
    (r"new\s+applications?", "Representation application"),
    (r"elections?\s+authorized", "Election authorized"),
    (r"ballot\s+instructions\s+mailed", "Ballots mailed"),
    (r"elections?\s+underway", "Election underway"),
    (r"cases?\s+closed", "Representation case closed"),
    (r"interference\s+cases?", "Interference case"),
    (r"arbitration", None),  # end of the useful part
]
HEAD_RE = re.compile(r"^\s*(?:" + "|".join(f"({p})" for p, _ in SECTIONS) + r")\s*:?\s*(.*)$", re.I)
CASE_RE = re.compile(r"\b(?:A|R|CR|CJ|RD|T|F|E)-\s?\d{3,5}\b")
NOISE_RE = re.compile(r"^(?:MEDIATION\s*/\s*ADR|REPRESENTATION|Weekly Activity Report\b.*|[A-Z][a-z]+ \d{1,2}(?:, \d{4})?\s*[–-]\s*[A-Z]?[a-z]* ?\d{1,2},? \d{4})\s*:?$", re.I)
SKIP_LINE_RE = re.compile(r"^(?:case\s*(?:#|no\.?)|carrier|org\.?|craft|approx|mediator|investigator|count\s+date|disposition|status|date|docket|PMS)(?:\b|(?<=#)|(?<=\.))", re.I)
RAIL_RE = re.compile(r"rail(?:road|way)?s?\b|\bRR\b|\btransit\b|\bmetra\b|amtrak|\bLIRR\b|\bNICTD\b|\bCOASTER\b|\bBLET\b|SMART-TD|\bBMWED|\bBRS\b|\bTCU\b|\bATDA\b", re.I)


def fetch(url, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA, "Accept": "text/html", "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(3 * (i + 1))
    raise last


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def main_content(page):
    """The article body, without the site's menus."""
    m = re.search(r'(?is)<(?:div|article)[^>]+class="[^"]*(?:entry-content|post-content|page-content)[^"]*"[^>]*>(.*)', page)
    body = m.group(1) if m else page
    body = re.sub(r"(?is)<(script|style|nav|header|footer)\b.*?</\1>", " ", body)
    return body


def lines_of(fragment):
    """HTML -> lines: one per paragraph, list item or table row (cells joined with spaces)."""
    s = re.sub(r"(?is)</t[hd]>\s*", " ", fragment)
    s = re.sub(r"(?is)<br\s*/?>|</(?:p|tr|li|h\d|div)>", "\n", s)
    return [ln for ln in (text(x) for x in s.split("\n")) if ln]


def carrier_matcher(root):
    with open(os.path.join(root, "config", "labor_names.json"), encoding="utf-8") as f:
        names = json.load(f)
    pats = []
    for key, v in names.items():
        try:
            rx = re.compile(v.get("match") or re.escape(v["name"]), re.I)
        except re.error:
            rx = re.compile(re.escape(v["name"]), re.I)
        pats.append((rx, v.get("parent") or key, v["name"]))

    def match(s):
        for rx, ticker, name in pats:
            if rx.search(s):
                return ticker, name
        return None, None
    return match


def parse_weekly(page):
    """-> [(section label, case or None, entry text)] for one weekly report."""
    out, label, buf, case = [], None, [], None

    def flush():
        nonlocal buf, case
        t = " ".join(buf).strip(" –-:")
        if not case and len(t.split()) < 4:  # a stray label or column heading, not an entry
            t = ""
        if label and t and not re.fullmatch(r"none\.?", t, re.I):
            out.append((label, case, t))
        buf, case = [], None

    for ln in lines_of(main_content(page)):
        h = HEAD_RE.match(ln)
        if h:
            flush()
            idx = next(i for i, g in enumerate(h.groups()[:-1]) if g)
            label = SECTIONS[idx][1]
            if label is None:
                break
            rest = h.groups()[-1]
            if rest and not re.fullmatch(r"none\.?", rest, re.I):
                buf.append(rest)
            continue
        if label is None or NOISE_RE.match(ln) or (SKIP_LINE_RE.match(ln) and not CASE_RE.search(ln)):
            continue
        m = CASE_RE.search(ln)
        if m and m.start() < 3:  # a line that starts a new case
            flush()
            case = m.group(0).replace(" ", "")
            ln = ln[m.end():].strip()
        buf.append(ln)
    flush()
    return out


def weekly_links(index_page, limit):
    """[(week ending YYYY-MM-DD, url)] newest first, from the index's 'MM-DD-YYYY:Weekly Activity Report' links."""
    out = []
    for href, label in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', index_page):
        m = re.search(r"(\d{2})-(\d{2})-(\d{4})\s*:\s*Weekly Activity Report", text(label), re.I)
        if m:
            out.append((f"{m[3]}-{m[1]}-{m[2]}", html.unescape(href)))
    seen, uniq = set(), []
    for d, u in sorted(out, reverse=True):
        if u not in seen:
            seen.add(u)
            uniq.append((d, u))
    return uniq[:limit]


def parse_determinations(page):
    """-> [{date, case, carrier, union, craft, disposition, url}] from a fiscal year's table."""
    rows = []
    for tr in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", main_content(page)):
        cells = re.findall(r"(?is)<t[hd][^>]*>(.*?)</t[hd]>", tr)
        if len(cells) < 7:
            continue
        vals = [text(c) for c in cells]
        m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", vals[1])
        if not m:
            continue  # the header row
        link = re.search(r'href="([^"]+)"', tr)
        rows.append({"date": f"{m[3]}-{int(m[1]):02d}-{int(m[2]):02d}", "case": vals[2], "carrier": vals[3], "union": vals[4],
                     "craft": vals[5], "disposition": vals[6], "url": html.unescape(link.group(1)) if link else None})
    return rows


def update_nmb(root, meta, weeks=26):
    match = carrier_matcher(root)
    errors, weekly, dets = [], [], []
    try:
        links = weekly_links(fetch(WEEKLY_INDEX), weeks)
        if not links:
            raise ValueError("no weekly report links found on the index page")
        for wk, url in links:
            try:
                for label, case, t in parse_weekly(fetch(url)):
                    ticker, name = match(t)
                    weekly.append({"week": wk, "section": label, "case": case, "text": t[:400], "url": url,
                                   "ticker": ticker, "carrier": name, "rail": bool(RAIL_RE.search(t)) and not ticker})
                time.sleep(0.5)
            except Exception as e:  # noqa: BLE001
                errors.append(f"{url}: {type(e).__name__}: {e}"[:200])
    except Exception as e:  # noqa: BLE001
        errors.append(f"weekly index: {type(e).__name__}: {e}"[:200])
    try:
        idx = fetch(DETERMINATIONS_INDEX)
        fy = []
        for href, label in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', idx):
            m = re.search(r"fiscal\s+year\s+(\d{4})", text(label), re.I)
            if m:
                fy.append((int(m[1]), html.unescape(href)))
        for year, url in sorted(set(fy), reverse=True)[:2]:  # the current fiscal year and the one before
            for r in parse_determinations(fetch(url)):
                ticker, name = match(r["carrier"])
                r.update({"fy": year, "ticker": ticker, "matched": name, "rail": bool(RAIL_RE.search(r["carrier"] + " " + r["union"])) and not ticker})
                dets.append(r)
            time.sleep(0.5)
        if not fy:
            raise ValueError("no fiscal-year links found on the determinations page")
    except Exception as e:  # noqa: BLE001
        errors.append(f"determinations: {type(e).__name__}: {e}"[:200])
    # a case is listed again in each week's report while it's open: keep the week it was first reported
    # (for an election underway, the latest week), so each milestone appears once
    keep = {}
    for w in sorted(weekly, key=lambda x: x["week"]):
        k = (w["case"] or w["text"], w["section"])
        if k not in keep or w["section"] == "Election underway":
            keep[k] = w
    weekly = sorted(keep.values(), key=lambda x: x["week"], reverse=True)
    for e in errors:
        print(f"[warn] NMB {e}", file=sys.stderr)
    path = os.path.join(root, "data", "nmb.json")
    if not weekly and not dets:
        meta["nmb"] = {"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "ok": False, "errors": errors}
        raise RuntimeError("NMB: nothing read")
    try:  # keep the last good half if one half failed this run
        with open(path, encoding="utf-8") as f:
            old = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        old = {}
    data = {"weekly": weekly or old.get("weekly", []), "determinations": dets or old.get("determinations", []),
            "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "sources": {"weekly": WEEKLY_INDEX, "determinations": DETERMINATIONS_INDEX}}
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    meta["nmb"] = {"at": data["generated"], "ok": bool(weekly) and bool(dets), "weekly_entries": len(weekly),
                   "determinations": len(dets), "errors": errors}


if __name__ == "__main__":
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    m = {}
    update_nmb(ROOT, m)
    print(json.dumps(m, indent=1))
