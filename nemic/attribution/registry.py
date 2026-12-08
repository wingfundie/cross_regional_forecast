"""Stage `registry`: dated DUID registry with fuel, capacity and trading portfolio, plus retail shares."""
import argparse
import csv
import io
import zipfile
from datetime import datetime, timezone

import pandas as pd

from nemic.attribution.common import (DATA, EVIDENCE, FIRST_INTERVAL_END, FUELS, LAST_INTERVAL_END,
                                      PORTFOLIOS, REGIONS, ROOT, reserve, sha, write_json)

OUT = DATA / "reference/unit_registry.parquet"
CSV_OUT = EVIDENCE / "unit_registry.csv"
RETAIL_OUT = EVIDENCE / "retail_shares.csv"
COLUMNS = ["DUID", "station", "region", "fuel", "dispatch_type", "registered_mw", "participant_id",
           "portfolio", "valid_from", "valid_to", "equity_owner", "source"]

SUMMARY_SOURCES = [ROOT / "data/constraint_qni_2y/standing/DUDETAILSUMMARY.parquet",
                   ROOT / "data/constraint_vni_2y/standing/DUDETAILSUMMARY.parquet"]
STANDING_ZIP = ROOT / "data/raw/PUBLIC_ARCHIVE%23{}%23FILE01%23202607010000.zip"
MMSDM_URL = ("https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/2026/MMSDM_2026_07/"
             "MMSDM_Historical_Data_SQLLoader/DATA/PUBLIC_ARCHIVE%23{}%23FILE01%23202607010000.zip")
SUMMARY_URL = MMSDM_URL.format("DUDETAILSUMMARY")

WINDOW_START = FIRST_INTERVAL_END.normalize()
WINDOW_END = LAST_INTERVAL_END

URL = {
    "AGL": "https://www.agl.com.au/about-agl/operations",
    "Origin": "https://www.originenergy.com.au/about/who-we-are/what-we-do/generation/",
    "EnergyAustralia": "https://www.energyaustralia.com.au/about-us/what-we-do/generating-energy",
    "Snowy Hydro": "https://www.snowyhydro.com.au/generation/",
    "Alinta": "https://www.alintaenergy.com.au/about-us/power-generation",
    "Stanwell": "https://www.stanwell.com/our-energy-assets",
    "CS Energy": "https://www.csenergy.com.au/what-we-do/power-generation",
}

# Registered participant -> (portfolio, equity owner where it differs from the trader, source).
PARTICIPANTS = {
    "MACQGEN": ("AGL", "", URL["AGL"]),
    "LOYYANGA": ("AGL", "", URL["AGL"]),
    "TIPSCO": ("AGL", "", URL["AGL"]),
    "SOUTHHYD": ("AGL", "", URL["AGL"]),
    "SOUTHYD2": ("AGL", "", URL["AGL"]),
    "AGLLBESS": ("AGL", "", "https://www.agl.com.au/about-agl/operations/liddell-battery"),
    "AGLWBESS": ("AGL", "Vena Energy", "https://www.agl.com.au/about-agl/how-we-source-energy"),
    "AGLPARFQ": ("AGL", "Tilt Renewables", "https://www.agl.com.au/about-agl/operations/coopers-gap-wind-farm"),
    "AGLPARFW": ("AGL", "Powering Australian Renewables / Tilt Renewables", "https://www.agl.com.au/about-agl/how-we-source-energy"),
    "AGLES": ("AGL", "", URL["AGL"]),
    "AGLE": ("AGL", "", URL["AGL"]),
    "OERARING": ("Origin", "", URL["Origin"]),
    "BORAL": ("Origin", "", URL["Origin"]),
    "OEBESS": ("Origin", "", URL["Origin"]),
    "URANQNTY": ("Origin", "", URL["Origin"]),
    "TRUDW": ("EnergyAustralia", "", URL["EnergyAustralia"]),
    "TALL": ("EnergyAustralia", "", URL["EnergyAustralia"]),
    "YALLOURN": ("EnergyAustralia", "", URL["EnergyAustralia"]),
    "ECOGEN": ("EnergyAustralia", "", URL["EnergyAustralia"]),
    "HALLETT": ("EnergyAustralia", "",
                "https://www.energyaustralia.com.au/about-us/what-we-do/generating-energy/hallett-power-station"),
    "SNOWY": ("Snowy Hydro", "Commonwealth of Australia", URL["Snowy Hydro"]),
    "EDISON": ("Alinta", "", "https://www.alintaenergy.com.au/about-us/power-generation/loy-yang-b"),
    "ALNTARES": ("Alinta", "", URL["Alinta"]),
    "ALNTBHWF": ("Alinta", "", URL["Alinta"]),
    "STANWELL": ("Stanwell", "", URL["Stanwell"]),
    "STANCCWF": ("Stanwell", "Squadron Energy", URL["Stanwell"]),
    "STANWAM1": ("Stanwell", "Stanwell 50% / Cubico 50%", URL["Stanwell"]),
    "STANWAM2": ("Stanwell", "Stanwell 50% / Cubico 50%", URL["Stanwell"]),
    "CSENERGY": ("CS Energy", "", URL["CS Energy"]),
    "CAPTPL": ("CS Energy", "CS Energy 50% / IG Power (Callide) 50% (Callide Power Trading JV)",
               "https://www.accc.gov.au/public-registers/mergers-and-acquisitions-registers/"
               "public-informal-merger-reviews-register/cs-energy-limited-callide-c"),
}

# Trading arrangements where the AEMO registered participant is not the trader.
# (DUIDs, portfolio, from, to, equity owner, source)
ARRANGEMENTS = [
    (("GSTONE1", "GSTONE2", "GSTONE3", "GSTONE4", "GSTONE5", "GSTONE6"), "CS Energy", None, None,
     "Gladstone joint venture (Rio Tinto-managed); CS Energy trades surplus under the Gladstone IPPA",
     "https://www.csenergy.com.au/what-we-do/power-generation/gladstone-power-station"),
    (("BALB1", "BALBG1", "BALBL1"), "EnergyAustralia", None, None, "Spotless / AusNet (Ballarat ESS)",
     "https://www.energyaustralia.com.au/about-us/energy-generation/ballarat-battery-storage"),
    (("GANNB1", "GANNBG1", "GANNBL1"), "EnergyAustralia", None, None, "Edify Energy / Wirsol (Gannawarra ESS)",
     "https://www.energyaustralia.com.au/about-us/energy-generation/gannawarra-battery-storage"),
    (("DPNTB1", "DPNTBG1", "DPNTBL1", "RIVNB2", "RIVNBG2", "RIVNBL2"), "EnergyAustralia", None, None,
     "Edify Energy / Federation Asset Management",
     "https://www.energyaustralia.com.au/about-us/media/news/energyaustralia-announces-commercial-operation-90mw-riverina-and-darlington"),
    (("KIDSPHG1", "KIDSPHG2", "KIDSPHL1", "KIDSPHL2"), "EnergyAustralia", None, None,
     "Genex Power (J-Power from 2024)",
     "https://www.energyaustralia.com.au/about-us/media/news/energyaustralia-agreement-powers-kidston-pumped-hydro-project"),
]

BROWN_COAL_STATIONS = {"LOYYANGA", "LOYYB", "YALLOURN"}
# Stations whose units carry no CO2E source in the standing tables (pumps, aggregate DUIDs, peakers).
STATION_FUEL = {
    "SNOWY": "hydro", "SNOWY1": "hydro", "SNOWY2": "hydro", "SNOWY3": "hydro", "SNOWY6": "hydro",
    "SNWYGJP2": "hydro", "TUMUT1": "hydro", "TUMUT2": "hydro", "TUMUT3": "hydro", "MURRAY": "hydro",
    "MURRAY1": "hydro", "MURRAY2": "hydro", "SHOALHAV": "hydro", "KIDSPHES": "hydro", "WIVENHOE": "hydro",
    "MIDLDPS": "hydro", "ERGT01": "liquid", "SNUG": "liquid", "CALLIDE": "black_coal", "TULLYSM": "other",
}
DUID_FUEL = {"ERGT01": "liquid"}
SOURCE_FUEL = [  # (substring of AEMO CO2E_ENERGY_SOURCE, fuel), first match wins
    ("battery", "battery"), ("hydro", "hydro"), ("brown coal", "brown_coal"), ("black coal", "black_coal"),
    ("natural gas", "gas"), ("coal seam", "gas"), ("coal mine waste", "gas"), ("ethane", "gas"),
    ("wind", "wind"), ("solar", "solar"), ("diesel", "liquid"), ("kerosene", "liquid"),
]
NON_GENERATOR_PREFIXES = ("DR", "AS", "VS")
PSEUDO_PARTICIPANTS = ("NEMRESTR", "BASSLINK")


def standing_table(name):
    with zipfile.ZipFile(STANDING_ZIP.parent / STANDING_ZIP.name.format(name)) as z:
        for member in z.namelist():
            if not member.lower().endswith(".csv"):
                continue
            header, rows = None, []
            with z.open(member) as raw:
                for row in csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")):
                    if row and row[0] == "I" and row[2] == name:
                        header = row[4:]
                    elif row and row[0] == "D" and row[2] == name:
                        rows.append(row[4:])
            return pd.DataFrame(rows, columns=header)
    raise FileNotFoundError(name)


def load_segments():
    cols = ["DUID", "START_DATE", "END_DATE", "DISPATCHTYPE", "REGIONID", "STATIONID", "PARTICIPANTID", "LASTCHANGED",
            "SCHEDULE_TYPE"]
    d = pd.concat([pd.read_parquet(p, columns=cols) for p in SUMMARY_SOURCES if p.exists()], ignore_index=True)
    for c in ["START_DATE", "END_DATE", "LASTCHANGED"]:
        d[c] = pd.to_datetime(d[c].str.replace(r"^2999", "2100", regex=True), format="%Y/%m/%d %H:%M:%S")
    d = d.sort_values(["DUID", "START_DATE", "LASTCHANGED"]).drop_duplicates(["DUID", "START_DATE"], keep="last")
    nxt = d.groupby("DUID").START_DATE.shift(-1)
    d["END_DATE"] = d.END_DATE.where(nxt.isna() | (d.END_DATE <= nxt), nxt)
    # Non-scheduled DUIDs include Snowy/Murray component units that duplicate their scheduled aggregate and
    # station no-load units; the study's dispatch and price-setter stages only see scheduled/semi-scheduled DUIDs.
    d = d[(d.END_DATE > WINDOW_START) & (d.START_DATE < WINDOW_END) & d.SCHEDULE_TYPE.ne("NON-SCHEDULED")
          & ~d.PARTICIPANTID.isin(PSEUDO_PARTICIPANTS)].copy()
    d["valid_from"] = d.START_DATE.clip(lower=WINDOW_START)
    d["valid_to"] = d.END_DATE.clip(upper=WINDOW_END)
    d["region"] = d.REGIONID.str.removesuffix("1")
    return d


def fuel_map(segments):
    genunits = standing_table("GENUNITS").sort_values("LASTCHANGED").drop_duplicates("GENSETID", keep="last")
    alloc = standing_table("DUALLOC").merge(genunits[["GENSETID", "CO2E_ENERGY_SOURCE"]], on="GENSETID")
    alloc = alloc[alloc.CO2E_ENERGY_SOURCE.str.strip().ne("")]
    sources = alloc.groupby("DUID").CO2E_ENERGY_SOURCE.agg(lambda s: " | ".join(sorted(set(s.str.lower()))))
    units = segments.sort_values("valid_to").drop_duplicates("DUID", keep="last").set_index("DUID")

    def from_source(text):
        return next((fuel for key, fuel in SOURCE_FUEL if key in text), "other") if text else None

    fuel = {}
    for duid, unit in units.iterrows():
        f = DUID_FUEL.get(duid) or STATION_FUEL.get(unit.STATIONID)
        if f is None and unit.DISPATCHTYPE == "BIDIRECTIONAL":
            f = "battery"
        f = f or from_source(sources.get(duid))
        if f in ("black_coal", "brown_coal"):
            f = "brown_coal" if unit.STATIONID in BROWN_COAL_STATIONS else "black_coal"
        fuel[duid] = f
    by_station = pd.Series(fuel).groupby(units.STATIONID)
    station = by_station.agg(lambda s: s.dropna().mode().iat[0] if s.notna().any() else None)
    storage = by_station.agg(lambda s: next((f for f in ("battery", "hydro") if f in set(s)), None))
    unknown = []
    for duid, unit in units.iterrows():
        if fuel[duid] is None:
            # A load DUID charges its station's storage, so storage beats the station's majority fuel.
            fuel[duid] = (storage.get(unit.STATIONID) if unit.DISPATCHTYPE == "LOAD" else None) or station.get(unit.STATIONID)
        if fuel[duid] is None:
            fuel[duid] = "other"
            if not duid.startswith(NON_GENERATOR_PREFIXES):
                unknown.append(duid)
    assert set(fuel.values()) <= set(FUELS)
    return pd.Series(fuel), sorted(unknown)


def capacity(segments):
    detail = standing_table("DUDETAIL")
    detail["EFFECTIVEDATE"] = pd.to_datetime(detail.EFFECTIVEDATE, format="%Y/%m/%d %H:%M:%S")
    detail["VERSIONNO"] = pd.to_numeric(detail.VERSIONNO)
    detail["registered_mw"] = pd.to_numeric(detail.REGISTEREDCAPACITY)
    detail = detail.sort_values(["EFFECTIVEDATE", "VERSIONNO"]).drop_duplicates(["DUID", "EFFECTIVEDATE"], keep="last")
    left = segments[["DUID", "valid_from"]].reset_index().sort_values("valid_from")
    right = detail[["DUID", "EFFECTIVEDATE", "registered_mw"]].sort_values("EFFECTIVEDATE")
    back = pd.merge_asof(left, right, left_on="valid_from", right_on="EFFECTIVEDATE", by="DUID", direction="backward")
    fwd = pd.merge_asof(left, right, left_on="valid_from", right_on="EFFECTIVEDATE", by="DUID", direction="forward")
    return back.set_index("index").registered_mw.fillna(fwd.set_index("index").registered_mw)


def assign_portfolio(segments):
    seg = segments.copy()
    mapped = seg.PARTICIPANTID.map(PARTICIPANTS)
    seg["portfolio"] = mapped.map(lambda m: m[0] if isinstance(m, tuple) else "Other")
    seg["equity_owner"] = mapped.map(lambda m: m[1] if isinstance(m, tuple) else "")
    seg["source"] = mapped.map(lambda m: m[2] if isinstance(m, tuple) else SUMMARY_URL + " (registered participant)")
    for duids, portfolio, start, end, owner, source in ARRANGEMENTS:
        hit = seg.DUID.isin(duids)
        if start is not None:
            hit &= seg.valid_to > pd.Timestamp(start)
        if end is not None:
            hit &= seg.valid_from < pd.Timestamp(end)
        seg.loc[hit, ["portfolio", "equity_owner", "source"]] = [portfolio, owner, source]
    assert set(seg.portfolio) <= set(PORTFOLIOS)
    return seg


def collapse(seg):
    keys = [c for c in COLUMNS if c not in ("valid_from", "valid_to")]
    seg = seg.sort_values(["DUID", "valid_from"]).reset_index(drop=True)
    same = seg[keys].fillna(-1).eq(seg[keys].fillna(-1).shift()).all(axis=1) & seg.valid_from.eq(seg.valid_to.shift())
    run = (~same).cumsum()
    return seg.groupby(run).agg({**{k: "first" for k in keys}, "valid_from": "first", "valid_to": "last"})[COLUMNS]


def build_registry():
    seg = load_segments()
    fuels, unknown = fuel_map(seg)
    seg["fuel"] = seg.DUID.map(fuels)
    seg["registered_mw"] = capacity(seg)
    seg = assign_portfolio(seg).rename(columns={"STATIONID": "station", "DISPATCHTYPE": "dispatch_type",
                                                "PARTICIPANTID": "participant_id"})
    reg = collapse(seg)
    assert set(reg.region) <= set(REGIONS)
    return reg.reset_index(drop=True), unknown


RETAIL_PORTFOLIOS = ("AGL", "EnergyAustralia", "Origin", "Snowy Hydro", "Alinta")
AER_SCHEDULE2 = ("https://www.aer.gov.au/system/files/2026-11/"
                 "Schedule%202%20-%20Quarter%204%202025%20%E2%80%93%2026%20retail%20performance%20data.xlsx")
ESC_VEMD = "https://www.esc.vic.gov.au/sites/default/files/documents/VEMD_data_downloads_FY26Q4.xlsx"
# AER Schedule 2, Q4 2025-26 retail performance data (sha256 56bd65c0...), sheet 'ResElec Cust#s & Mkt Contr', annual
# residential electricity customer numbers at 30 June by jurisdiction. Tuples follow RETAIL_PORTFOLIOS, then the state
# total. Brands: AGL = AGL + Powerdirect; Snowy Hydro = Red Energy + Lumo Energy; Alinta = Alinta Energy.
NECF_RESIDENTIAL_CUSTOMERS = {
    "2021-22": {
        "NSW": (824_712, 847_014, 976_075, 289_594, 106_382, 3_364_026),
        "QLD": (408_311, 95_967, 583_848, 48_567, 204_312, 2_122_807),
        "SA": (311_210, 53_013, 228_585, 51_087, 47_216, 802_880),
        "TAS": (0, 0, 0, 0, 0, 253_417),
    },
    "2022-23": {
        "NSW": (809_019, 837_741, 944_580, 320_799, 102_961, 3_396_468),
        "QLD": (402_908, 94_495, 584_270, 49_785, 216_377, 2_147_212),
        "SA": (306_896, 53_740, 232_360, 54_046, 52_343, 808_803),
        "TAS": (0, 0, 0, 0, 0, 255_546),
    },
    "2023-24": {
        "NSW": (811_147, 815_910, 952_537, 402_208, 81_073, 3_465_002),
        "QLD": (392_779, 99_638, 592_627, 66_049, 192_984, 2_156_755),
        "SA": (305_354, 57_161, 239_130, 63_769, 41_478, 819_110),
        "TAS": (0, 0, 0, 0, 0, 256_996),
    },
    "2024-25": {
        "NSW": (804_866, 761_028, 977_660, 455_947, 70_498, 3_497_588),
        "QLD": (378_884, 90_188, 584_015, 79_896, 203_242, 2_187_658),
        "SA": (303_189, 53_792, 248_798, 68_615, 39_604, 829_277),
        "TAS": (0, 0, 0, 0, 0, 259_407),
    },
    "2025-26": {
        "NSW": (824_704, 714_742, 965_436, 506_303, 70_996, 3_529_135),
        "QLD": (397_585, 91_464, 584_660, 96_331, 206_793, 2_236_129),
        "SA": (306_946, 48_920, 249_403, 73_553, 33_479, 839_027),
        "TAS": (0, 0, 0, 0, 0, 261_448),
    },
}
# ESC Victorian energy market dashboard data, FY26 Q4 (sha256 af73d7a2...), sheet 'Retailer': Electricity, Residential,
# Q4, 'Market Share of Electricity Customers (%)'. Snowy Hydro = Red Energy + Lumo Energy.
VIC_RESIDENTIAL_SHARE_PCT = {
    "2021-22": (22.44, 15.05, 16.89, 13.89, 4.81),
    "2022-23": (23.28, 15.22, 17.31, 13.78, 4.56),
    "2023-24": (23.81, 15.41, 17.26, 12.97, 3.83),
    "2024-25": (23.22, 14.92, 17.88, 13.05, 4.26),
    "2025-26": (23.11, 14.21, 18.28, 12.94, 4.56),
}


def retail_shares():
    """Residential electricity customer share at 30 June, the proxy for each portfolio's small-customer book."""
    rows = []
    necf = "AER Schedule 2 residential electricity customers at 30 June / state total (proxy for small customers)"
    for period, regions in NECF_RESIDENTIAL_CUSTOMERS.items():
        for region, (*counts, total) in regions.items():
            rows += [dict(portfolio=p, region=region, period=period, small_customer_share=round(c / total, 4),
                          source_url=AER_SCHEDULE2, basis=necf) for p, c in zip(RETAIL_PORTFOLIOS, counts)]
    vic = "ESC residential electricity customer market share at Q4 (proxy for small customers)"
    for period, shares in VIC_RESIDENTIAL_SHARE_PCT.items():
        rows += [dict(portfolio=p, region="VIC", period=period, small_customer_share=round(s / 100, 4),
                      source_url=ESC_VEMD, basis=vic) for p, s in zip(RETAIL_PORTFOLIOS, shares)]
    return pd.DataFrame(rows)


def summarise(reg, unknown):
    snap = reg[(reg.valid_from <= "2024-01-01") & (reg.valid_to > "2024-01-01")]
    print(f"rows={len(reg)} duids={reg.DUID.nunique()}")
    print(reg.drop_duplicates("DUID").pivot_table(index="fuel", columns="region", values="DUID", aggfunc="count", fill_value=0))
    gen = snap[snap.dispatch_type.ne("LOAD")]
    print("Registered MW at 2024-01-01 (generating DUIDs):")
    print(gen.pivot_table(index=["portfolio", "region"], columns="fuel", values="registered_mw", aggfunc="sum", fill_value=0).round(0))
    print("Unknown fuel:", unknown)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m nemic.attribution registry")
    parser.parse_args(argv)
    reg, unknown = build_registry()
    reserve(5_000_000)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    reg.to_parquet(OUT, index=False)
    reg.assign(valid_from=reg.valid_from.dt.strftime("%Y-%m-%d %H:%M"), valid_to=reg.valid_to.dt.strftime("%Y-%m-%d %H:%M")).to_csv(CSV_OUT, index=False)
    retail = retail_shares()
    retail.to_csv(RETAIL_OUT, index=False)
    inputs = [p for p in SUMMARY_SOURCES if p.exists()] + [STANDING_ZIP.parent / STANDING_ZIP.name.format(t) for t in ("GENUNITS", "DUALLOC", "DUDETAIL")]
    write_json(OUT.with_suffix(".json"), dict(
        rows=len(reg), duids=int(reg.DUID.nunique()), unknown_fuel=unknown, retail_rows=len(retail),
        built_utc=datetime.now(timezone.utc).isoformat(),
        inputs=[dict(path=str(p.relative_to(ROOT)), sha256=sha(p), bytes=p.stat().st_size) for p in inputs]))
    summarise(reg, unknown)
    return reg
