"""Stage 1 source and coverage contracts. All request boundaries are inclusive UTC."""
from datetime import date, timedelta, timezone
from math import cos, radians
from typing import NamedTuple

from nemic.common import DATA

HOME = DATA / "weather_precip_flex"
CACHE = HOME / "cache"
OUT = HOME / "processed"
AEST = timezone(timedelta(hours=10))
START, COMMON, END = date(2021, 3, 25), date(2024, 3, 13), date(2026, 12, 15)
DAY = timedelta(days=1)
PREVIOUS = "https://previous-runs-api.open-meteo.com/v1/forecast"
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
IEM = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
SOI = "https://www.bom.gov.au/clim_data/IDCKGSH000/soi_monthly.txt"
AAO = "https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.aao.cdas.z700.19790101_current.csv"


class Site(NamedTuple):
    lat: float
    lon: float
    state: str
    region: str
    role: str
    metar: str | None = None


CORE = {
    "Sydney": Site(-33.87, 151.21, "NSW", "NSW1", "coastal", "YSSY"),
    "Bankstown": Site(-33.92, 150.99, "NSW", "NSW1", "inland"),
    "Brisbane": Site(-27.47, 153.03, "QLD", "QLD1", "coastal", "YBBN"),
    "Amberley": Site(-27.63, 152.71, "QLD", "QLD1", "inland", "YAMB"),
    "Melbourne": Site(-37.81, 144.96, "VIC", "VIC1", "coastal", "YMML"),
    "Laverton": Site(-37.86, 144.75, "VIC", "VIC1", "inland"),
}
METROS = {k: v for k, v in CORE.items() if v.role == "coastal"}
STATIONS = {v.metar: k for k, v in CORE.items() if v.metar}
RING = {}
for city, site in METROS.items():
    dy = 120 / 111.32
    dx = dy / cos(radians(site.lat))
    for direction, y, x in (("N", dy, 0), ("E", 0, dx), ("S", -dy, 0), ("W", 0, -dx)):
        RING[f"{city}_{direction}"] = Site(site.lat+y, site.lon+x, site.state, site.region, direction)

VARS = ("temperature_2m", "precipitation", "cloud_cover", "shortwave_radiation",
        "dew_point_2m", "wind_speed_10m", "wind_direction_10m")
ERA = VARS + ("surface_pressure", "relative_humidity_2m", "total_column_integrated_water_vapour")
GFS = "gfs_seamless"


def leads(fields, days=(0, 1, 2, 3, 5)):
    return tuple(f"{field}_previous_day{n}" if n else field for n in days for field in fields)


class Product(NamedTuple):
    name: str
    model: str
    sites: dict
    fields: tuple
    start: date = COMMON
    end: date = END
    days: int = 90


PRODUCTS = (
    Product("core", GFS, CORE, leads(VARS) + leads(("cape",), (1, 2, 3))),
    Product("core", "ecmwf_ifs025", CORE, leads(VARS)),
    Product("core", "icon_seamless", METROS, leads(VARS[:3])),
    Product("doorstep", GFS, RING, leads(VARS[1:3], (1, 2, 3))),
    Product("early", GFS, CORE, leads(VARS[:1]), START, COMMON-DAY, 180),
    Product("era5", "era5", CORE, ERA, START, END, 180),
)
