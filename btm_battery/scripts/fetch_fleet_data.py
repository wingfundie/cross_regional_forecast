import os
import re
import json
import datetime as dt
import requests
import pandas as pd

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) NEM-BTM-Research/1.0"}

CER_FILES = {
    "cer_sgu_battery_capacity": "https://cer.gov.au/document/sgu-battery-capacity-2011-to-present-and-totals",
    "cer_sgu_battery_installations": "https://cer.gov.au/document/sgu-battery-installations-2011-to-present-and-totals",
    "cer_hist_voluntary_battery_1": "https://cer.gov.au/document/historical-voluntary-state-data-battery-installation-small-scale-systems",
    "cer_hist_voluntary_battery_2": "https://cer.gov.au/document/historical-voluntary-state-data-battery-installation-small-scale-systems-0",
    "cer_sgu_solar_capacity": "https://cer.gov.au/document/sgu-solar-capacity-2011-to-present-and-totals",
}


def inspect_cer_and_download():
    os.makedirs("data/btm_battery/fleet/raw_tmp", exist_ok=True)
    ledger_rows = []
    for name, url in CER_FILES.items():
        h = requests.head(url, headers=HEADERS, allow_redirects=True, timeout=30)
        cl = int(h.headers.get("Content-Length", 0) or 0)
        ctype = h.headers.get("Content-Type", "")
        cd = h.headers.get("Content-Disposition", "")
        print(f"[HEAD] {name}: status={h.status_code}, size={cl/1e6:.3f} MB, type={ctype}, cd={cd}")
        r = requests.get(url, headers=HEADERS, allow_redirects=True, timeout=60)
        r.raise_for_status()
        actual_mb = len(r.content) / 1e6
        ext = ".csv"
        ct_low = r.headers.get("Content-Type", "").lower()
        if "spreadsheetml" in ct_low or "excel" in ct_low or ".xlsx" in r.url.lower() or ".xlsx" in cd.lower() or r.content[:2] == b"PK":
            ext = ".xlsx"
        elif ".xls" in r.url.lower() or ".xls" in cd.lower():
            ext = ".xls"
        raw_path = f"data/btm_battery/fleet/raw_tmp/{name}{ext}"
        with open(raw_path, "wb") as f:
            f.write(r.content)
        print(f"  downloaded {actual_mb:.3f} MB -> {raw_path} (final url: {r.url})")
        # Inspect structure
        if ext == ".csv":
            # Read first few lines to see header offset
            with open(raw_path, "r", encoding="utf-8-sig", errors="replace") as f:
                head_lines = [f.readline().strip() for _ in range(8)]
            print("  first lines:", head_lines[:5])
            # Try parsing
            header_idx = 0
            for idx, line in enumerate(head_lines):
                if "postcode" in line.lower() or "state" in line.lower() or "small unit" in line.lower():
                    header_idx = idx
                    break
            df = pd.read_csv(raw_path, skiprows=header_idx, encoding="utf-8-sig")
            print(f"  parsed shape={df.shape}, cols[:8]={df.columns.tolist()[:8]}, cols[-6:]={df.columns.tolist()[-6:]}")
            pq_path = f"data/btm_battery/fleet/{name}.parquet"
            # Convert mixed object columns safely to string or numeric
            for c in df.columns:
                if df[c].dtype == object:
                    df[c] = df[c].astype(str)
            df.to_parquet(pq_path, compression="zstd", index=False)
            on_disk_mb = os.path.getsize(pq_path) / 1e6
            os.remove(raw_path)
            ledger_rows.append({
                "name": name, "url": r.url, "est_mb": round(cl/1e6, 3),
                "dl_mb": round(actual_mb, 3), "disk_mb": round(on_disk_mb, 3),
                "rows": len(df), "cols": len(df.columns), "pq_path": pq_path
            })
        else:
            # Handle Excel if present
            total_disk = 0.0
            with pd.ExcelFile(raw_path) as xl:
                sheets = xl.sheet_names
                print("  excel sheets:", sheets)
                for s in sheets:
                    df = xl.parse(s)
                    for c in df.columns:
                        if df[c].dtype == object:
                            df[c] = df[c].astype(str)
                    safe_s = re.sub(r"[^a-zA-Z0-9_]+", "_", s).strip("_").lower()
                    pq_path = f"data/btm_battery/fleet/{name}__{safe_s}.parquet"
                    df.to_parquet(pq_path, compression="zstd", index=False)
                    total_disk += os.path.getsize(pq_path) / 1e6
                    print(f"    sheet '{s}' shape={df.shape}, cols[:6]={df.columns.tolist()[:6]}")
            os.remove(raw_path)
            ledger_rows.append({
                "name": name, "url": r.url, "est_mb": round(cl/1e6, 3),
                "dl_mb": round(actual_mb, 3), "disk_mb": round(total_disk, 3),
                "sheets": sheets
            })
    try:
        os.rmdir("data/btm_battery/fleet/raw_tmp")
    except OSError:
        pass
    with open("data/btm_battery/meta/cer_fetch_summary.json", "w", encoding="utf-8") as f:
        json.dump(ledger_rows, f, indent=2)
    print("\nCER fetch complete:", json.dumps(ledger_rows, indent=2))


def probe_nemweb_late2026():
    print("\n=== PROBE NEMWEB 2026_09..2026_11 & MARKETNOTICE ===")
    results = {}
    for ym in ["2026_09", "2026_10", "2026_11"]:
        base = f"https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/2026/MMSDM_{ym}/MMSDM_Historical_Data_SQLLoader/DATA/"
        r = requests.get(base, headers=HEADERS, timeout=25)
        print(f"{ym}: status={r.status_code}")
        if r.status_code == 200:
            found = []
            for m in re.finditer(r"(\d+)\s+<A HREF=\"([^\"]+)\">([^<]+)</A>", r.text, re.I):
                size_b, href, text = int(m.group(1)), m.group(2), m.group(3)
                if any(k in text.upper() for k in ["DISPATCHREGIONSUM", "DISPATCHPRICE", "ROOFTOP_PV_ACTUAL", "MARKETNOTICE"]):
                    found.append({"file": text, "href": href, "mb": round(size_b / 1e6, 2)})
            results[ym] = found
            for item in found:
                print(f"  {item['file']}: {item['mb']} MB")
    # Also check 2024-2026 MARKETNOTICE in one sample month (2026_08)
    base_mn = "https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/2026/MMSDM_2026_08/MMSDM_Historical_Data_SQLLoader/DATA/"
    r = requests.get(base_mn, headers=HEADERS, timeout=25)
    if r.status_code == 200:
        for m in re.finditer(r"(\d+)\s+<A HREF=\"([^\"]+)\">([^<]+)</A>", r.text, re.I):
            if "MARKETNOTICE" in m.group(3).upper():
                print(f"  sample 2026_08 MARKETNOTICE: {m.group(3)} = {int(m.group(1))/1e6:.2f} MB")
    with open("data/btm_battery/meta/nemweb_late2026_probe.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    inspect_cer_and_download()
    probe_nemweb_late2026()
