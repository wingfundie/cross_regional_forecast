# NEM Quarterly Bid Stack Forecasting Engine · Operator runbook

Use the standalone `bidstack` package to compare dispatch-effective offers by station, pool, reporting bucket and NEM region. Start with **A** for interactive comparisons, **B** for a saved scenario or **C** for batch analysis. All commands below use **Windows PowerShell 5.1 from the repository root**, in the same session unless indicated.

[Quick start](#1-quick-start-three-ways-to-run) · [Assumptions and station IDs](#2-complete-assumption-lever-reference-all-six-pillars) · [Scenario recipes](#3-five-copy-paste-scenario-recipes) · [Exports and replay](#4-export-filter-and-replay-forecasts) · [CLI and refresh](#5-full-cli-command-reference-and-refresh-workflow) · [Guardrails](#6-operational-guardrails-and-interpretation)

**Before running**, use the prepared Stage A Python environment and local data. This check loads the hash-verified research bundle and lists the selected regional routes. Check the mount audit for missing inputs. The audit covers more datasets than a forward run needs.

```powershell
python -m bidstack audit-mounts
python -c "from bidstack.layer3.trained import StageAPredictor; p = StageAPredictor(90); print(p.model_id, p.routes)"
```

Forward runs need the files in [configs/bidstack](../configs/bidstack/), [stage_a_freeze.json](../execution/bidstack_v1/stage_a_freeze.json), its matching local `data/bidstack_v1/models/<sha256>.joblib`, `data/bidstack_v1/weather_vre_15yr.parquet` and the three network inputs under `data/` (`valuation_v2/panel/interconnectors.parquet`, `nos_binding_v1/capacity_30min.parquet`, `nos_regime_v1/family_leading_30min.parquet`). A source checkout alone is insufficient. Use only trusted bundles. The repository requirements may need additional packages such as Pydantic 2, holidays, Numba, highspy and stream-unzip. If a checksum fails, restore the matching files before rerunning.

## 1. Quick start (three ways to run)

### Option A — Interactive local workbench

```powershell
python -m bidstack serve --pack 'configs\bidstack\assumption_packs\2027_q1_summer_reference.json' --seed 42 --paths 200 --lead 90 --port 8070
```

1. Wait for the terminal to print [http://127.0.0.1:8070](http://127.0.0.1:8070). The server computes the first run before announcing the URL. Use that exact loopback host. Keep the terminal open and stop it with **Ctrl+C**.
2. In **Assumptions → Change assumptions**, expand **Weather and demand**, set **temperature delta c** to `3`, then in **Outages** enter `{"ER01":0}` for **mt pasa mw**. Keep unchanged map fields as `{}`. The other sections are **Renewables**, **Fuel, FX and certificates**, **Network limits** and **Hydro and portfolios**.
3. Click **Rerun 200 paths** once. After reload, check the amber changes against **Frozen reference**. The comparison uses the shipped reference for the selected quarter, even when the server starts with a custom pack. Edits persist in the current scenario. Reset previous changes before a separate experiment. Restart with different launch flags to change quarter via pack, lead, path count or seed.
4. Under **Offer depth**, set **Region**, **Quarter path** (Representative or P90 stress), **Period in NEM time** (five blocks or Tightest half-hour) and **Risk price** (A$100, 150 or 300/MWh). Expand the bucket table for all ten knots. **Stations** has separate portfolio, fuel, station region and station filters. **Renewables** shows wind and solar regime shares. Click a **Tight days** calendar cell for its minimum coupled margin and interval end.
5. In **Drivers**, toggle **Mean coupled tight days** and **Mean evening depth · MW**. The waterfall follows region and risk price and compares paired ensembles. The path and period selectors control other plots.
6. Under **Evidence**, set **Path number** (0–199), **Time grid**, **Hierarchy** and **File** (`csv` or `parquet`), then click **Download path**. Downloads cover a single path at one level. Save **Risk CSV**, **Run JSON**, **Chart data JSON** and **Offline workbook** as needed. Download before the next rerun. A stale run link can return HTTP 409. Keep the local manifest and checksum for replay.

### Option B — Copy and edit a JSON pack, then run the CLI

**B1. Create a working copy.** This replaces only `operator\hot.json` on repeat. The sample removes ER01 for the quarter and raises temperature throughout the NEM. Change the assignments or edit the copy directly. These examples use ASCII to avoid PowerShell 5.1's UTF-8 BOM. Keep source text ASCII when using this writer.

```powershell
$work = Join-Path $PWD 'data\bidstack_v1\operator'
New-Item -ItemType Directory -Force -Path $work | Out-Null
$pack = Join-Path $work 'hot.json'
Copy-Item -LiteralPath 'configs\bidstack\assumption_packs\2027_q1_summer_reference.json' -Destination $pack
$case = Get-Content -LiteralPath $pack -Raw | ConvertFrom-Json
$case.weather.temperature_delta_c = 3
$case.outages.mt_pasa_mw = @{ ER01 = 0 }
$case | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $pack -Encoding Ascii
```

**B2. Validate, run and export.** Reuse this block with any recipe's `$pack`. For a quick check reduce `--paths` to 4. The validation step checks the schema. The engine also checks identifiers and inherited bounds.

```powershell
python -c "import sys; from bidstack.contracts.assumptions import load_pack; print(load_pack(sys.argv[1]).quarter)" $pack
if ($LASTEXITCODE -ne 0) { throw 'Invalid pack' }
$log = python -m bidstack run-forecast --pack $pack --seed 42 --paths 200 --lead 90
if ($LASTEXITCODE -ne 0) { throw 'Forecast failed' }
$log
$manifest = ($log | Where-Object { $_ -like 'Reference *' } | Select-Object -Last 1) -replace '^Reference ', ''
if (-not (Test-Path -LiteralPath $manifest)) { throw 'Missing manifest' }
$html = Join-Path (Split-Path -Parent $manifest) 'workbook.html'
python -m bidstack export-html --manifest $manifest --output $html
if ($LASTEXITCODE -ne 0) { throw 'Workbook export failed' }
Invoke-Item -LiteralPath $html
```

The terminal prints `Reference <path>` for the input pack, including a custom case. Each run lives in `data/bidstack_v1/runs/<sha256>/` with `manifest.json` and `manifest.sha256`. The command puts `workbook.html` beside them and opens it in the default application. The offline file contains the curves, risk CSV, manifest and chart data. Live edits and full path downloads require the server or Python.

**Avoid accidental report replacement.** A trained T−90 run with a pack equal in content to the shipped reference also runs the built-in stress (ER01 off, +3 °C, LGC 25), rewrites the Phase 5 summary, Stage A results Markdown and default workbook. Renaming the input file alone does not prevent this. A changed pack, T−1 or `--illustrative` takes the single-run branch. Without `--manifest`, `export-html` reads the stress path from `execution/bidstack_v1/phase5_forward_summary.json`. Without `--output`, it writes `reports/bidstack_v1/2027_q1_forward_bidstack_workbench.html`. Always supply both for custom runs.

### Option C — Python scripting API

Paste this entire block into PowerShell. It runs four paths with the promoted research predictor, resolves explicit overrides, saves the override audit and both attribution measures, then writes one block CSV per flagship station under the printed manifest's sibling `api\` directory. Change `n_paths` to 200 for the full comparison.

```powershell
@'
from datetime import datetime
from bidstack.contracts.assumptions import Override, load_pack, resolve
from bidstack.layer3.engine import QuarterlyForecastEngine, guarded_write, encode
from bidstack.layer3.trained import StageAPredictor
from bidstack.layer3.shapley import exact_shapley
from bidstack.layer3.exporter import export_frames, serialize

ref = load_pack()
audit = resolve(ref, datetime.fromisoformat("2026-10-03T00:00:00+10:00"), user=[
    Override("outages.mt_pasa_mw", {"ER01": 0.0}, source="operator"),
    Override("weather.temperature_delta_c", 3.0, source="operator"),
])
case = audit["resolved"]
settings = dict(seed=42, n_paths=4, predictor=StageAPredictor(lead=90))
manifest = QuarterlyForecastEngine().run(case, **settings)
bridge = exact_shapley(ref, case, **settings)
assert bridge["subset_count"] == 32
out = manifest.parent / "api"
guarded_write(out / "resolution.json", encode(audit))
guarded_write(out / "shapley.json", encode(bridge))
df = export_frames(manifest, resolution="block", path_id=0,
                   predictor=settings["predictor"])["entity"]
for name, rows in df[df.cohort_tier == "flagship"].groupby("station"):
    guarded_write(out / (name + ".csv"), serialize(rows, "csv"))
print(manifest)
print(bridge["tight_days"]["delta"][2][0], "NSW1 days at A$300/MWh")
'@ | python -
```

For another quarter, load a matching baseline pack for `ref` and use its correct as-of timestamp. Use the same predictor, seed and number of paths for both sides. The built-in HTML always compares to the shipped defaults with the run quarter substituted. To compare two custom packs use `exact_shapley` directly.

## 2. Complete assumption lever reference (all six pillars)

[The reference pack](../configs/bidstack/assumption_packs/2027_q1_summer_reference.json) supplies every default below. [The contract](../bidstack/contracts/assumptions.py) requires **all** fields. Use JSON numbers without units, currency symbols or percent signs. Maps are JSON objects from case-sensitive strings to finite numbers. Empty maps inherit the model baseline. The fields are constant across the quarter. Scalar weather, demand, VRE and gas changes apply across regions.

| JSON path | Type and reference value | Role |
|---|---|---|
| `version` | string `"1.0"` | Only accepted schema version |
| `quarter` | string `"2027Q1"` | Calendar year and quarter, `YYYYQ1` through `YYYYQ4`. Use delivery dates after fitted history. Select the lead separately. |
| `fallback_source` | nonempty string | Default text below. Record provenance here. No numeric effect. |

> Illustrative seasonal scenario only. Neutral weather and CF adjustments, indicative fuel and outage priors. Empty maps inherit dated fleet and empirical envelopes.

**How a change propagates.** Layer 1 samples common weather and demand, constructs requirement, availability and transfer envelopes. Layer 2 forecasts offer curves and lifts them to hours and evening half-hours. Layer 2.5 tests the resulting depth against requirement with and without transfers. A change in requirement can move tight-day counts even if offered MW stays flat.

The [Stage A routes](../reports/bidstack_v1/STAGE_A_RESULTS_SUMMARY.md) use seasonal **B1** as the base. **C1** adds structural repricing and a fitted correction for QLD1 flagships at both leads, plus structural repricing for pooled TAS1 hydro at T−1. B1 projects VRE certificate regimes but has no direct gas, coal or storage repricing. C1's fitted flagship features also include net load, gas, converted coal, LGC, storage and available MW. A valid input need not move every curve. Check `routes` and `predictor` in your own manifest.

### 2.1 Seasonal weather and demand

| JSON path | Type, units and default | Effect |
|---|---|---|
| `weather.temperature_delta_c` | number, °C, `0` | L1 shifts temperatures. Demand responds by 1.8% per degree change in distance from 20 °C, floored at zero. Daily capacity falls 1% per degree of adjusted regional maximum above 38 °C, down to zero. |
| `weather.demand_factor` | number > 0, multiplier, `1` | L1 scales sampled demand before behind-the-meter (BTM) adjustments. Use `1.03` for +3%. |
| `weather.btm_pv_delta_mw` | signed number, MW per region, `0` | L1 subtracts extra rooftop PV using a daytime sine profile. Negative values remove PV. |
| `weather.btm_battery_net_discharge_delta_mw` | signed number, MW per region, `0` | L1 subtracts a flat net discharge at all hours. Negative values add charging demand. |

### 2.2 Seasonal VRE and commissioning

| JSON path | Type, units and default | Effect |
|---|---|---|
| `vre.wind_cf_factor` | number ≥ 0, multiplier, `1` | L1 multiplies sampled wind capacity factors and clips to [0, 1]. L2 scales wind MW. |
| `vre.solar_cf_factor` | number ≥ 0, multiplier, `1` | Same for utility solar. Rooftop PV has its own demand adjustment. |
| `vre.commissioning_mw` | map, MW ≥ 0, `{}` | L1 adds capacity pro rata within an existing VRE model entity before outage caps. No commissioning date or new DUID. |

For example, set the commissioning field to `{"NSW1__POOL_solar":250}`. Wind keys are `NSW1__POOL_wind`, `QLD1__POOL_wind`, `VIC1__POOL_wind`, `SA1__POOL_wind` and `TAS1__POOL_wind`. Solar uses the same first four regions with `__POOL_solar`. The frozen roster has no TAS1 solar pool.

### 2.3 Forward fuel, LGC and marginal loss factors

| JSON path | Type, units and default | Effect |
|---|---|---|
| `fuel.gas_aud_gj` | number ≥ 0, A$/GJ, `12` | One hub gas assumption. C1 uses gas cost shifts with heat-rate proxies and a fitted response. No hub map. |
| `fuel.coal_usd_t` | number ≥ 0, US$/t, `110` | Newcastle coal proxy. Converted cost feeds C1. Structural coal sensitivity depends on station exposure and routing. The frozen QLD coal pools use B1. |
| `fuel.aud_usd` | number > 0, US$ per A$, `0.65` | L2 calculates A$/t as `coal_usd_t / aud_usd`. |
| `fuel.lgc_aud_mwh` | number ≥ 0, A$/MWh, `10` | L2 projects measured VRE regime shares around the certificate price. Inspect negative and zero knots, especially in solar hours. |
| `fuel.mlf_factor` | number > 0, multiplier, `1` | L2 interpolates the repriced curve at each RRN knot times this factor. A global sensitivity only. Historical labels use dated loss factors. No MLF vintage selector. |

### 2.4 Outages and fleet availability

| JSON path | Type, units and default | Effect |
|---|---|---|
| `outages.mt_pasa_mw` | map, remaining MW ≥ 0, `{}` | L1 caps a DUID, station or model entity. A group cap scales its units pro rata when binding. It cannot raise capacity. |
| `outages.forced_outage_rate` | number, fraction [0, 1), `0.04` | Absolute unit forced-outage rate. To stress the default by 1.5× use `0.06`. A separate 1% station-common process remains. The simulator rejects rates where `0.3 × rate / (1 − rate) > 1`. |

Set the cap map to `{"ER01":0}` for one unit or `{"ERARING":1440}` for a 1,440 MW station ceiling. Caps apply in sorted key order before forced outages and heat derating. Avoid overlapping station and unit caps unless that ordering is intentional. No MT PASA feed is fetched by the forward CLI.

**Flagship lookup.** These are exact entries from [station_roster.csv](../configs/bidstack/station_roster.csv). Use the station or any single DUID as a cap key. The forward engine selects rows with `active_in_stage_a` true and the maximum `valid_to` in the full roster.

| Portfolio | Region | Station | DUIDs |
|---|---|---|---|
| AGL | NSW1 | BAYSW | BW01, BW02, BW03, BW04 |
| AGL | VIC1 | LOYYANGA | LYA1, LYA2, LYA3, LYA4 |
| AGL | SA1 | TORRIS | TORRB1, TORRB2, TORRB3, TORRB4 |
| Alinta | VIC1 | LOYYB | LOYYB1, LOYYB2 |
| Alinta | QLD1 | BRAEMARA | BRAEMAR1, BRAEMAR2, BRAEMAR3 |
| Snowy Hydro | NSW1 | SNOWY1 | TUMUT3 |
| Snowy Hydro | NSW1 | COLONGRA | CG1, CG2, CG3, CG4 |
| Snowy Hydro | VIC1 | MURRAY | MURRAY |
| EnergyAustralia | NSW1 | MP | MP1, MP2 |
| EnergyAustralia | NSW1 | TALLAWAR | TALWA1, TALWB1 |
| EnergyAustralia | VIC1 | YALLOURN | YWPS1, YWPS2, YWPS3, YWPS4 |
| Origin | NSW1 | ERARING | ER01, ER02, ER03, ER04 |
| Origin | QLD1 | DDPS1 | DDPS1 |
| Origin | VIC1 | MORTLK | MORTLK11, MORTLK12 |
| Other (gas) | QLD1 | B2PS | BRAEMAR5, BRAEMAR6, BRAEMAR7 |
| Other (gas) | QLD1 | SWANBANK | SWAN_E |
| Other (gas) | QLD1 | YABULU | YABULU, YABULU2 |
| Other (gas) | NSW1 | SITHE | SITHE01 |
| Other (gas) | SA1 | NPPPPS | PPCCGT |
| Other (gas) | TAS1 | TVCCPS | TVCC201 |

### 2.5 Interconnector limits and network outage scenarios (NOS)

| JSON path | Type, units and default | Effect |
|---|---|---|
| `network.lower_mw` | signed map, MW, `{}` | Replaces each selected lower flow bound for every month and period. Typically negative for reverse flow. |
| `network.upper_mw` | signed map, MW, `{}` | Replaces the upper bound. Typically positive for forward flow. |

Both bounds feed Layer 2.5. They change transfer feasibility without changing the underlying offers. Each value is an **absolute bound**. Unspecified sides inherit the empirical month and evening/non-evening envelope. A positive lower or negative upper bound can force flow. Check lower ≤ upper, including against inherited values. There is no dated NOS schedule in the pack.

| Exact link name | Positive flow | Reverse flow | Forward pack support |
|---|---|---|---|
| `QNI` | NSW1 → QLD1 | QLD1 → NSW1 | Yes |
| `Directlink` | NSW1 → QLD1 | QLD1 → NSW1 | Yes |
| `VNI` | VIC1 → NSW1 | NSW1 → VIC1 | Yes |
| `Heywood` | VIC1 → SA1 | SA1 → VIC1 | Yes |
| `Murraylink` | VIC1 → SA1 | SA1 → VIC1 | Yes |
| `Basslink` | TAS1 → VIC1 | VIC1 → TAS1 | Yes |
| `EnergyConnect` | NSW1 → SA1 | SA1 → NSW1 | **No**. The lower-level envelope supports an optional seventh edge with explicit bounds and loss. The forward engine builds six edges and rejects this key at runtime. |

### 2.6 Hydro and portfolio positioning priors

| JSON path | Type, units and default | Effect |
|---|---|---|
| `priors.hydro_storage_fraction` | number, fraction [0, 1], `0.5` | L2 passes `100 × fraction − 35` as a storage proxy. The TAS1 hydro C1 route at T−1 uses it to reprice water. |
| `priors.corporate_repricing_aud_mwh` | signed map, A$/MWh, `{}` | L2 shifts offer tranches before MLF interpolation. Positive moves prices higher. Lookup uses model entity, then station, then resolved portfolio. Only one shift wins per entity. |

For example, `{"Origin":8,"NSW1__ERARING":15}` gives Eraring +15 and other matching Origin entities +8. These are price shifts. There is no Snowy inflow series, gentailer-specific fuel curve or hedge field. Pooled entities inherit metadata from their first sorted unit, so check the affected entities before making ownership claims.

### Override precedence and rejection rules

**Explicit user override > eligible issued product > declared seasonal fallback.** In Option C, `resolve` takes a timezone-aware origin and optional `issued=` and `user=` sequences of `Override`. The CLI and workbench take a complete pack directly. They do not fetch products or invoke this resolver. Keep the resolution audit separately.

- Each entry needs a `key` of the form `pillar.field`, a numeric or whole-map `value` and a nonempty `source`. Maps replace the entire field. Combine multiple DUIDs into one map. Metadata fields cannot be overridden through this API.
- Issued entries also need aware `issued_at` and `received_at` both at or before origin, a matching `quarter`, nonempty `vintage` and `source_sha256` (64 lowercase hexadecimal characters). Missing or late entries are skipped. Verify source bytes separately. Mixed eligible vintages for the same source raise an error.
- Two eligible entries for the same key within one tier conflict. A user entry may supersede an eligible issued entry. Each tier is validated before continuing. `load_pack` rejects duplicate JSON keys. Unknown fields, nonfinite numbers, invalid capacities and crossed explicit bounds fail validation. Names inside maps are checked during simulation.

## 3. Five copy-paste scenario recipes

Run this helper **once**. Each recipe creates a complete, independently validated JSON file under `data/bidstack_v1/operator`. Repeating a recipe replaces its named copy. Each has its own provenance label, including the LGC 10 control. Run **B2** after a recipe to forecast the selected `$pack`. Keep seed, lead, path count and numeric path ID aligned when comparing cases.

```powershell
function New-BidStackPack {
    param([string]$Name, [scriptblock]$Edit)
    $dir = Join-Path $PWD 'data\bidstack_v1\operator'
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $file = Join-Path $dir ($Name + '.json')
    $item = Get-Content 'configs\bidstack\assumption_packs\2027_q1_summer_reference.json' -Raw | ConvertFrom-Json
    $item.fallback_source = "Operator scenario $Name using summer reference defaults"
    & $Edit $item
    $item | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $file -Encoding Ascii
    python -c "import sys; from bidstack.contracts.assumptions import load_pack; load_pack(sys.argv[1])" $file
    if ($LASTEXITCODE -ne 0) { throw "Invalid pack $file" }
    return $file
}
```

### 1 · Coal unit outage and heatwave

```powershell
$pack = New-BidStackPack 'coal-heat' {
    param($p)
    $p.outages.mt_pasa_mw = @{ ER01 = 0 }
    $p.weather.temperature_delta_c = 3
}
```

This is a full-quarter ER01 outage plus +3 °C in **all five regions**. To inspect 1–21 February, filter the exported `calendar_date` to those days. That slice is a stress comparison only. It cannot reproduce a 21-day planned outage, recovery outside those days or heat confined to NSW, QLD and SA.

### 2 · East-coast gas spike

```powershell
$gas18 = New-BidStackPack 'gas18' { param($p) $p.fuel.gas_aud_gj = 18 }
$gas20 = New-BidStackPack 'gas20' { param($p) $p.fuel.gas_aud_gj = 20 }
$pack = $gas18
```

Run **B2** with `$gas18` selected, then set `$pack = $gas20` and repeat. Both are NEM-wide A$/GJ sensitivities. Start with QLD1 flagship gas such as DDPS1. A simultaneous QLD 18 and southern 20 split is unsupported. Southern B1 gas stacks can remain unchanged. A station price overlay has different units and economics.

### 3 · LGC price sensitivity

```powershell
$lgc0  = New-BidStackPack 'lgc0'  { param($p) $p.fuel.lgc_aud_mwh = 0 }
$lgc10 = New-BidStackPack 'lgc10' { param($p) $p.fuel.lgc_aud_mwh = 10 }
$lgc25 = New-BidStackPack 'lgc25' { param($p) $p.fuel.lgc_aud_mwh = 25 }
$pack = $lgc25
```

Run **B2** and the exports in section 4 for each selection (`$pack = $lgc0`, `$pack = $lgc10`, `$pack = $lgc25`). Compare the same wind and solar entities in `B3_solar_trough`, especially `q_neg50`, `q_neg15` and `q_0`. For a narrower midday window use the hourly file. The A$10 run is the numeric reference. The evening risk waterfall can miss a large midday shift.

### 4 · QNI southbound restriction

```powershell
$pack = New-BidStackPack 'qni350' {
    param($p)
    $p.network.lower_mw = @{ QNI = -350 }
}
```

This sets a 350 MW southbound sending limit (signed lower bound −350 MW). The other direction inherits its envelope. It does not subtract 350 MW from a forecast. Compare NSW1 coupled and isolated tight days. A date filter can isolate an inspection window, but the replacement applies to the whole quarter.

### 5 · Dry Hydro Tasmania and a wind drought

```powershell
$pack = New-BidStackPack 'dry-wind' {
    param($p)
    $p.priors.hydro_storage_fraction = 0.28
    $p.vre.wind_cf_factor = 0.90
}
```

Use **B2 with `--lead 1`** for the direct TAS1 water-value response. Compare with the same lead on the reference. Storage is 28%, and every wind capacity factor is multiplied by 0.90, a relative 10% reduction. Check **Hydro and portfolios** and **Outages and fleet** separately in Drivers.

## 4. Export, filter and replay forecasts

### Save all three time grids in CSV and Parquet

Use the `$manifest` set by **B2**, or assign the absolute path printed by **C** to `$manifest` as a single-quoted PowerShell string. The example writes 18 files beside the run under `exports\` (3 grids × 3 levels × 2 formats). It uses path 0 so comparisons track the same random draws. Change `path_id=0` to another zero-based integer, `"representative"` or `"p90"` as needed. Repeated exports with identical names replace the previous files.

```powershell
@'
import sys
from pathlib import Path
from bidstack.layer3.engine import read_manifest, resolve_predictor
from bidstack.layer3.exporter import export_run

m = Path(sys.argv[1])
predictor = resolve_predictor(manifest=read_manifest(m))
for grid in ("block", "evening", "hour"):
    for fmt in ("csv", "parquet"):
        print(export_run(m, m.parent / "exports", resolution=grid,
                         path_id=0, fmt=fmt, predictor=predictor))
'@ | python - $manifest
```

| Resolution | NEM clock (UTC+10) | Slots per entity in 2027Q1 | Example file |
|---|---|---:|---|
| `block` | Five daily blocks | 90 × 5 = 450 | `entity_block_0.parquet` |
| `evening` | 15:00–21:00, interval ends 15:30 through 21:00 | 90 × 12 = 1,080 | `region_evening_0.csv` |
| `hour` | 00:00–24:00, interval ends 01:00 through next midnight | 90 × 24 = 2,160 | `bucket_hour_0.parquet` |

The blocks are `B1_overnight` 00:00–06:00, `B2_morning` 06:00–09:00, `B3_solar_trough` 09:00–16:00, `B4_evening_peak` 16:00–21:00 and `B5_late_evening` 21:00–24:00. The evening scan includes the last hour of B3. `calendar_date` identifies the delivery day even when `interval_end_nem` rolls to midnight. Other quarters can have different lengths.

`entity` contains flagship stations and residual pools. `bucket` sums them into 30 reporting buckets across the NEM. `region` sums those into five regions. Compare or sum rows within a common path and interval. Use one hierarchy at a time. For ensemble statistics, aggregate within each simulated path first. Representative and P90 are real paths chosen by scaled coupled risk metrics. Their numeric IDs can change between cases.

### Filter by station, DUID membership, gentailer, gas or VRE

Run after the export block with path 0. Use the flagship filter for portfolio analysis because a residual pool may contain several owners. The gas file includes every modeled gas entity regardless of portfolio. The UI's Non-Gentailer Gas label corresponds to `Other` among flagships.

```powershell
@'
from pathlib import Path
import sys
import pandas as pd
from bidstack.layer3.engine import guarded_write
from bidstack.layer3.exporter import serialize

folder = Path(sys.argv[1]).parent / "exports"
x = pd.read_parquet(folder / "entity_block_0.parquet")
flag = x[x.cohort_tier == "flagship"]
r = pd.read_csv("configs/bidstack/station_roster.csv")
units = r[r.active_in_stage_a & (r.valid_to == r.valid_to.max())]
ids = units.loc[units.DUID.isin(["ER01", "BW01"]), "model_entity"].unique()
tables = {
    "stations": flag[flag.station.isin(["ERARING", "BAYSW"])],
    "entities_for_duids": x[x.model_entity.isin(ids)],
    "gas": x[x.fuel == "gas"],
    "midday_vre": x[(x.block_id == "B3_solar_trough") & x.fuel.isin(["wind", "solar"])],
}
for owner in ["AGL", "Alinta", "Snowy Hydro", "EnergyAustralia", "Origin"]:
    tables[owner] = flag[flag.portfolio_resolved == owner]
for name, rows in tables.items():
    print(name, len(rows))
    guarded_write(folder / (name + ".csv"), serialize(rows, "csv"))
'@ | python - $manifest
```

**DUIDs are cap inputs.** Exported curves stop at `model_entity`. The DUID selection retrieves the whole containing entity once, including the other units of ERARING or BAYSW. For ER01's modeled impact, compare ERARING with and without the cap using identical draws. There is no standalone ER01 curve in this export.

### Read the curves, margins and attribution

- **Offer depth.** The ten regional reference node (RRN) prices in A$/MWh are −100, −50, −15, 0, 50, 75, 100, 150, 300 and 1,000. Corresponding cumulative MW columns are `q_neg100`, `q_neg50`, `q_neg15`, `q_0`, `q_50`, `q_75`, `q_100`, `q_150`, `q_300`, `q_1000`. For example, `q_300 − q_100` measures MW offered above 100 through 300. Never sum cumulative knots. `offered_mw` includes offers above 1,000. `maxavail_mw` is the modeled available ceiling. Expect nondecreasing depth up to `q_1000 ≤ offered_mw ≤ maxavail_mw`. These are MW. Multiply interval averages by hours for MWh.
- **Margins.** At A$100, 150 and 300/MWh, `M_iso` is regional cumulative supply minus requirement. `M_coup` adjusts for simultaneous transfers within signed limits and modeled losses. These labels describe the calculation. The risk rows use `mode` values `isolated` and `coupled`. A tight day has at least one negative margin in the 12-slot scan. Mean and quantiles summarize path counts. Worst deficit and longest spell are maxima across paths.
- **Attribution.** Six input sections become five Shapley groups. `fuel_lgc` uses fuel, `outages_fleet` combines outages and VRE, `weather_demand` uses weather, `nos_limits` uses network and `hydro_portfolio_priors` uses priors. All 32 subsets reuse the same draws. Contributions sum to scenario minus reference (absolute error below `1e-6`) for mean evening MW and mean coupled tight days. Arrays index price [100, 150, 300] then region [NSW1, QLD1, VIC1, SA1, TAS1]. The waterfall explains modeled changes, without establishing causality.

### Deterministic replay

Keep the original manifest and adjacent `manifest.sha256`, bundle, freeze record, source files, reference defaults, input data and Python environment. For any saved built-in run, set `$manifest` as above and execute the following. The function prints the verified path on success.

```powershell
@'
import sys
from bidstack.layer3.engine import read_manifest, replay_run
m = read_manifest(sys.argv[1])
print(m["predictor"], m["quarter"], m["seed"], m["n_paths"])
print(replay_run(sys.argv[1]))
'@ | python - $manifest
```

`read_manifest` verifies the sidecar. `replay_run` restores the saved predictor identity, assumption pack, seed, path count and storage diagnostic setting, then requires byte-for-byte equality with the saved manifest. An external custom predictor must be supplied again via `predictor=`. Exporting paths uses `restore`, which checks source hashes and sampled dates. If any check fails, restore the original environment and inputs. Preserve the failed evidence and give changed assumptions a new run.

## 5. Full CLI command reference and refresh workflow

Use `python -m bidstack --help` or append `--help` to a subcommand. The first eight commands are maintenance jobs. A working frozen installation can run scenarios directly.

| PowerShell command | Purpose and optional arguments |
|---|---|
| `python -m bidstack audit-mounts` | Check read-only paths, counts and sizes. Review each `exists` value. |
| `python -m bidstack roster` | Regenerate station roster and coal priors from local inputs. Changes can invalidate replay. |
| `python -m bidstack phase0-sandbox` | Rebuild the local NSW1/QLD1 July–September 2026 sandbox and balance audit without downloads. Preserve the holdout. |
| `python -m bidstack pilot-a` | Check the August 2024 and June 2026 pilot months. `--force` bypasses cache. |
| `python -m bidstack ingest-stage-a` | Stream the locked inventory. `--months 2025_01 2025_02` selects a subset. `--no-10band` omits the flagship ladder store. `--force` re-ingests even cached months. |
| `python -m bidstack weather-spine` | Build the local hourly weather and calibrated demand/VRE traces. Missing upstream data may require downloads. |
| `python -m bidstack run-phase2` | Verify all Stage A inputs, build diagnostics, blocks and the diurnal library. Missing Raise inputs can trigger acquisition. |
| `python -m bidstack run-phase4` | Evaluate and select research routes. With a freeze in place, verify the frozen bundle and fold evidence and reuse them. |
| `python -m bidstack run-forecast` | `--pack` defaults to the summer reference, `--seed 42`, `--paths 200` (positive integer), `--lead 90` (1 or 90 days before quarter start). Optional `--illustrative` switches to the example predictor. See B2 for report side effects. |
| `python -m bidstack export-html` | `--manifest` selects a saved manifest and `--output` sets the HTML filename. Uses the recorded predictor and seed. |
| `python -m bidstack serve` | Same pack, seed, paths, lead and illustrative options as `run-forecast`, plus `--port 8070`. Single-user loopback server. |
| `python scripts/build_bidstack_research_report.py` | Separate Virtual Barrels report builder. Rebuilds the report and note from saved evidence with Chromium QA. No model fitting. |

**Report maintenance.** The builder writes to `reports/bidstack_v1/research_report/`. It needs the local Markdown editions, evidence, figures and project linter, plus Matplotlib, Pillow, Markdown, Beautiful Soup and Plotly. Browser QA uses Playwright Chromium. Use just one of `--figures-only` (redraw), `--html-only` (reuse figures and skip browser QA) or `--refresh-evidence` (refresh evidence and figures, then publish locally). `--browser-qa` can enable QA with HTML-only and is incompatible with figures-only. For a custom scenario workbook use B2.

### Compact monthly data and the 5 GB guard

**The Stage A window is frozen at 2024_08 through 2026_06.** `--months` selects from this audited inventory. It cannot append a later NEMWEB release. Work in a separate research copy when rebuilding history, preserving the frozen evidence and runs.

1. Check disk headroom and mount coverage. The guard counts `data/bidstack_v1` in decimal bytes and normally requires **used + pending + 450,000,000 ≤ 5,000,000,000**. This example budgets 100 MB for two potential 50 MB monthly reservations. Allow additional space for accumulated outputs and check actual free disk separately.

```powershell
python -c "from bidstack.contracts.manifest import DiskGuard; print(DiskGuard().reserve(100000000, label='monthly preflight'))"
```

2. **For an in-window gap**, check the audited `local_exports/bidstack_design/_review/evidence/offer-archive-inventory.csv` for exactly one `BIDDAYOFFER_D` and one `BIDPEROFFER_D` entry per month with archive URLs, listing and byte counts. The ingestor derives the matching `DUDETAILSUMMARY` archive URL. It streams ZIPs, checks lengths, joins and coverage, and writes compact Parquet plus source and output hashes under `data/bidstack_v1/stage_a`. Keep the same ladder setting as the original campaign.
3. A nonpilot subset also checks both pilots. **Pilot and subset runs replace the ingest summary** with the processed months. For a complete rebuild, use the full command without `--months` to reuse valid cached partitions and repopulate the 23-month summary. Verify the result before proceeding.

```powershell
python -m bidstack ingest-stage-a
if ($LASTEXITCODE -ne 0) { throw 'Inspect the ingest summary before proceeding' }
python -c "from bidstack.pipeline import verify_inputs; verify_inputs(); print('Stage A hashes verified')"
```

4. Inspect `execution/bidstack_v1/stage_a_ingest_summary.json` for 23 months, empty `errors`, pilot result, native gaps, calendar block coverage, sizes and `zip_files_on_disk`. Check the month manifests under `stage_a/meta`. Reconcile changed hashes before downstream work. A fresh build follows roster, sandbox, pilot, full ingest, weather spine, Phase 2 and Phase 4. The optional standalone Raise acquisition command is `python -m bidstack.ingest.raise_audit`. Keep confirmation separate from fitting.
5. **For a newly published month beyond June 2026**, create a separately versioned campaign. Audit the corresponding compact archives and registration coverage, extend the inventory filter, dated roster, LGC and driver coverage, pipeline month list and cutoff together, and revise the holdout and evaluation protocol. Recheck the pilot budget, hashes, chronological folds and promotion before using a new bundle. The current CLI has no rolling extension switch. Preserve the existing freeze and July–September 2026 confirmation.

The monthly guard checks pending writes, without reserving capacity across simultaneous processes. Run one ingest job at a time. Stop on a disk-budget exception. Account for downloaded or copied files outside the guard, keep only needed path exports, and retain provenance and coverage before clearing temporary data.

## 6. Operational guardrails and interpretation

- **Research only.** Historical Mode A uses realised inputs and one conditional path. Mode B uses seasonal archive proxies with five common draws. The fuel and LGC receipt-time gate failed. Neither validates live issue-time skill. A 200-path forward sensitivity does not repair calibration or missing receipt histories.
- **Product scope.** The engine models dispatch-effective generation offers on the fixed NEM clock. It does not forecast intraday rebid timing, dispatch instructions, portfolio intent or spot prices. The illustrative predictor uses different assumptions and should be labelled separately.
- **Network and storage.** AEMO dispatch limits are conditional dispatch-solution outputs. They do not establish secure physical capability. Layer 2.5 screens offer depth with approximate transfers and losses. A negative margin at a selected price cannot establish an energy shortage. The screen omits full security constraints, intertemporal dispatch and FCAS corrections. The separate 17-step daily storage diagnostic uses a two-hour battery proxy, 50% initial charge and a single A$150/MWh tranche.
- **Evidence and storage.** Record the pack, manifest and checksum, predictor ID, lead, seed, path count and exported path ID. Keep large files local within the 5 GB budget. Consult the [Stage A results and evidence](../reports/bidstack_v1/STAGE_A_RESULTS_SUMMARY.md) for validation limits.

Implementation references include the [CLI](../bidstack/__main__.py), [pipeline](../bidstack/pipeline.py), [engine](../bidstack/layer3/engine.py), [trained routes](../bidstack/layer3/trained.py), [exporter](../bidstack/layer3/exporter.py), [Shapley calculation](../bidstack/layer3/shapley.py), [live server](../bidstack/explorer/server.py) and [offline renderer](../bidstack/explorer/static_report.py).
