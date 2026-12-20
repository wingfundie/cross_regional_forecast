"""Stage 3 conventions. Clock boundaries are inclusive NEM interval ends."""

LOW_MEAN_MAX = 80.0
SUB_85_MAX = 85.0
SPOTLIGHT_DATES = ("2026-12-08", "2026-12-19")
HIGH_INTERVAL_PRICE = 100.0
HIGH_INTERVAL_SHARE_MIN = 0.75
HIGH_MEAN_MIN = 100.0
NEG_PRICE_MAX = 0.0
LGC_FLOOR_MAX = -10.0
SUB_BLOCKS = {
    "carryover_buffer": (2105, 2200),
    "late_evening": (2205, 2330),
    "deep_trough": (2335, 430),
    "early_ramp": (435, 600),
}
LINKS = {
    "NSW1-QLD1": ("qni", "NSW1", "QLD1"),
    "N-Q-MNSP1": ("directlink", "NSW1", "QLD1"),
    "VIC1-NSW1": ("vni", "VIC1", "NSW1"),
    "V-SA": ("heywood", "VIC1", "SA1"),
    "V-S-MNSP1": ("murraylink", "VIC1", "SA1"),
    "T-V-MNSP1": ("basslink", "TAS1", "VIC1"),
    "NSW1-SA1": ("energyconnect", "NSW1", "SA1"),
}
FUEL_GROUPS = {
    "coal": ("black_coal", "brown_coal"),
    "gas": ("gas_ccgt", "gas_ocgt", "gas_steam", "gas"),
    "hydro": ("hydro",),
    "bess": ("bess_bdu", "pumped_hydro"),
    "vre": ("wind", "utility_solar"),
}
TIME = "SETTLEMENTDATE"
KEY = ["region", TIME]
NIGHT = ["region", "night_date"]
PRICES = [f"PRICEBAND{i}" for i in range(1, 11)]
VOLUMES = [f"BANDAVAIL{i}" for i in range(1, 11)]
OFFICIAL = "aemo_nem_price_setter"
RECONSTRUCTED = "reconstructed_rrn_stack"
