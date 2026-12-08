# Airline Industry Monitor

A peer-comparison dashboard for US-listed passenger airlines: revenue, operating margin, labor cost, labor and fuel shares of operating expense, cash returned to shareholders, liquidity and debt, plus an industry and labor news feed.

Designed, built and maintained by Rich Pantoja, Director, TWU Economic Analysis and Research (rpantoja@twu.org).

The page is `index.html`. It loads the files in `data/` each time it opens.

## How it stays current

A GitHub Actions job (`.github/workflows/update.yml`) runs every morning:

1. `scripts/update.py` pulls each carrier's structured financial data from SEC EDGAR (XBRL company facts) and rebuilds `data/financials.json`.
2. It collects recent headlines from news feeds into `data/news_feed.json`.
3. Once a week (or when forced) `scripts/dot.py` downloads DOT Form 41 schedules from BTS TranStats — P-1.2 profit and loss, P-6 expenses by object (salaries by employee group, benefits, fuel), P-1(a) monthly employees, T-100 traffic, P-10 annual headcount by employee group, P-5.2 pilot salaries and P-12(a) monthly fuel cost — and rebuilds `data/dot.json` (carrier-quarters), `data/dot_annual.json` (headcount by employee group and year) and `data/dot_fuel.json` (monthly fuel cost per gallon). Prior years are cached in `data/dot_raw_cache.json`; the current and previous year are re-downloaded to pick up revisions.
4. It downloads the daily U.S. Gulf Coast jet fuel spot price (EIA, via FRED series DJFUELUSGULF) into `data/fuel_spot.json`.
5. Once a week `scripts/proxy.py` checks each company's two most recent proxy statements (DEF 14A) and reads the CEO pay-ratio disclosure — median employee pay, CEO total and the ratio — into `data/exec_pay.json`. Compensation actually paid and CEO names come from `config/exec_pay.json`, entered by hand from each proxy.
6. Once a week `scripts/fbc.py` checks the Economic Policy Institute's Family Budget Calculator page for the newest dataset (`fbc_data_YYYY.xlsx`, updated once a year) and, when it has changed, rebuilds `data/fbc.json` (metro areas) and `data/fbc_county.json` (counties).
7. `scripts/tsa.py` reads TSA's daily checkpoint numbers (tsa.gov/travel/passenger-volumes) into `data/tsa.json`, keeping about three years so the page can compare with last year. TSA turns away requests that don't look like a browser, so the script identifies as one.
8. `scripts/nmb.py` reads the National Mediation Board's weekly activity reports (last six months) and determinations (this fiscal year and last) into `data/nmb.json`, matching entries to carriers with the name patterns in `config/labor_names.json`.
9. While reading SEC EDGAR it also saves direct links to each company's latest 10-Q, 10-K and proxy in `data/carriers.json`, for the Carrier Detail tab.
10. It commits the changed files, and GitHub Pages republishes the site.

If a carrier or feed fails to download, the previous data is kept and the failure is recorded in `data/meta.json`.

To run it on demand, open the **Actions** tab, choose **Refresh data**, then **Run workflow**. Tick *Also refresh DOT Form 41 data now* to pull DOT data outside the weekly cycle (BTS publishes quarterly financials about 75 days after quarter end).

## Design

The site's look (adopted December 2026) has a white header, underlined tabs and white cards, with Libre Franklin headings, Source Sans 3 text and Source Code Pro tickers. Other features:

- Column presets on the carrier comparison
- Pinned Ticker and Carrier columns
- Definitions folded behind a button
- Five small charts across
- Tinted status badges

It lives in the block marked `DESIGN` near the end of `index.html`, as a layer over the original styles near the top. Every rule in it starts with `html.am-v2`, and the `<html>` tag carries that class.

The typefaces (SIL Open Font License) are served from `vendor/fonts/`, so the site doesn't depend on Google Fonts and the app has them offline.

**Backups of the earlier look:**

- `classic-look-backup` (branch): the site as of December 8, 2026 with both designs and a switch (`?look=classic` / `?look=new`). Everything added that day is included: sortable CEO pay table and the Bargaining employee-group filter.
- `pre-redesign` (branch): the site exactly as it was before the redesign began.

## On a phone, and as an app

On screens under 700px wide the page switches to a phone layout: a **Menu** button in place of the tab row, two small charts across instead of one, card intros shortened to two lines (tap **More**), definitions folded away, bargaining groups as cards, and bigger buttons. All of it lives in the block marked `PHONE LAYOUT AND APP` at the end of `index.html`; the desktop layout doesn't use any of it.

The site can also be installed as an app with its own icon: airliners on rising bars, in navy and gold. The drawing is `img/app-icon.svg`; `img/app-icon-*.png`, `favicon.*` and `apple-touch-icon.png` are rendered from it.

- **iPhone:** open the site in Safari, tap **Share**, then **Add to Home Screen**.
- **Android:** Chrome offers **Install app** (or use the ⋮ menu).

`manifest.webmanifest` names the app and its icons. `sw.js` keeps a copy of the page and the latest data on the phone, so the app opens quickly and still shows the last data with no signal. It always tries for fresh data first. If you change `sw.js`'s caching rules, bump its `VERSION` so phones drop their old copies.

## Bargaining statuses: confirmed vs. signals

A group's **status** is only ever confirmed information: the 10-K's amendable date (and the status that follows from it), a ratification the company reports in its 10-Q, or a milestone in `config/labor_groups_manual.json` (entered by hand or confirmed on the admin page). When sources disagree, the newest dated one wins.

**Contract status board.** With no carrier or employee group chosen, the card below Recent changes shows every represented group in a grid of carriers by employee group, each with its status and amendable (or ratification) date. Choose a carrier or employee group and it becomes a timeline, one row per group: open contracts as a bar from the amendable date to today, upcoming amendable dates and ratifications as dots. Clicking a group in either view jumps to it in the table. Employee groups use the tracker's craft where it has one, otherwise words in the group's name (`lgrp` in `index.html`).

Union website posts, airline newsroom items and news headlines are **signals**: the tracker records its best guess at what each means ("possible tentative agreement") and the page shows the newest one under the status, marked *Unconfirmed*. Signals never change a status by themselves.

**Admin page.** `admin.html` (not linked from the site, kept out of search engines) lists every unconfirmed signal with its source. For each one you can **Confirm** it (and edit the status, date, note, source or a new amendable date first) or **Dismiss** it; the **All groups** view lets you set a status the tracker missed. Each decision is saved straight to the repository: confirmed milestones as `"override": true` entries in `config/labor_groups_manual.json`, and every decision in `config/labor_signals_reviewed.json`, so a signal isn't shown again. Saving starts the data refresh, which applies decisions right away (the full bargaining tracker still runs weekly).

The page writes with a GitHub **fine-grained access key** kept only in that browser. To make one: GitHub → Settings → Developer settings → Personal access tokens → **Fine-grained tokens** → *Generate new token*. Name it (e.g. "Airline Monitor admin"), pick an expiration, choose **Only select repositories** → `pantojar/airline-monitor`, and under **Repository permissions** set **Contents** to *Read and write*. Generate it, copy it, and paste it into the admin page once on each device. Revoke it from the same GitHub page at any time.

## Sharing a view

The address keeps the tab and every selection that differs from the defaults, e.g. `#carrier?carrier=UAL&basis=ttm` or `#pay?rwwage=42.50&rwfrom=2021-06`. **Copy link to this view** under the update time copies it (on a phone it opens the share sheet). **Copy chart** above each chart copies it as a picture for slides or a memo (or saves a PNG where the browser can't copy pictures).

## Files you might edit

| File | What it controls |
|---|---|
| `config/carriers.json` | Carriers covered, peer groups, status, notes, news search terms, and per-carrier series rules (e.g. Republic's merger break) |
| `config/overrides.json` | Hand-entered figures used only where SEC's structured data has a gap |
| `config/news_queries.json` | Industry-wide news searches (labor, fuel, earnings) |
| `config/exec_pay.json` | Hand-verified CEO pay figures: name, compensation actually paid, notes (one row per company and fiscal year) |
| `config/fbc_bases.json` | Hub and crew-base metros listed first in the Family budget card (Cost of Living tab) |
| `config/dot_carriers.json` | Operating carriers shown on the DOT tab: DOT code, owner, group, role, and footnotes |
| `data/news_curated.json` | Hand-written news items with summaries; shown alongside the automatic feed |
| `config/labor_sources.json` | Union websites the bargaining tracker reads (see below) |
| `config/labor_groups_manual.json` | Union, amendable date and (optionally) status for carriers whose 10-K describes contracts only in prose (Allegiant, Republic): one line per craft |

### Adding a union or negotiations website

Add one line to `config/labor_sources.json`. WordPress sites and sites with an RSS feed need only a name, address, the union names it speaks for and the airlines it covers:

```json
{"name": "IAM District 141", "url": "https://iam141.org", "unions": ["\\bIAM\\b", "Machinists"], "carriers": ["UAL", "ALK"]}
```

A site that has neither, but has a news page listing articles, also needs `"list"` (the news page) and `"link"` (a pattern the article addresses match). A negotiations site for one group (a flight attendants' "Contract 2026" site, say) adds `"craft"` (and `"unit"` for a regional or subsidiary), so every milestone it posts counts for that group even when the sentence doesn't name the craft:

```json
{"name": "Frontier flight attendants negotiations", "url": "https://example.org", "carriers": ["ULCC"], "craft": "flight att"}
```

A news page that lists only airline labor news (the Teamsters Airline Division page, say) can add `"all_articles": true`, so every article on it is read, not only those whose headline contains a bargaining word ("Teamsters Land Industry-Leading Deal at United Airlines" has none).

The **Union and company websites read** table on the Sources & Notes tab shows, after each weekly run, whether each site could be read and, if not, why.

## Settings

- **Repository variable `SEC_CONTACT`** (Settings → Secrets and variables → Actions → Variables): an email address. The SEC asks automated requests to identify a contact.
- **GitHub Pages** (Settings → Pages): deploy from branch `main`, folder `/ (root)`.

## Method notes

Figures are GAAP as filed, in $ millions. Quarters reported only year-to-date (every Q4, and all cash-flow items) are derived as year-to-date minus the prior year-to-date. Labor is `LaborAndRelatedExpense`; fuel is `FuelCosts`; shareholder returns are `PaymentsForRepurchaseOfCommonStock` plus dividends paid. Debt definitions vary by carrier (some include finance leases). See the **Sources & notes** tab on the page for carrier-specific gaps.

DOT figures: salaries & benefits = P-6 total salaries and related fringe benefits less the "personnel expense" line, which reproduces the SEC labor line for single-certificate carriers (United and Southwest match to the dollar). Regions are summed to a system total; ASMs are T-100 all-service (class Z). FTEs are the quarter's average of monthly P-1(a) counts.

## Author

Rich Pantoja, Director, TWU Economic Analysis and Research, Transport Workers Union of America — rpantoja@twu.org. Created 2026. Send questions and data corrections to the address above.
