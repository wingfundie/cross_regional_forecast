"""Fixed study boundaries, source names and unified output contracts."""

from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "q4_2026_overnight"
TABLES = DATA / "tables"
TMP = DATA / "tmp"
MANIFEST = DATA / "provenance_manifest.json"
REPORTS = ROOT / "reports" / "q4_2026_overnight"
LOCAL_WEATHER = ROOT / "data/btm_battery/market/weather_late2026_30min.parquet"
MAX_BYTES = 2_500_000_000

TARGET_REGIONS = ("QLD1", "NSW1", "VIC1")
CONTEXT_REGIONS = ("SA1", "TAS1")
REGIONS = TARGET_REGIONS + CONTEXT_REGIONS
CITIES = {"QLD1": (-27.47, 153.03), "NSW1": (-33.87, 151.21), "VIC1": (-37.81, 144.96)}
NEM = timezone(timedelta(hours=10))
FIRST_NIGHT = date(2026, 10, 1)
LAST_NIGHT = date(2026, 12, 19)
OVERNIGHT_START = time(22, 5)
BUFFER_START = time(21, 5)
END = time(6)
INGEST_START = datetime.combine(FIRST_NIGHT, BUFFER_START)
INGEST_END = datetime.combine(LAST_NIGHT + timedelta(days=1), END)
INTERVALS_PER_NIGHT = 96

ARCHIVE = "https://nemweb.com.au/Data_Archive/Wholesale_Electricity/"
FEEDS = "https://nemweb.com.au/Reports/"
MMSDM = {
    "spd_ic_constraint": "SPDINTERCONNECTORCONSTRAINT",
    "gencon_data": "GENCONDATA",
    "dudetail_summary": "DUDETAILSUMMARY",
    "dispatch_price": "DISPATCHPRICE",
    "dispatch_regionsum": "DISPATCHREGIONSUM",
    "dispatch_interconnector": "DISPATCHINTERCONNECTORRES",
    "dispatch_constraint": "DISPATCHCONSTRAINT",
    "dispatch_load": "DISPATCHLOAD",
    "bid_day_offer": "BIDDAYOFFER_D",
    "bid_per_offer": "BIDPEROFFER_D",
}
DISPATCH_IS = (
    "dispatch_price",
    "dispatch_regionsum",
    "dispatch_interconnector",
    "dispatch_constraint",
)
SETTERS = "price_setter_oct_nov"
WEATHER = "weather_overnight"

BID_KEYS = "SETTLEMENTDATE DUID BIDTYPE DIRECTION BIDSETTLEMENTDATE OFFERDATE VERSIONNO"
FCAS = [
    side + service
    for side in ("RAISE", "LOWER")
    for service in ("1SEC", "6SEC", "60SEC", "5MIN", "REG")
]
COLUMNS = {
    "dispatch_price": "SETTLEMENTDATE REGIONID INTERVENTION RRP ROP".split()
    + [x + "RRP" for x in FCAS],
    "dispatch_regionsum": (
        "SETTLEMENTDATE REGIONID INTERVENTION TOTALDEMAND DEMAND_AND_NONSCHEDGEN INITIALSUPPLY "
        "CLEAREDSUPPLY DISPATCHABLEGENERATION DISPATCHABLELOAD SEMISCHEDULE_CLEAREDMW "
        "SEMISCHEDULE_COMPLIANCEMW EXCESSGENERATION NETINTERCHANGE BDU_CLEAREDMW_GEN "
        "BDU_CLEAREDMW_LOAD BDU_CLEAREDMW_STORAGE BDU_ENERGY_STORAGE BDU_INITIAL_ENERGY_STORAGE"
    ).split(),
    "dispatch_interconnector": (
        "SETTLEMENTDATE INTERCONNECTORID INTERVENTION METEREDMWFLOW MWFLOW MWLOSSES MARGINALVALUE "
        "EXPORTLIMIT IMPORTLIMIT EXPORTGENCONID IMPORTGENCONID FCASEXPORTLIMIT FCASIMPORTLIMIT"
    ).split(),
    "dispatch_constraint": (
        "SETTLEMENTDATE GENCONID INTERVENTION GENCONID_EFFECTIVEDATE GENCONID_VERSIONNO "
        "RHS LHS MARGINALVALUE VIOLATIONDEGREE"
    ).split(),
    "dispatch_load": (
        "SETTLEMENTDATE DUID INTERVENTION INITIALMW TOTALCLEARED RAMPDOWNRATE RAMPUPRATE "
        "AVAILABILITY MAXAVAIL SEMIDISPATCHCAP UIGF INITIAL_ENERGY_STORAGE ENERGY_STORAGE"
    ).split()
    + FCAS,
    "bid_day_offer": (BID_KEYS + " REBIDEXPLANATION ENTRYTYPE REBID_EVENT_TIME").split()
    + [f"PRICEBAND{i}" for i in range(1, 11)],
    "bid_per_offer": (
        BID_KEYS
        + " INTERVAL_DATETIME PERIODID MAXAVAIL ROCUP ROCDOWN ENTRYTYPE REBID_EVENT_TIME"
    ).split()
    + [f"BANDAVAIL{i}" for i in range(1, 11)],
    "dudetail_summary": (
        "START_DATE END_DATE END_DATE_RAW DUID REGIONID STATIONID FUEL_SOURCE DISPATCHTYPE "
        "TRANSMISSIONLOSSFACTOR DISTRIBUTIONLOSSFACTOR SECONDARY_TLF REGISTEREDCAPACITY MAXCAPACITY MIN_GEN"
    ).split(),
    "gencon_data": "EFFECTIVEDATE GENCONID VERSIONNO DESCRIPTION CONSTRAINTTYPE LIMITTYPE GENERICCONSTRAINTWEIGHT".split(),
    "spd_ic_constraint": "EFFECTIVEDATE GENCONID VERSIONNO INTERCONNECTORID FACTOR".split(),
    SETTERS: "PeriodID RegionID Market Price Unit BandNo BandPrice Increase RRNBandPrice BandCost DispatchedMarket".split(),
    WEATHER: "time region temp_c humidity_pct cloud_pct wind_100m product".split(),
}
TIME_COLUMN = {name: cols[0] for name, cols in COLUMNS.items()}
TIME_COLUMN["bid_per_offer"] = "INTERVAL_DATETIME"
