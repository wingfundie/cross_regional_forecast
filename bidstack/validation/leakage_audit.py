"""Fail closed on unverified feature vintages. Naive times denote NEM time."""

from hashlib import sha256
import re
import pandas as pd
from bidstack.config import CONFIG_DIR
from bidstack.layer2.contracts import nem_time, nem_series

PRODUCTS = ("mt_pasa", "fuel", "lgc", "corporate", "mlf")


def audit_leakage(features, origin, *, required=(), raise_on_error=True):
    """Each consumed product needs <product>_issued_at and _received_at.
    Publication timestamps can replace issue times. Explicit lagged RRP
    also needs an observation timestamp before the delivery day.
    """
    end = nem_time(origin)
    errors = []
    if pd.isna(end):
        raise ValueError("missing origin")
    cols = {c.lower(): c for c in features}
    used = set(required)
    for name in cols:
        if name == "fuel":
            continue  # technology label, not a price vintage
        if "rrp" in name or "realised_spot" in name or "realized_spot" in name:
            if name == "rrp_observed_at":
                continue
            if (
                not re.fullmatch(r"rrp_lag_[1-9]\d*d", name)
                or not {"rrp_observed_at", "calendar_date"} <= cols.keys()
            ):
                errors.append("unverified or same-day RRP: " + name)
            else:
                obs = nem_series(features[cols["rrp_observed_at"]])
                delivery = nem_series(features[cols["calendar_date"]]).dt.normalize()
                if not ((obs < delivery) & (obs < end)).all():
                    errors.append("RRP lookahead")
        if name == "lgc_spot_interp":
            errors.append("interpolated LGC is diagnostic only")
        for product in PRODUCTS:
            if name.startswith(product) or (
                product == "mt_pasa" and name.startswith("mtpasa")
            ):
                used.add(product)
        if name.startswith(("gas_", "coal_", "hub_gas", "aud_usd")):
            used.add("fuel")
        if name.startswith(("filing", "disclosure")):
            used.add("corporate")
    for p in sorted(used):
        prefix = (
            "mtpasa"
            if p == "mt_pasa" and any(k.startswith("mtpasa_") for k in cols)
            else p
        )
        issues = [
            c for c in (prefix + "_issued_at", prefix + "_published_at") if c in cols
        ]
        if not issues:
            errors.append(p + " missing issue or publication time")
        for c in issues + [prefix + "_received_at"]:
            if c not in cols:
                errors.append(f"missing {c}")
            else:
                t = nem_series(features[cols[c]])
                if not (t < end).all():
                    errors.append(c + " missing or at/after origin")
        if issues and prefix + "_received_at" in cols:
            receipt = nem_series(features[cols[prefix + "_received_at"]])
            if any((receipt < nem_series(features[cols[c]])).any() for c in issues):
                errors.append(p + " received before issue")
    apc = (
        features.get("apc_flag", pd.Series(False, index=features.index))
        .fillna(False)
        .astype(bool)
    )
    suspended = (
        features.get("suspension_flag", pd.Series(False, index=features.index))
        .fillna(False)
        .astype(bool)
    )
    result = dict(
        passed=not errors,
        errors=errors,
        rows=len(features),
        apc_rows=int(apc.sum()),
        suspension_rows=int(suspended.sum()),
        unaffected_rows=int((~apc & ~suspended).sum()),
    )
    if errors and raise_on_error:
        raise ValueError(", ".join(errors))
    return result


def audit_corporate_ledger(path=CONFIG_DIR / "corporate_ledger.csv", source_bytes=None):
    """Validate provenance and optionally rehash supplied archives, keyed by URL."""
    x = pd.read_csv(path)
    required = {
        "AGL",
        "Origin",
        "EnergyAustralia",
        "Snowy Hydro",
        "Stanwell",
        "CS Energy",
        "Hydro Tasmania",
    }
    if set(x.portfolio) != required or not x.use.eq("scenario_only").all():
        raise ValueError("ledger scope")
    if (
        not x.source_sha256.str.fullmatch("[0-9a-f]{64}").all()
        or not x.source_url.str.startswith("https://").all()
    ):
        raise ValueError("missing source evidence")
    if not x.precision.isin(["day", "month"]).all():
        raise ValueError("unknown disclosure precision")
    release = pd.to_datetime(x.publication_date, format="mixed")
    month = x.precision.eq("month")
    release.loc[month] = release.loc[month] + pd.offsets.MonthEnd(0)
    if not (nem_series(x.available_from) > release).all():
        raise ValueError("invalid release")
    for row in x.itertuples():
        if row.hash_scope == "locator_utf8":
            data = row.locator.encode()
        elif row.hash_scope != "document_bytes":
            raise ValueError("unknown hash scope")
        elif source_bytes is None:
            continue
        else:
            data = source_bytes[row.source_url]
        if sha256(data).hexdigest() != row.source_sha256:
            raise ValueError("source hash mismatch")
    return x
