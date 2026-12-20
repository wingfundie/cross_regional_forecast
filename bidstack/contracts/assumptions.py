"""Strict v1 scenario contract. Keys are pillar.field, tier supplied separately."""

import hashlib
import json
from typing import Literal
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, AwareDatetime
from pydantic.dataclasses import dataclass
from bidstack.config import CONFIG_DIR

REFERENCE = CONFIG_DIR / "assumption_packs" / "2027_q1_summer_reference.json"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Weather(Strict):
    temperature_delta_c: float
    demand_factor: float = Field(gt=0)
    btm_pv_delta_mw: float
    btm_battery_net_discharge_delta_mw: float


class VRE(Strict):
    wind_cf_factor: float = Field(ge=0)
    solar_cf_factor: float = Field(ge=0)
    commissioning_mw: dict[str, float]


class Fuel(Strict):
    gas_aud_gj: float = Field(ge=0)
    coal_usd_t: float = Field(ge=0)
    aud_usd: float = Field(gt=0)
    lgc_aud_mwh: float = Field(ge=0)
    mlf_factor: float = Field(gt=0)


class Outages(Strict):
    mt_pasa_mw: dict[str, float]
    forced_outage_rate: float = Field(ge=0, lt=1)


class Network(Strict):
    lower_mw: dict[str, float]
    upper_mw: dict[str, float]


class Priors(Strict):
    hydro_storage_fraction: float = Field(ge=0, le=1)
    corporate_repricing_aud_mwh: dict[str, float]


class AssumptionPack(Strict):
    version: Literal["1.0"]
    quarter: str = Field(pattern=r"^[0-9]{4}Q[1-4]$")
    fallback_source: str = Field(min_length=1)
    weather: Weather
    vre: VRE
    fuel: Fuel
    outages: Outages
    network: Network
    priors: Priors

    def model_post_init(self, context):
        for values in (self.vre.commissioning_mw, self.outages.mt_pasa_mw):
            if any(v < 0 for v in values.values()):
                raise ValueError("negative capacity")
        for k in self.network.lower_mw.keys() & self.network.upper_mw.keys():
            if self.network.lower_mw[k] > self.network.upper_mw[k]:
                raise ValueError("crossed limits")


@dataclass(frozen=True, config=ConfigDict(extra="forbid", allow_inf_nan=False))
class Override:
    key: str
    value: float | dict[str, float]
    source: str = Field(min_length=1)
    issued_at: AwareDatetime | None = None
    received_at: AwareDatetime | None = None
    vintage: str | None = None
    quarter: str | None = None
    source_sha256: str | None = Field(default=None, pattern="^[0-9a-f]{64}$")


def digest(data):
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def load_pack(path=REFERENCE):
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError("duplicate assumption")
        return dict(pairs)

    return AssumptionPack.model_validate(
        json.loads(Path(path).read_text(), object_pairs_hook=unique)
    )


def resolve(pack: AssumptionPack, origin: datetime, *, issued=(), user=()):
    from pydantic import TypeAdapter

    if origin.utcoffset() is None:
        raise ValueError("aware origin required")
    data = pack.model_dump()
    audit = []
    for tier, entries in (("issued", issued), ("user", user)):
        seen = set()
        vintages = {}
        for item in sorted(entries, key=lambda x: x.key):
            if tier == "issued":
                if not (
                    item.issued_at
                    and item.received_at
                    and item.source_sha256
                    and item.vintage
                    and item.quarter == pack.quarter
                    and item.issued_at <= origin
                    and item.received_at <= origin
                ):
                    continue
                if vintages.setdefault(item.source, item.vintage) != item.vintage:
                    raise ValueError("mixed product vintages")
            if item.key in seen:
                raise ValueError("same-priority conflict")
            seen.add(item.key)
            pillar, field = item.key.split(".", 1)
            if not isinstance(data.get(pillar), dict) or field not in data[pillar]:
                raise ValueError(item.key)
            audit.append(
                dict(
                    tier=tier,
                    reference=getattr(getattr(pack, pillar), field),
                    replaced=data[pillar][field],
                    **TypeAdapter(Override).dump_python(item, mode="json")
                )
            )
            data[pillar][field] = item.value
        AssumptionPack.model_validate(data)
    manifest = dict(
        origin=origin.isoformat(),
        reference=pack.model_dump(),
        resolved=data,
        overrides=audit,
    )
    return dict(**manifest, sha256=digest(manifest))
