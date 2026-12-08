"""Research data: every 8-K (company event notice) the S&P 500 stocks filed with the SEC since a start date.

Source: SEC EDGAR, free, no key. Each row has the exact acceptance time (UTC) and the item codes
(2.02 results, 5.02 officers, 8.01 other event, ...). Only the filing list is stored, not the text.
Writes ONLY to the local SQLite file (never DATABASE_URL / Neon). Run from Backend/:

    .venv/bin/python -m pipeline.sec_filings [--since 2024-12-01] [--limit 5] [--db planwise.db]
"""
import argparse
import json
import sqlite3
import time
import urllib.error
import urllib.request
from io import StringIO

import pandas as pd

# A generic client name on purpose: SEC wants a contact there, and none is given without asking the owner.
USER_AGENT = "research-script/1.0"
# www.sec.gov refuses a client name with no contact (403), so the ticker -> CIK table comes from Wikipedia,
# the same list `pipeline.ingest` reads. data.sec.gov accepts the generic name.
WIKI_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
SUBMISSIONS = "https://data.sec.gov/submissions/{name}"
DELAY_S = 0.15  # about 6 requests a second, under SEC's limit of 10

SCHEMA = """CREATE TABLE IF NOT EXISTS sec_filings (
  accession TEXT NOT NULL, ticker TEXT NOT NULL, cik TEXT NOT NULL, form TEXT NOT NULL,
  filing_date TEXT NOT NULL, accepted_at TEXT NOT NULL, items TEXT NOT NULL, primary_doc TEXT NOT NULL,
  PRIMARY KEY (accession, ticker))"""  # two share classes (GOOG, GOOGL) of one company share a filing


def fetch_json(url: str, tries: int = 4):
    for attempt in range(tries):
        time.sleep(DELAY_S)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            if exc.code not in (429, 500, 502, 503) or attempt == tries - 1:
                raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == tries - 1:
                raise
        time.sleep(2 ** attempt)


def cik_table() -> dict[str, str]:
    """{ticker: 10-digit CIK} for the S&P 500, tickers written with a dash (BRK-B) like our `universe` table."""
    page = urllib.request.urlopen(urllib.request.Request(WIKI_URL, headers={"User-Agent": USER_AGENT}), timeout=30).read()
    table = pd.read_html(StringIO(page.decode("utf-8")))[0]
    return {str(s).replace(".", "-"): str(int(c)).zfill(10) for s, c in zip(table["Symbol"], table["CIK"])}


def rows_from_block(block: dict, ticker: str, cik: str, since: str) -> list[tuple]:
    """8-K rows of one columnar block (`filings.recent` or an older file) with filing_date >= since."""
    out = []
    for i, form in enumerate(block["form"]):
        if form.startswith("8-K") and block["filingDate"][i] >= since:
            out.append((block["accessionNumber"][i], ticker, cik, form, block["filingDate"][i],
                        block["acceptanceDateTime"][i], block["items"][i], block["primaryDocument"][i]))
    return out


def rows_for_company(sub: dict, ticker: str, since: str, get_old=fetch_json) -> list[tuple]:
    """All 8-K rows since `since`; older files are read only while the block still reaches back past `since`."""
    cik = str(sub["cik"]).zfill(10)
    block = sub["filings"]["recent"]
    rows = rows_from_block(block, ticker, cik, since)
    reaches_back = bool(block["filingDate"]) and min(block["filingDate"]) >= since
    for ref in sub["filings"].get("files", []) if reaches_back else []:
        old = get_old(SUBMISSIONS.format(name=ref["name"]))
        if old:
            rows += rows_from_block(old, ticker, cik, since)
            if old["filingDate"] and min(old["filingDate"]) < since:
                break
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default="planwise.db")
    parser.add_argument("--since", default="2024-12-01")
    parser.add_argument("--limit", type=int, default=0, help="only the first N tickers (test run)")
    args = parser.parse_args()

    conn = sqlite3.connect(args.db)  # plain sqlite3 on purpose: never goes through DATABASE_URL
    conn.execute(SCHEMA)
    tickers = [r[0] for r in conn.execute("SELECT ticker FROM universe ORDER BY ticker")]
    if args.limit:
        tickers = tickers[:args.limit]
    cik_of = cik_table()
    missing, failed, total = [], [], 0
    for n, ticker in enumerate(tickers, 1):
        cik = cik_of.get(ticker)
        if not cik:
            missing.append(ticker)
            continue
        try:
            sub = fetch_json(SUBMISSIONS.format(name=f"CIK{cik}.json"))
            rows = rows_for_company(sub, ticker, args.since) if sub else []
        except Exception as exc:  # one bad company must not stop the other 499
            failed.append(f"{ticker} ({type(exc).__name__})")
            continue
        conn.executemany("INSERT OR REPLACE INTO sec_filings VALUES (?,?,?,?,?,?,?,?)", rows)
        conn.commit()
        total += len(rows)
        if n % 50 == 0:
            print(f"{n}/{len(tickers)} tickers, {total} filings so far", flush=True)
    print(f"done: {len(tickers) - len(missing) - len(failed)} tickers, {total} filings since {args.since}")
    print(f"no SEC id for {len(missing)}: {missing}")
    print(f"failed {len(failed)}: {failed}")


if __name__ == "__main__":
    main()
