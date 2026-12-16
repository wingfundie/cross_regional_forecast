import glob
import os
import re
import json
import pandas as pd
import requests


def inspect_local_tables():
    print("=== LOCAL TABLES ===")
    for tbl in ["DISPATCHPRICE", "DISPATCHREGIONSUM", "ROOFTOP_PV_ACTUAL"]:
        files = sorted(glob.glob(f"data/tables/{tbl}/*.parquet"))
        print(f"{tbl}: {len(files)} files")
        if not files:
            continue
        dates = []
        for f in files:
            base = os.path.basename(f)
            m = re.findall(r"(20\d{6})", base)
            if m:
                dates.append((m[0], base))
        dates.sort()
        print(f"  earliest file: {dates[0] if dates else files[0]}")
        print(f"  latest file:   {dates[-1] if dates else files[-1]}")
        df = pd.read_parquet(files[-1])
        print(f"  cols ({len(df.columns)}): {df.columns.tolist()}")
        for col in df.columns:
            if any(k in col.upper() for k in ["WDR", "DEMAND", "BDU", "STORAGE", "RAISE", "LOWER", "RRP"]):
                pass
        wdr_cols = [c for c in df.columns if any(k in c.upper() for k in ["WDR", "DEMAND", "NONSCHED", "BDU", "EXCESS", "LOAD"])]
        print(f"  key demand/wdr cols: {wdr_cols}")


def probe_web_sources():
    print("\n=== WEB SOURCE PROBE ===")
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    urls = [
        "https://cer.gov.au/markets/reports-and-data/small-scale-installation-postcode-data",
        "https://aemo.com.au/energy-systems/electricity/der-register/data-der/data-dashboard",
        "https://aemo.com.au/energy-systems/electricity/national-electricity-market-nem/nem-forecasting-and-planning/forecasting-and-reliability/nem-electricity-statement-of-opportunities-esoo",
        "https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/2026/",
        "https://nemweb.com.au/Reports/Current/Market_Notice/",
        "https://nemweb.com.au/Reports/Archive/Market_Notice/",
    ]
    out = {}
    for url in urls:
        try:
            r = requests.get(url, headers=headers, timeout=25, allow_redirects=True)
            links = sorted(set(re.findall(r'href=["\']([^"\']+)["\']', r.text, re.I)))
            data_links = [
                l for l in links
                if any(ext in l.lower() for ext in [".csv", ".xlsx", ".xls", ".zip", "mmsdm_2026", "battery", "batteries", "storage", "der", "sgu"])
            ]
            print(f"URL: {url} -> {r.status_code} ({r.url}), bytes={len(r.content)}, data_links={len(data_links)}")
            for dl in data_links[:25]:
                print(f"  - {dl}")
            out[url] = {"status": r.status_code, "final_url": r.url, "data_links": data_links[:40]}
        except Exception as e:
            print(f"ERR: {url} -> {e}")
            out[url] = {"error": str(e)}
    os.makedirs("data/btm_battery/meta", exist_ok=True)
    with open("data/btm_battery/meta/source_probe.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)


if __name__ == "__main__":
    inspect_local_tables()
    probe_web_sources()
