"""One-off research helper: pull every 10-K a company filed and keep the sentences about
contract ratifications and agreements, for checking ratification dates by hand.
Run by the "Search 10-Ks" workflow (Actions tab); writes out/ratification_<ticker>.md."""
import html, json, os, re, sys, time, urllib.request

UA = f"AirlineFinancialMonitor {os.environ.get('SEC_CONTACT', '').strip() or 'github.com/' + os.environ.get('GITHUB_REPOSITORY', 'airline-monitor')}"
WORDS = re.compile(r"ratif|tentative agreement|new (collective bargaining|labor) agreement|(agreement|contract) (was|were) (reached|approved)|extension of (the|its|their) (collective bargaining )?agreement|joint collective bargaining", re.I)


def get(url):
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(3 * (i + 1))
    raise last


def text(doc):
    doc = re.sub(r"(?is)<(script|style|ix:header)[^>]*>.*?</\1>", " ", doc)
    doc = re.sub(r"(?i)<(br|/p|/div|/tr|/li|/h\d)[^>]*>", "\n", doc)
    doc = re.sub(r"<[^>]+>", " ", doc)
    doc = html.unescape(doc).replace("\xa0", " ")
    return re.sub(r"[ \t]+", " ", doc)


def main(cik, ticker):
    sub = json.loads(get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json"))
    pages = [sub["filings"]["recent"]] + [json.loads(get("https://data.sec.gov/submissions/" + f["name"])) for f in sub["filings"].get("files", [])]
    rows = []
    for r in pages:
        for i, form in enumerate(r["form"]):
            if form in ("10-K", "10-K405"):
                rows.append((r["filingDate"][i], r["reportDate"][i], r["accessionNumber"][i], r["primaryDocument"][i]))
    rows.sort(reverse=True)
    out = [f"# {ticker} 10-K sentences about ratifications and agreements\n"]
    for filed, period, acc, doc in rows:
        url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{doc}"
        time.sleep(0.3)
        try:
            t = text(get(url))
        except Exception as e:  # noqa: BLE001
            out.append(f"\n## 10-K for {period} (filed {filed})\n{url}\nFETCH FAILED: {e}\n")
            continue
        paras = [p.strip() for p in t.split("\n") if p.strip()]
        hits, seen = [], set()
        for p in paras:
            for s in re.split(r"(?<=[.;])\s+(?=[A-Z(])", p):
                s = s.strip()
                if 30 < len(s) < 1500 and WORDS.search(s) and s not in seen:
                    seen.add(s); hits.append(s)
        out.append(f"\n## 10-K for {period} (filed {filed})\n{url}\n" + "\n".join("- " + h for h in hits) + "\n")
        print(filed, len(hits), flush=True)
    os.makedirs("out", exist_ok=True)
    open(f"out/ratification_{ticker}.md", "w", encoding="utf-8").write("\n".join(out))


if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2])
