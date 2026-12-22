"""Strict 1.0 scalar packs and 2.0 dated assumptions in fixed NEM time.

Use loads_pack for raw JSON and parse_pack for mappings. The 1.0 wire key
remains "version". A dated pack writes "schema_version" and inherits the
1.0 scalars, then adds optional lists and maps. Windows use [start, end)
on the delivery clock. Outages and fuel steps resolve at midnight. Weather
and signed network bounds resolve on half-hour boundaries. An unbounded
fuel quote lasts until the next quote. Gaps use the scalar assumption.
"""

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal

from pydantic import (
    AliasChoices,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    field_validator,
    model_validator,
)
from pydantic.dataclasses import dataclass
from bidstack.config import CONFIG_DIR
from bidstack.layer1.network_envelopes import LINKS

REFERENCE = CONFIG_DIR / "assumption_packs" / "2027_q1_summer_reference.json"
NEM = timezone(timedelta(hours=10))
Region = Literal["NSW1", "QLD1", "VIC1", "SA1", "TAS1"]
Identifier = Annotated[str, Field(min_length=1, pattern=r"^\S.*$")]
Nonnegative = Annotated[float, Field(ge=0)]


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

    @property
    def schema_version(self):
        return self.version

    def model_post_init(self, context):
        for values in (self.vre.commissioning_mw, self.outages.mt_pasa_mw):
            if any(v < 0 for v in values.values()):
                raise ValueError("negative capacity")
        for k in self.network.lower_mw.keys() & self.network.upper_mw.keys():
            if self.network.lower_mw[k] > self.network.upper_mw[k]:
                raise ValueError("crossed limits")


def nem_time(value, *, daily=False):
    """Date-only and zone-free labels are NEM. Never silently shift a delivery date."""
    t = datetime.fromisoformat(value)
    if t.tzinfo is None:
        t = t.replace(tzinfo=NEM)
    if (
        t.utcoffset() != timedelta(hours=10)
        or t.minute % 30
        or t.second
        or t.microsecond
    ):
        raise ValueError("expected a half-hour boundary in fixed NEM time (+10:00)")
    if daily and (t.hour or t.minute):
        raise ValueError("daily schedule boundaries must be midnight NEM")
    return t


def quarter_bounds(quarter):
    year, q = map(int, quarter.split("Q"))
    return (
        datetime(year, q * 3 - 2, 1, tzinfo=NEM),
        datetime(year + (q == 4), (q % 4) * 3 + 1, 1, tzinfo=NEM),
    )


class Window(Strict):
    start_nem: str
    end_exclusive_nem: str

    @model_validator(mode="after")
    def check_range(self):
        if nem_time(self.start_nem) >= nem_time(self.end_exclusive_nem):
            raise ValueError("empty or reversed NEM window")
        return self


class OutageWindow(Window):
    scope: Literal["duid", "station", "entity"]
    id: Identifier
    remaining_mw: Nonnegative

    @field_validator("scope", mode="before")
    @classmethod
    def canonical_scope(cls, value):
        if isinstance(value, str):
            v = value.lower()
            return {"unit": "duid", "model_entity": "entity"}.get(v, v)
        return value


class WeatherWindow(Window):
    region: Region
    temperature_delta_c: float = 0
    demand_factor: float = Field(
        default=1,
        gt=0,
        validation_alias=AliasChoices("demand_factor", "demand_multiplier"),
    )
    btm_pv_delta_mw: float = 0
    btm_battery_net_discharge_delta_mw: float = 0


class NetworkWindow(Window):
    start_nem: str = Field(validation_alias=AliasChoices("start_nem", "start"))
    end_exclusive_nem: str = Field(
        validation_alias=AliasChoices("end_exclusive_nem", "end")
    )
    link: Identifier
    lower_mw: float | None = None
    upper_mw: float | None = None
    loss: float | None = Field(default=None, ge=0, lt=1)
    enabled: bool = True

    @field_validator("link")
    @classmethod
    def canonical_link(cls, value):
        name = "EnergyConnect" if value == "NSW1-SA1" else value
        if name not in LINKS:
            raise ValueError(f"unknown link {value}")
        return name

    @model_validator(mode="after")
    def check_limits(self):
        if (
            self.lower_mw is not None
            and self.upper_mw is not None
            and self.lower_mw > self.upper_mw
        ):
            raise ValueError("crossed limits")
        if (
            self.enabled
            and self.link == "EnergyConnect"
            and None in (self.lower_mw, self.upper_mw, self.loss)
        ):
            raise ValueError("EnergyConnect activation requires both bounds and loss")
        if self.enabled and all(
            v is None for v in (self.lower_mw, self.upper_mw, self.loss)
        ):
            raise ValueError("empty network change")
        return self


class CurvePoint(Strict):
    start_nem: str = Field(
        validation_alias=AliasChoices("start_nem", "date", "effective_nem")
    )
    end_exclusive_nem: str | None = Field(default=None, min_length=1)


class FXPoint(CurvePoint):
    value: float = Field(
        gt=0, validation_alias=AliasChoices("value", "aud_usd", "usd_per_aud")
    )


class CoalPoint(CurvePoint):
    value: Nonnegative = Field(validation_alias=AliasChoices("value", "coal_usd_t"))


class LGCPoint(CurvePoint):
    value: Nonnegative = Field(validation_alias=AliasChoices("value", "lgc_aud_mwh"))


class FleetEvent(Strict):
    id: Identifier | None = Field(
        default=None, validation_alias=AliasChoices("id", "duid", "DUID")
    )
    entity: Identifier
    region: Region
    known_at: str
    commission_date: str | None = Field(default=None, min_length=1)
    retirement_exclusive: str | None = Field(default=None, min_length=1)
    registered_mw: Nonnegative | None = None
    ramp_days: int = Field(default=0, ge=0)
    duration_h: float | None = Field(default=None, gt=0)
    fuel: (
        Literal[
            "battery",
            "solar",
            "wind",
            "gas",
            "hydro",
            "black_coal",
            "brown_coal",
            "liquid",
        ]
        | None
    ) = None
    station: Identifier | None = None
    reporting_bucket: Identifier | None = None
    source: Identifier | None = None

    @property
    def unit_id(self):
        return self.id or self.entity

    @property
    def known_time(self):
        t = datetime.fromisoformat(self.known_at)
        if t.tzinfo is None:
            if len(self.known_at) != 10:
                raise ValueError("known_at must be a date or offset-aware timestamp")
            t = t.replace(tzinfo=NEM)
        return t

    @model_validator(mode="after")
    def check_event(self):
        if not self.commission_date and not self.retirement_exclusive:
            raise ValueError("fleet event requires a commission or retirement date")
        if self.commission_date:
            start = nem_time(self.commission_date, daily=True)
            if self.registered_mw is None or self.registered_mw <= 0:
                raise ValueError("commissioning requires positive registered_mw")
        elif self.ramp_days:
            raise ValueError("ramp requires commission_date")
        if self.retirement_exclusive:
            stop = nem_time(self.retirement_exclusive, daily=True)
            if self.commission_date and start >= stop:
                raise ValueError("retirement must follow commission")
        return self


class WeatherV2(Weather):
    windows: list[WeatherWindow] = Field(default_factory=list)


class OutagesV2(Outages):
    windows: list[OutageWindow] = Field(default_factory=list)


class NetworkV2(Network):
    windows: list[NetworkWindow] = Field(default_factory=list)


class FuelV2(Fuel):
    gas_by_region_aud_gj: dict[Region, Nonnegative] = Field(default_factory=dict)
    fx_curve: list[FXPoint] = Field(default_factory=list)
    coal_curve: list[CoalPoint] = Field(default_factory=list)
    lgc_curve: list[LGCPoint] = Field(default_factory=list)


class FleetSchedule(Strict):
    events: list[FleetEvent] = Field(default_factory=list)


class AssumptionPackV2(AssumptionPack):
    """Dated override lists must be disjoint for each scope, region or link.

    Fleet membership and inherited network sides require a roster or sampled
    envelope and are checked again by Draws at resolution time.
    """

    # The shipped 1.0 pack serializes "version". New packs use "schema_version".
    model_config = ConfigDict(serialize_by_alias=True)
    version: Literal["2.0"] = Field(serialization_alias="schema_version")
    weather: WeatherV2
    fuel: FuelV2
    outages: OutagesV2
    network: NetworkV2
    fleet: FleetSchedule = Field(default_factory=FleetSchedule)

    @model_validator(mode="before")
    @classmethod
    def accept_serialized_version(cls, data):
        if isinstance(data, dict) and "schema_version" in data:
            data = data.copy()
            if "version" in data and data["schema_version"] != data["version"]:
                raise ValueError("conflicting version discriminators")
            data["version"] = data.pop("schema_version")
        return data

    @model_validator(mode="after")
    def validate_schedule(self):
        start, stop = quarter_bounds(self.quarter)
        if (self.network.lower_mw.keys() | self.network.upper_mw.keys()) - set(
            LINKS[:6]
        ):
            raise ValueError(
                "unknown static link or missing dated EnergyConnect envelope"
            )
        last = {}
        for kind, rows, identity in (
            ("outages", self.outages.windows, lambda w: (w.scope, w.id)),
            ("weather", self.weather.windows, lambda w: w.region),
            ("network", self.network.windows, lambda w: w.link),
        ):
            for w in sorted(rows, key=lambda x: nem_time(x.start_nem)):
                a = nem_time(w.start_nem, daily=kind == "outages")
                b = nem_time(w.end_exclusive_nem, daily=kind == "outages")
                key = (kind, identity(w))
                if b <= start or a >= stop:
                    raise ValueError(f"{kind} window outside quarter")
                if key in last and a < last[key]:
                    raise ValueError(f"same-priority conflict in {kind} windows")
                last[key] = b
        for curve in (self.fuel.fx_curve, self.fuel.coal_curve, self.fuel.lgc_curve):
            previous = None
            for point in sorted(curve, key=lambda x: nem_time(x.start_nem)):
                a = nem_time(point.start_nem, daily=True)
                b = (
                    nem_time(point.end_exclusive_nem, daily=True)
                    if point.end_exclusive_nem
                    else None
                )
                if a >= stop or (b and (a >= b or b <= start)):
                    raise ValueError("invalid or out-of-quarter fuel curve")
                if previous and (a == previous[0] or (previous[1] and a < previous[1])):
                    raise ValueError("same-priority conflict in fuel curve")
                previous = a, b
        seen = set()
        for ev in self.fleet.events:
            if ev.unit_id in seen:
                raise ValueError("same-priority conflict in fleet events")
            if ev.known_time > start:
                raise ValueError("fleet event unknown at quarter start")
            seen.add(ev.unit_id)
        return self


PACK = TypeAdapter(
    Annotated[AssumptionPack | AssumptionPackV2, Field(discriminator="version")]
)


def parse_pack(data):
    """Discriminate before validating. Do not turn unknown v2 keys into v1 defaults."""
    if isinstance(data, AssumptionPack):
        data = data.model_dump()
    if not isinstance(data, dict):
        raise ValueError("expected a JSON assumption object")
    data = data.copy()
    if "schema_version" in data:
        schema = data.pop("schema_version")
        if "version" in data and data["version"] != schema:
            raise ValueError("conflicting version discriminators")
        data["version"] = schema
    return PACK.validate_python(data)


def as_v2(pack):
    data = parse_pack(pack).model_dump()
    data.pop("version", None)
    return parse_pack(dict(data, schema_version="2.0"))


@dataclass(
    frozen=True, config=ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
)
class Override:
    key: str
    value: float | dict[str, float] | list[dict]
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


def loads_unique(raw):
    """Parse exactly once, rejecting duplicate keys at every nesting level."""

    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError("duplicate assumption")
        return dict(pairs)

    return json.loads(raw, object_pairs_hook=unique)


def loads_pack(raw):
    return parse_pack(loads_unique(raw))


def load_pack(path=REFERENCE):
    return loads_pack(Path(path).read_bytes())


def resolve(pack: AssumptionPack, origin: datetime, *, issued=(), user=()):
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
                    reference=pack.model_dump()[pillar][field],
                    replaced=data[pillar][field],
                    **TypeAdapter(Override).dump_python(item, mode="json"),
                )
            )
            data[pillar][field] = item.value
        resolved = parse_pack(data)
        if isinstance(resolved, AssumptionPackV2) and any(
            event.known_time > origin for event in resolved.fleet.events
        ):
            raise ValueError("fleet event unknown at origin")
        data = resolved.model_dump()
    manifest = dict(
        origin=origin.isoformat(),
        reference=pack.model_dump(),
        resolved=data,
        overrides=audit,
    )
    return dict(**manifest, sha256=digest(manifest))
